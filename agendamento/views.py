from datetime import datetime

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from clinica.models import Clinica
from clinica.services import eh_feriado
from pet.models import Pet, PetTutor
from tutor.models import Tutor
from . import services
from .models import Agendamento


def _tutor_logado(request):
    """Tutor da sessão (o login grava `id_usuario`); None se não estiver logado."""
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return None
    return Tutor.objects.filter(pk=id_usuario).first()


def _parse_data_hora(valor):
    return timezone.make_aware(datetime.strptime((valor or '').strip(), '%Y-%m-%dT%H:%M'))


# ===== LISTAGEM DOS AGENDAMENTOS =====

def listar_agendamentos(request):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    return render(request, 'agendamento/listar_agendamentos.html', {
        'tutor': tutor,
        'agendamentos': services.listar_agendamentos_tutor(tutor),
        'agora': timezone.now(),  # o template só mostra Reagendar/Cancelar se data_hora > agora
    })


# ===== NOVO AGENDAMENTO =====

def criar_agendamento(request):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    if request.method == 'POST':
        try:
            data_hora = _parse_data_hora(request.POST.get('data_hora'))
        except ValueError:
            messages.error(request, 'Informe uma data e hora válidas.')
            return redirect('criar_agendamento')

        pet = get_object_or_404(Pet, pk=request.POST.get('id_coleira'))
        clinica = get_object_or_404(Clinica, pk=request.POST.get('id_clinica'))

        try:
            services.criar_agendamento(
                tutor,
                pet,
                clinica,
                data_hora,
                request.POST.get('tipo_atendimento', 'consulta'),
            )
        except services.AgendamentoError as erro:
            messages.error(request, str(erro))
            return redirect('criar_agendamento')

        messages.success(request, 'Agendamento confirmado com sucesso!')
        return redirect('listar_agendamentos')

    vinculos = PetTutor.objects.filter(id_tutor=tutor).select_related('id_coleira')
    clinicas = list(Clinica.objects.prefetch_related('horarios').all())
    contexto = {
        'tutor': tutor,
        'id_tutor': tutor.pk,
        'pets': [v.id_coleira for v in vinculos],  # só os pets do tutor logado
        'clinicas': clinicas,
        'tipos': Agendamento.TIPO_ATENDIMENTO_CHOICES,
        'ocupados': services.obter_horarios_ocupados_por_clinica(),
        'horarios_clinicas': services.obter_horarios_funcionamento_clinicas(clinicas),
    }
    return render(request, 'agendamento/agendamento.html', contexto)


# ===== REAGENDAR AGENDAMENTO =====

def reagendar_agendamento(request, id_agendamento):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    if request.method == 'POST':
        agendamento = get_object_or_404(
            Agendamento.objects.select_related('id_clinica'),
            pk=id_agendamento,
        )
        try:
            nova_data_hora = _parse_data_hora(request.POST.get('data_hora'))
        except ValueError:
            messages.error(request, 'Informe uma nova data e hora válidas.')
            return redirect('listar_agendamentos')

        try:
            services.reagendar_agendamento(agendamento, tutor, nova_data_hora)
            messages.success(request, 'Agendamento reagendado com sucesso!')
        except services.AgendamentoError as erro:
            messages.error(request, str(erro))

    return redirect('listar_agendamentos')


# ===== CANCELAR AGENDAMENTO =====

def cancelar_agendamento(request, id_agendamento):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    if request.method == 'POST':
        agendamento = get_object_or_404(Agendamento, pk=id_agendamento)
        try:
            services.cancelar_agendamento(agendamento, tutor)
            messages.success(request, 'Agendamento cancelado com sucesso.')
        except services.AgendamentoError as erro:
            messages.error(request, str(erro))

    return redirect('listar_agendamentos')


# ===== API DE HORÁRIOS DISPONÍVEIS =====

def api_horarios_disponiveis(request, id_clinica):
    tutor = _tutor_logado(request)
    if not tutor:
        return JsonResponse({'erro': 'Autenticação necessária.'}, status=401)

    clinica = get_object_or_404(Clinica.objects.prefetch_related('horarios'), pk=id_clinica)
    data_str = request.GET.get('data')
    if data_str:
        try:
            data_consulta = datetime.strptime(data_str, '%Y-%m-%d').date()
        except ValueError:
            return JsonResponse({'erro': 'Formato de data inválido. Use AAAA-MM-DD.'}, status=400)
    else:
        data_consulta = timezone.localdate()

    disponiveis = services.listar_horarios_disponiveis(clinica, data_consulta)
    ocupados = [
        timezone.localtime(dt).strftime('%H:%M')
        for dt in Agendamento.objects.filter(
            id_clinica=clinica,
            data_hora__date=data_consulta,
        ).values_list('data_hora', flat=True)
    ]

    return JsonResponse({
        'id_clinica': clinica.id_clinica,
        'data': data_consulta.strftime('%Y-%m-%d'),
        'eh_feriado': eh_feriado(data_consulta),
        'horarios_disponiveis': [dt.strftime('%H:%M') for dt in disponiveis],
        'horarios_ocupados': sorted(ocupados),
    })
