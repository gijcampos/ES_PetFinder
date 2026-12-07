from django.db import IntegrityError, transaction
from django.utils import timezone

from clinica.services import verificar_status_clinica
from pet.models import PetTutor
from .models import Agendamento

TIPOS_VALIDOS = {valor for valor, _ in Agendamento.TIPO_ATENDIMENTO_CHOICES}


class AgendamentoError(Exception):
    """Regra de negócio violada ao criar ou cancelar um agendamento."""


def listar_agendamentos_tutor(tutor):
    return (
        Agendamento.objects.filter(id_tutor=tutor)
        .select_related('id_coleira', 'id_clinica')
        .order_by('data_hora')
    )


def criar_agendamento(tutor, pet, clinica, data_hora, tipo_atendimento='consulta', agora=None):
    """Cria o agendamento validando as regras. `data_hora` deve ser aware (com fuso)."""
    agora = agora or timezone.now()

    if tipo_atendimento not in TIPOS_VALIDOS:
        raise AgendamentoError('Tipo de atendimento inválido.')
    if data_hora <= agora:
        raise AgendamentoError('Escolha uma data e hora no futuro.')
    if not PetTutor.objects.filter(id_tutor=tutor, id_coleira=pet).exists():
        raise AgendamentoError('Este pet não pertence ao tutor.')
    # Reaproveita a regra da HU009: horário por dia da semana, 24h e feriados.
    if not verificar_status_clinica(clinica, timezone.localtime(data_hora))['aberta']:
        raise AgendamentoError('A clínica está fechada neste dia e horário.')

    msg_ocupado = 'Este horário já está reservado. Escolha outro.'
    if Agendamento.objects.filter(id_clinica=clinica, data_hora=data_hora).exists():
        raise AgendamentoError(msg_ocupado)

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
        raise AgendamentoError(msg_ocupado)


def cancelar_agendamento(agendamento, tutor, agora=None):
    agora = agora or timezone.now()

    if agendamento.id_tutor_id != tutor.pk:
        raise AgendamentoError('Você não pode cancelar o agendamento de outro tutor.')
    if agendamento.data_hora <= agora:
        raise AgendamentoError('Não é possível cancelar um agendamento que já passou.')

    agendamento.delete()