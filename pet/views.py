from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.db import IntegrityError
from django.db.models import ProtectedError, RestrictedError
from .models import Pet, PetTutor
from .forms import PetsForm
from datetime import date, datetime, timedelta
from django.contrib import messages
from .services import (obter_endereco_base_pet, obter_historico_diario, obter_status_tempo_real_pet, registrar_localizacao, LocalizacaoInvalida)
import json
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

# ===== LISTAR PETS =====

def listar_pets(request):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    pets = (
        Pet.objects.filter(pettutor__id_tutor_id=id_usuario)
        .prefetch_related('pettutor_set__id_tutor__id_tutor')
        .distinct()
    )
    return render(request, 'pet/listar_pets.html', {'pets': pets})

# ===== CADASTRO DE PETS =====

def cadastrar_pets(request):
    # O pet é vinculado ao tutor logado (id salvo na sessão pelo login)
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    if request.method == 'POST':
        dados = request.POST.copy()
        dados['tutor'] = id_usuario
        form = PetsForm(dados)

        if form.is_valid():
            form.save()
            messages.success(request, "Pet cadastrado com sucesso!")
            return redirect('pet:listar_pets')

    else:
        form = PetsForm()
    return render(request, 'pet/cadastro_pet.html', {'form': form})

# ===== EDIÇÃO DE PETS =====

def editar_pets(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    pets = get_object_or_404(Pet, pk=id)
    if not PetTutor.objects.filter(id_coleira=pets, id_tutor_id=id_usuario).exists():
        messages.error(request, "Você não tem permissão para editar este pet.")
        return redirect('pet:listar_pets')

    if request.method == 'POST':
        dados = request.POST.copy()
        dados['tutor'] = id_usuario
        form = PetsForm(dados, instance=pets)

        if form.is_valid():
            form.save()
            messages.success(request, "Pet atualizado com sucesso!")
            return redirect('pet:listar_pets')

    else:
        form = PetsForm(instance=pets)

    return render(request, 'pet/editar_pets.html', {'form': form, 'pets': pets})

# ===== EXCLUSÃO DE PETS =====

def excluir_pets(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    pets = get_object_or_404(Pet, pk=id)
    if not PetTutor.objects.filter(id_coleira=pets, id_tutor_id=id_usuario).exists():
        messages.error(request, "Você não tem permissão para excluir este pet.")
        return redirect('pet:listar_pets')

    if request.method == 'POST':
        try:
            pets.delete()
            messages.success(request, "Pet excluído com sucesso!")
        except (RestrictedError, ProtectedError, IntegrityError):
            messages.error(
                request,
                "Não foi possível excluir este pet pois existem agendamentos ou notificações vinculados a ele.",
            )
        return redirect('pet:listar_pets')

    return redirect('pet:listar_pets')  # a confirmação é o modal de listar_pets

# ===== HISTORICO DE LOCALIZAÇÃO =====

def historico_localizacao(request, id_coleira):
    # 1. Busca o Pet pela PK (id_coleira)
    pet = get_object_or_404(Pet, id_coleira=id_coleira)

    # 2. Validação de acesso do Tutor (ajuste conforme o sistema de login/sessão de vocês)
    # Exemplo assumindo que o id_usuario está na sessão:
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')  # Ajuste para o nome da rota de login de vocês

    vinculo = PetTutor.objects.filter(
        id_coleira=pet,
        id_tutor_id=id_usuario
    ).select_related('id_tutor').first()

    if not vinculo:
        messages.error(request, "Você não tem permissão para visualizar este pet.")
        return redirect('pet:listar_pets')  # Ajuste para a rota principal de pets

    # 3. Tratamento da data selecionada (?data=YYYY-MM-DD)
    data_str = request.GET.get('data')
    if data_str:
        try:
            data_selecionada = datetime.strptime(data_str, "%Y-%m-%d").date()
        except ValueError:
            data_selecionada = date.today()
    else:
        data_selecionada = date.today()

    if data_selecionada > date.today():
        data_selecionada = date.today()

    data_anterior = data_selecionada - timedelta(days=1)
    data_proxima = data_selecionada + timedelta(days=1)

    # 4. Chama a regra de negócio no services.py
    dados_historico = obter_historico_diario(
        pet=pet,
        data_consulta=data_selecionada,
        tutor=vinculo.id_tutor
    )

    # 5. Contexto entregue para o template do Front-end
    context = {
        "pet": pet,
        "data_selecionada": data_selecionada,
        "data_anterior": data_anterior.strftime("%Y-%m-%d"),
        "data_proxima": data_proxima.strftime("%Y-%m-%d"),
        "bloquear_proxima": data_selecionada >= date.today(),  # Impede avançar para o futuro
        "registros": dados_historico["registros"],
        "total_registros": dados_historico["total_registros"],
        "total_saidas_raio": dados_historico["total_saidas_raio"],
        "centro_mapa": dados_historico["centro_mapa"],
    }

    # O pessoal do front-end vai criar/editar este arquivo HTML:
    return render(request, "pet/historico_localizacao.html", context) # --> COLOCAR ROTA HTML DA TELA DO HISTORICO DE LOCALIZAÇAO

# ===== TELA INICIAL + API EM TEMPO REAL =====

def tela_inicial_tutor(request, id_tutor):
    vinculos = PetTutor.objects.filter(id_tutor=id_tutor).select_related('id_coleira')
    
    pets = [v.id_coleira for v in vinculos]
    pet_inicial = obter_status_tempo_real_pet(pets[0]) if pets else None

    return render(request, 'pet/home_tutor.html', {
        'pets': pets,
        'pet_inicial': pet_inicial,
        'id_tutor': id_tutor,
    })

def api_localizacao_tempo_real(request, id_coleira):
    pet = get_object_or_404(Pet, pk=id_coleira)

    id_usuario = request.session.get('id_usuario')
    tutor = None
    if id_usuario:
        vinculo = PetTutor.objects.filter(id_coleira=pet, id_tutor_id=id_usuario).select_related('id_tutor').first()
        if vinculo:
            tutor = vinculo.id_tutor

    dados = obter_status_tempo_real_pet(pet, tutor=tutor)

    return JsonResponse(dados)

# ===== ENDPOINTS JSON PARA O HISTÓRICO DE LOCALIZAÇÃO =====

def api_listar_pets_tutor(request):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return JsonResponse([], safe=False)

    vinculos = PetTutor.objects.filter(id_tutor_id=id_usuario).select_related('id_coleira')
    pets = [{"id": v.id_coleira.id_coleira, "nome": v.id_coleira.nome} for v in vinculos]
    
    return JsonResponse(pets, safe=False)

def api_historico_localizacao_pet(request, id_coleira):
    pet = get_object_or_404(Pet, pk=id_coleira)

    data_str = request.GET.get('data')
    try:
        data_consulta = datetime.strptime(data_str, "%Y-%m-%d").date() if data_str else date.today()
    except ValueError:
        data_consulta = date.today()

    id_usuario = request.session.get('id_usuario')
    tutor = None
    if id_usuario:
        vinculo = PetTutor.objects.filter(id_coleira=pet, id_tutor_id=id_usuario).select_related('id_tutor').first()
        if vinculo:
            tutor = vinculo.id_tutor

    endereco_base = obter_endereco_base_pet(pet, tutor=tutor)
    dados = obter_historico_diario(pet=pet, data_consulta=data_consulta, tutor=tutor)

    casa = None
    if endereco_base:
        num = endereco_base.numero if endereco_base.numero else "S/N"
        casa = {
            "lat": float(endereco_base.latitude),
            "lng": float(endereco_base.longitude),
            "endereco": f"{endereco_base.logradouro}, Nº {num}",
        }

    registros = [
        {
            "hora": r["horario"],
            "lat": r["latitude"],
            "lng": r["longitude"],
            "local": "",
            "titulo": r["titulo"],
        }
        for r in dados["registros"]
    ]

    return JsonResponse({
        "casa": casa,
        "raio_m": dados["centro_mapa"]["raio_metros"],
        "registros": registros,
    })
# ===== PÁGINA PÚBLICA DA COLEIRA (destino do QR Code / NFC) =====

def pet_encontrado(request, id_coleira):
    """Quem escaneia a coleira vê os dados do pet e o contato do tutor, sem login."""
    pet = get_object_or_404(Pet, pk=id_coleira)
    vinculos = PetTutor.objects.filter(id_coleira=pet).select_related('id_tutor__id_tutor')
    tutores = [v.id_tutor.id_tutor for v in vinculos]  # objetos Usuario (nome, telefone)

    return render(request, 'pet/pet_encontrado.html', {'pet': pet, 'tutores': tutores})


# ===== API PÚBLICA: RECEBE A LOCALIZAÇÃO DE QUEM ESCANEOU =====

@csrf_exempt  # endpoint público, sem sessão de usuário: não há o que o CSRF proteger
@require_POST
def registrar_localizacao_pet(request, id_coleira):
    pet = Pet.objects.filter(pk=id_coleira).first()
    if not pet:
        return JsonResponse({'ok': False, 'erro': 'Coleira não encontrada.'}, status=404)

    if request.content_type == 'application/json':
        try:
            dados = json.loads(request.body or b'{}')
        except ValueError:
            return JsonResponse({'ok': False, 'erro': 'JSON inválido.'}, status=400)
        if not isinstance(dados, dict):
            return JsonResponse({'ok': False, 'erro': 'JSON inválido.'}, status=400)
    else:
        dados = request.POST

    try:
        registrar_localizacao(pet, dados.get('latitude'), dados.get('longitude'))
    except LocalizacaoInvalida as erro:
        return JsonResponse({'ok': False, 'erro': str(erro)}, status=400)

    return JsonResponse({'ok': True, 'mensagem': 'Localização enviada. Obrigado por ajudar!'}, status=201)
