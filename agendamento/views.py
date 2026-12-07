from datetime import datetime

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from clinica.models import Clinica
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


# ===== LISTAGEM DOS AGENDAMENTOS =====

def listar_agendamentos(request):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    return render(request, 'agendamento/listar_agendamentos.html', {
        'tutor': tutor,
        'agendamentos': services.listar_agendamentos_tutor(tutor),
        'agora': timezone.now(),  # o template só mostra "Cancelar" se data_hora > agora
    })


# ===== NOVO AGENDAMENTO =====

def criar_agendamento(request):
    tutor = _tutor_logado(request)
    if not tutor:
        return redirect('tutor:login')

    if request.method == 'POST':
        try:
            data_hora = timezone.make_aware(
                datetime.strptime(request.POST.get('data_hora', ''), '%Y-%m-%dT%H:%M')
            )
        except ValueError:
            messages.error(request, 'Informe uma data e hora válidas.')
            return redirect('criar_agendamento')

        pet = get_object_or_404(Pet, pk=request.POST.get('id_coleira'))
        clinica = get_object_or_404(Clinica, pk=request.POST.get('id_clinica'))

        try:
            services.criar_agendamento(
                tutor, pet, clinica, data_hora,
                request.POST.get('tipo_atendimento', 'consulta'),
            )
        except services.AgendamentoError as erro:
            messages.error(request, str(erro))
            return redirect('criar_agendamento')

        messages.success(request, 'Agendamento confirmado com sucesso!')
        return redirect('listar_agendamentos')

    ids_pets = PetTutor.objects.filter(id_tutor=tutor).values('id_coleira')
    return render(request, 'agendamento/novo_agendamento.html', {
        'tutor': tutor,
        'pets': Pet.objects.filter(pk__in=ids_pets),  # só os pets do tutor logado
        'clinicas': Clinica.objects.all(),
        'tipos': Agendamento.TIPO_ATENDIMENTO_CHOICES,
    })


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