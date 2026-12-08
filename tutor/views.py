import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.contrib.auth.hashers import make_password, check_password
from django.contrib import messages
from .models import Usuario, Tutor
from .forms import CadastroForm, PerfilForm
from emergencia.models import ContatoEmergencia
from emergencia.services import notificar_ativacao_modo_fora_cidade

logger = logging.getLogger(__name__)

# ===== Cadastro =====

def cadastro(request):
    if request.method == 'POST':
        form = CadastroForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                usuario = form.save(commit=False)
                usuario.senha_hash = make_password(form.cleaned_data['senha'])
                usuario.save()
                Tutor.objects.get_or_create(id_tutor=usuario)
            return redirect('tutor:login')
    else:
        form = CadastroForm()

    return render(request, 'tutor/tela_do_cadastro.html', {'form': form})


# ===== Login =====

def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        senha = request.POST.get('senha', '')
        usuario = Usuario.objects.filter(email=email).first()

        if usuario and check_password(senha, usuario.senha_hash):
            # Garante o registro de tutor (usuários cadastrados antes dessa correção não tinham)
            Tutor.objects.get_or_create(id_tutor=usuario)
            request.session['id_usuario'] = usuario.id_usuario
            return redirect('core:index')
        else:
            messages.error(request, 'E-mail ou senha inválidos.')

    return render(request, 'tutor/login.html')


# ===== Editar e excluir perfil =====

def editar_perfil(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')
    if id_usuario != id:  # só edita o próprio perfil
        return redirect('core:index')

    cadastro = get_object_or_404(Usuario, pk=id)

    if request.method == 'POST':
        form = PerfilForm(request.POST, instance=cadastro)
        if form.is_valid():
            usuario = form.save(commit=False)
            nova_senha = form.cleaned_data.get('senha')
            if nova_senha:
                usuario.senha_hash = make_password(nova_senha)
            usuario.save()
            messages.success(request, 'Perfil atualizado com sucesso!')
            return redirect('tutor:editar_perfil', id=usuario.id_usuario)
    else:
        form = PerfilForm(instance=cadastro)

    tutor = Tutor.objects.filter(pk=id).first()
    return render(request, 'tutor/meu_perfil.html', {'form': form, 'cadastro': cadastro, 'tutor': tutor})


def excluir_perfil(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')
    if id_usuario != id:
        return redirect('core:index')

    if request.method == 'POST':
        get_object_or_404(Usuario, pk=id).delete()
        request.session.flush()
        return redirect('tutor:cadastro')

    return redirect('tutor:editar_perfil', id=id)  # a confirmação é o modal do meu_perfil


# ===== Modo fora da cidade =====

def alternar_modo_fora_cidade(request, id_tutor):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')
    if id_usuario != id_tutor:
        return redirect('core:index')

    if request.method != 'POST':
        return redirect('tutor:editar_perfil', id=id_tutor)

    tutor = get_object_or_404(Tutor, pk=id_tutor)

    if not tutor.modo_fora_cidade:
        tem_contato = ContatoEmergencia.objects.filter(id_tutor=tutor).exists()
        if not tem_contato:
            messages.warning(
                request,
                "Você precisa cadastrar pelo menos um contato de emergência antes de ativar o modo 'Fora da cidade'."
            )
            return redirect('cadastro_emergencia', id_tutor=tutor.pk)

    tutor.modo_fora_cidade = not tutor.modo_fora_cidade
    tutor.save(update_fields=['modo_fora_cidade'])

    if tutor.modo_fora_cidade:
        try:
            notificar_ativacao_modo_fora_cidade(tutor)
        except Exception:
            logger.exception('Falha ao notificar contatos de emergência do tutor %s', tutor.pk)

    status = "ativado" if tutor.modo_fora_cidade else "desativado"
    messages.success(request, f"Modo 'Fora da cidade' {status} com sucesso!")
    return redirect('tutor:editar_perfil', id=tutor.pk)


# ===== Ambiente (o index do core cumpre esse papel) =====

def ambiente_tutor(request):
    return redirect('core:index')


# ===== Logout =====

def sair(request):
    request.session.flush()
    return redirect('tutor:login')