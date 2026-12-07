from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone

from .models import Agendamento
from tutor.models import Tutor
from pet.models import Pet
from clinica.models import Clinica
from pet.models import PetTutor

def criar_agendamento(request):
    # Só o tutor logado agenda (id salvo na sessão pelo login)
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    # Se o usuário acessou a página apenas para visualizar o formulário (GET)
    if request.method == 'GET':
        vinculos = PetTutor.objects.filter(id_tutor_id=id_usuario).select_related('id_coleira')
        # Horários já reservados, por clínica, para a grade marcar como "Ocupado"
        ocupados = {}
        for id_clinica, data_hora in Agendamento.objects.filter(
            data_hora__gte=timezone.now()
        ).values_list('id_clinica_id', 'data_hora'):
            ocupados.setdefault(str(id_clinica), []).append(
                timezone.localtime(data_hora).strftime('%Y-%m-%dT%H:%M')
            )
        contexto = {
            'clinicas': Clinica.objects.all(),
            'pets': [v.id_coleira for v in vinculos],  # só os pets do tutor logado
            'id_tutor': id_usuario,
            'ocupados': ocupados,
        }
        return render(request, 'agendamento/agendamento.html', contexto)

    # Se o usuário clicou no botão "Confirmar agendamento" do formulário (POST)
    elif request.method == 'POST':
        try:
            # Em templates HTML, pegamos os dados do 'name' dos inputs usando request.POST
            tutor_id = request.POST.get('id_tutor') 
            coleira_id = request.POST.get('id_coleira')
            clinica_id = request.POST.get('id_clinica')
            tipo_atendimento = request.POST.get('tipo_atendimento', 'consulta')
            data_hora_str = request.POST.get('data_hora')
            
            # O input type="datetime-local" do HTML costuma enviar no formato com "T"
            data_hora = datetime.strptime(data_hora_str, '%Y-%m-%dT%H:%M')
            if timezone.is_naive(data_hora):
                data_hora = timezone.make_aware(data_hora)
            
            hora = data_hora.hour
            dia_semana = data_hora.weekday() 
            
            # REGRAS DE FUNCIONAMENTO
            if dia_semana == 6:
                messages.error(request, 'A clínica não abre aos domingos.')
                return redirect('criar_agendamento') # --> ROTA DE CRIAÇÃO DO AGENDAMENTO
                
            if dia_semana == 5 and hora >= 12:
                messages.error(request, 'Aos sábados, a clínica atende apenas até as 12:00.')
                return redirect('criar_agendamento') # --> ROTA DE CRIAÇÃO DO AGENDAMENTO
                
            if hora < 8 or hora >= 18:
                messages.error(request, 'Horário fora do funcionamento (08:00 às 18:00).')
                return redirect('criar_agendamento') # --> ROTA DE CRIAÇÃO DO AGENDAMENTO

            # REGRA DE DISPONIBILIDADE
            if Agendamento.objects.filter(id_clinica_id=clinica_id, data_hora=data_hora).exists():
                messages.warning(request, 'Este horário já está reservado. Selecione outro na grade.')
                return redirect('criar_agendamento') # --> ROTA DE CRIAÇÃO DO AGENDAMENTO

            # BUSCA INSTÂNCIAS E SALVA
            tutor_obj = get_object_or_404(Tutor, pk=tutor_id)
            pet_obj = get_object_or_404(Pet, pk=coleira_id)
            clinica_obj = get_object_or_404(Clinica, pk=clinica_id)

            Agendamento.objects.create(
                id_tutor=tutor_obj,
                id_coleira=pet_obj,
                id_clinica=clinica_obj,
                data_hora=data_hora,
                tipo_atendimento=tipo_atendimento
            )
            
            # Mensagem de sucesso e redirecionamento para alguma pagina após o sucesso
            messages.success(request, 'Agendamento confirmado com sucesso!')

            return redirect('core:index')

        except Exception as e:
            messages.error(request, f'Erro ao processar: {str(e)}')
            return redirect('criar_agendamento') # --> COLOCAR UMA ROTA HTML PARA REDIRECIONAMENTO CASO DE ERRADO


def cancelar_agendamento(request, id_agendamento):

    if request.method == 'POST':
        agendamento = get_object_or_404(Agendamento, id_agendamento=id_agendamento)
        agendamento.delete()
        
        messages.success(request, 'Agendamento cancelado com sucesso.')

    return redirect('core:index')