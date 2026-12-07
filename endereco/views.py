from copy import copy
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from tutor.models import Tutor
from .models import Endereco
from .forms import EndForm
from .services import preencher_coordenadas_endereco


def _erros_do_form(form):
    """Erros do formulário em {campo: [mensagens]}, para a tela mostrar abaixo de cada campo."""
    return {campo: [e['message'] for e in lista] for campo, lista in form.errors.get_json_data().items()}


def _para_tela(origem):
    """Endereço (do banco ou do POST) no formato que o JavaScript da tela usa."""
    if isinstance(origem, Endereco):
        pegar = lambda campo: getattr(origem, campo)
    else:
        pegar = origem.get
    return {
        'cep': pegar('cep') or '',
        'rua': pegar('logradouro') or '',
        'numero': pegar('numero') or '',
        'bairro': pegar('bairro') or '',
        'cidade': pegar('cidade') or '',
        'uf': pegar('estado') or '',
    }

# ===== CADASTRAR ENDEREÇO =====

def cadastrar(request):
    # O endereço pertence ao tutor logado (id salvo na sessão pelo login).
    # A mesma tela cadastra, mostra e edita o endereço dele.
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    tutor = get_object_or_404(Tutor, pk=id_usuario)
    endereco = Endereco.objects.filter(id_tutor=tutor).first()

    if request.method == 'POST':
        endereco_anterior = copy(endereco) if endereco else None
        form = EndForm(request.POST, instance=endereco)

        if form.is_valid():
            novo = endereco is None
            endereco = form.save(commit=False)
            endereco.id_tutor = tutor
            preencher_coordenadas_endereco(endereco, endereco_anterior=endereco_anterior)
            endereco.save()
            messages.success(request, "Endereço cadastrado com sucesso!" if novo else "Endereço atualizado com sucesso!")
            return redirect('cadastrar')

    else:
        form = EndForm(instance=endereco)

    return render(request, 'endereco/cadastro_endereco.html', {
        'form': form,
        'endereco': endereco,
        'endereco_tela': _para_tela(endereco) if endereco else None,
        'enviado': _para_tela(request.POST) if form.is_bound else None,
        'erros': _erros_do_form(form) if form.is_bound else {},
    })

# ===== EDITAR ENDEREÇO =====

def editar(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    # Só o próprio tutor logado pode mexer no endereço dele
    endereco = get_object_or_404(Endereco, pk=id, id_tutor=id_usuario)

    if request.method == 'POST':
        endereco_anterior = copy(endereco)
        form = EndForm(request.POST, instance=endereco)

        if form.is_valid():
            endereco = form.save(commit=False)
            preencher_coordenadas_endereco(endereco, endereco_anterior=endereco_anterior)
            endereco.save()
            messages.success(request, "Endereço atualizado com sucesso!")
            return redirect('cadastrar')
    else:
        form = EndForm(instance=endereco)

    return render(request, 'endereco/cadastro_endereco.html', {
        'form': form,
        'endereco': endereco,
        'endereco_tela': _para_tela(endereco),
        'enviado': _para_tela(request.POST) if form.is_bound else None,
        'erros': _erros_do_form(form) if form.is_bound else {},
    })

# ===== EXCLUIR ENDEREÇO =====

def excluir(request, id):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    # Só o próprio tutor logado pode mexer no endereço dele
    endereco = get_object_or_404(Endereco, pk=id, id_tutor=id_usuario)
    
    if request.method == 'POST':
        endereco.delete()
        messages.info(request, "Endereço excluído com sucesso!")

    return redirect('cadastrar')