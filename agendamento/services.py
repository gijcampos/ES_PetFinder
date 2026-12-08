from datetime import datetime, time, timedelta
from django.db import IntegrityError, transaction
from django.utils import timezone

from clinica.services import _dia_semana_br, _horario_eh_24h, eh_feriado, verificar_status_clinica
from pet.models import PetTutor
from .models import Agendamento

TIPOS_VALIDOS = {valor for valor, _ in Agendamento.TIPO_ATENDIMENTO_CHOICES}
INTERVALO_SLOT_MINUTOS = 30


class AgendamentoError(Exception):
    """Regra de negócio violada ao criar, reagendar ou cancelar um agendamento."""


def _normalizar_aware(dt):
    if timezone.is_naive(dt):
        return timezone.make_aware(dt)
    return timezone.localtime(dt)


def listar_agendamentos_tutor(tutor):
    return (
        Agendamento.objects.filter(id_tutor=tutor)
        .select_related('id_coleira', 'id_clinica')
        .order_by('data_hora')
    )


def obter_horarios_ocupados_por_clinica(agora=None):
    """Retorna {id_clinica_str: ['YYYY-MM-DDTHH:MM', ...]} para agendamentos futuros."""
    agora = agora or timezone.now()
    ocupados = {}
    for id_clinica, data_hora in Agendamento.objects.filter(
        data_hora__gte=agora
    ).values_list('id_clinica_id', 'data_hora'):
        ocupados.setdefault(str(id_clinica), []).append(
            timezone.localtime(data_hora).strftime('%Y-%m-%dT%H:%M')
        )
    return ocupados


def obter_horarios_funcionamento_clinicas(clinicas):
    """Mapa de horários reais por clínica e dia da semana (1=Dom .. 7=Sáb) para o front-end."""
    resultado = {}
    for clinica in clinicas:
        dias = {}
        for h in clinica.horarios.all():
            dias[str(h.dia_semana)] = {
                'abre': h.abre.strftime('%H:%M'),
                'fecha': h.fecha.strftime('%H:%M'),
                'eh_24h': _horario_eh_24h(h),
            }
        resultado[str(clinica.id_clinica)] = dias
    return resultado


def listar_horarios_disponiveis(
    clinica,
    data_consulta,
    intervalo_minutos=INTERVALO_SLOT_MINUTOS,
    agora=None,
    ignorar_agendamento_id=None,
):
    """
    Calcula os horários livres (lista de datetimes aware locais) de uma clínica
    em `data_consulta`, respeitando expediente do dia, 24h, feriados e reservas existentes.
    """
    agora = _normalizar_aware(agora or timezone.now())
    dia_semana = _dia_semana_br(data_consulta)
    horario = clinica.horarios.filter(dia_semana=dia_semana).first()
    if not horario:
        return []

    eh_24h = _horario_eh_24h(horario)
    if eh_feriado(data_consulta) and not eh_24h:
        return []

    inicio_dia = timezone.make_aware(
        datetime.combine(data_consulta, time(0, 0) if eh_24h else horario.abre)
    )
    if eh_24h:
        fim_dia = timezone.make_aware(datetime.combine(data_consulta, time(23, 59)))
    elif horario.abre <= horario.fecha:
        fim_dia = timezone.make_aware(datetime.combine(data_consulta, horario.fecha))
    else:
        fim_dia = timezone.make_aware(
            datetime.combine(data_consulta + timedelta(days=1), horario.fecha)
        )

    qs_ocupados = Agendamento.objects.filter(
        id_clinica=clinica,
        data_hora__gte=inicio_dia,
        data_hora__lte=fim_dia,
    )
    if ignorar_agendamento_id is not None:
        qs_ocupados = qs_ocupados.exclude(pk=ignorar_agendamento_id)

    ocupados = {
        timezone.localtime(dt).strftime('%Y-%m-%dT%H:%M')
        for dt in qs_ocupados.values_list('data_hora', flat=True)
    }

    disponiveis = []
    atual = inicio_dia
    passo = timedelta(minutes=intervalo_minutos)
    while atual < fim_dia or (eh_24h and atual <= fim_dia):
        if atual > agora and atual.strftime('%Y-%m-%dT%H:%M') not in ocupados:
            if verificar_status_clinica(clinica, atual)['aberta']:
                disponiveis.append(atual)
        atual += passo

    return disponiveis


def sugerir_horarios_disponiveis(
    clinica,
    data_hora_referencia,
    limite=3,
    agora=None,
    ignorar_agendamento_id=None,
):
    """Sugere até `limite` horários disponíveis no mesmo dia, priorizando os mais próximos."""
    ref = _normalizar_aware(data_hora_referencia)
    slots = listar_horarios_disponiveis(
        clinica,
        ref.date(),
        agora=agora,
        ignorar_agendamento_id=ignorar_agendamento_id,
    )
    slots.sort(key=lambda dt: abs((dt - ref).total_seconds()))
    return [dt.strftime('%H:%M') for dt in slots[:limite]]


def _mensagem_horario_ocupado(clinica, data_hora, agora=None, ignorar_agendamento_id=None):
    sugestoes = sugerir_horarios_disponiveis(
        clinica,
        data_hora,
        limite=3,
        agora=agora,
        ignorar_agendamento_id=ignorar_agendamento_id,
    )
    if sugestoes:
        return (
            'Este horário já está reservado. '
            f'Sugestões disponíveis neste dia: {", ".join(sugestoes)}.'
        )
    return 'Este horário já está reservado. Escolha outro.'


def criar_agendamento(tutor, pet, clinica, data_hora, tipo_atendimento='consulta', agora=None):
    """Cria o agendamento validando as regras da HU010. `data_hora` é normalizado para aware."""
    agora = _normalizar_aware(agora or timezone.now())
    data_hora = _normalizar_aware(data_hora)

    if tipo_atendimento not in TIPOS_VALIDOS:
        raise AgendamentoError('Tipo de atendimento inválido.')
    if data_hora <= agora:
        raise AgendamentoError('Escolha uma data e hora no futuro.')
    if not PetTutor.objects.filter(id_tutor=tutor, id_coleira=pet).exists():
        raise AgendamentoError('Este pet não pertence ao tutor.')
    # Reaproveita a regra da HU009: horário por dia da semana, 24h e feriados.
    if not verificar_status_clinica(clinica, data_hora)['aberta']:
        raise AgendamentoError('A clínica está fechada neste dia e horário.')

    if Agendamento.objects.filter(id_clinica=clinica, data_hora=data_hora).exists():
        raise AgendamentoError(_mensagem_horario_ocupado(clinica, data_hora, agora=agora))

    try:
        with transaction.atomic():
            return Agendamento.objects.create(
                id_tutor=tutor,
                id_coleira=pet,
                id_clinica=clinica,
                data_hora=data_hora,
                tipo_atendimento=tipo_atendimento,
            )
    except IntegrityError:  # corrida: outro tutor reservou no mesmo instante
        raise AgendamentoError(_mensagem_horario_ocupado(clinica, data_hora, agora=agora))


def reagendar_agendamento(agendamento, tutor, nova_data_hora, agora=None):
    """Altera data/hora de um agendamento futuro do tutor respeitando funcionamento e disponibilidade."""
    agora = _normalizar_aware(agora or timezone.now())
    nova_data_hora = _normalizar_aware(nova_data_hora)

    if agendamento.id_tutor_id != tutor.pk:
        raise AgendamentoError('Você não pode reagendar o agendamento de outro tutor.')
    if _normalizar_aware(agendamento.data_hora) <= agora:
        raise AgendamentoError('Não é possível reagendar um agendamento que já passou.')
    if nova_data_hora <= agora:
        raise AgendamentoError('Escolha uma data e hora no futuro.')

    clinica = agendamento.id_clinica
    if not verificar_status_clinica(clinica, nova_data_hora)['aberta']:
        raise AgendamentoError('A clínica está fechada neste dia e horário.')

    conflito = Agendamento.objects.filter(
        id_clinica=clinica,
        data_hora=nova_data_hora,
    ).exclude(pk=agendamento.pk)
    if conflito.exists():
        raise AgendamentoError(
            _mensagem_horario_ocupado(
                clinica,
                nova_data_hora,
                agora=agora,
                ignorar_agendamento_id=agendamento.pk,
            )
        )

    try:
        with transaction.atomic():
            agendamento.data_hora = nova_data_hora
            agendamento.save(update_fields=['data_hora'])
            return agendamento
    except IntegrityError:
        raise AgendamentoError(
            _mensagem_horario_ocupado(
                clinica,
                nova_data_hora,
                agora=agora,
                ignorar_agendamento_id=agendamento.pk,
            )
        )


def cancelar_agendamento(agendamento, tutor, agora=None):
    agora = _normalizar_aware(agora or timezone.now())

    if agendamento.id_tutor_id != tutor.pk:
        raise AgendamentoError('Você não pode cancelar o agendamento de outro tutor.')
    if _normalizar_aware(agendamento.data_hora) <= agora:
        raise AgendamentoError('Não é possível cancelar um agendamento que já passou.')

    agendamento.delete()
