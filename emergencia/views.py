from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from tutor.models import Tutor
from .forms import ContatoEmergenciaForm
from .models import ContatoEmergencia
from .services import definir_contato_principal


def _validar_tutor_logado(request, id_tutor):
    """Exige sessão autenticada e impede acesso a contatos de outro tutor."""
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')
    if id_usuario != id_tutor:
        return redirect('core:index')
    return None


def cadastro(request, id_tutor):
    bloqueio = _validar_tutor_logado(request, id_tutor)
    if bloqueio:
        return bloqueio

    tutor = get_object_or_404(Tutor, pk=id_tutor)

    if request.method == 'POST':
        form = ContatoEmergenciaForm(request.POST, tutor=tutor)

        if form.is_valid():
            form.save_para_tutor(tutor)
            # Um único pop-up: se marcou "Sim" em principal, avisa as duas coisas juntas
            if form.cleaned_data.get('principal') == 'sim':
                messages.success(request, 'Contato de emergência cadastrado com sucesso e definido como contato principal!')
            else:
                messages.success(request, 'Contato de emergência cadastrado com sucesso!')
            return redirect('listar_emergencia', id_tutor=id_tutor)
    else:
        form = ContatoEmergenciaForm(tutor=tutor)

    return render(request, 'emergencia/cadastro.html', {'form': form, 'tutor': tutor})


def editar(request, id_tutor, id_contato):
    bloqueio = _validar_tutor_logado(request, id_tutor)
    if bloqueio:
        return bloqueio

    contato = get_object_or_404(ContatoEmergencia, id_tutor=id_tutor, id_contato=id_contato)

    if request.method == 'POST':
        form = ContatoEmergenciaForm(request.POST, instance=contato, tutor=contato.id_tutor)

        if form.is_valid():
            form.save_para_tutor(contato.id_tutor)
            messages.success(request, 'Contato de emergência atualizado com sucesso!')
            return redirect('listar_emergencia', id_tutor=id_tutor)
    else:
        form = ContatoEmergenciaForm(instance=contato, tutor=contato.id_tutor)

    return render(request, 'emergencia/editar.html', {'form': form, 'contato': contato})


def excluir(request, id_tutor, id_contato):
    bloqueio = _validar_tutor_logado(request, id_tutor)
    if bloqueio:
        return bloqueio

    contato = get_object_or_404(ContatoEmergencia, id_tutor=id_tutor, id_contato=id_contato)

    if request.method == 'POST':
        contato.delete()
        messages.success(request, 'Contato de emergência excluído com sucesso!')

    return redirect('listar_emergencia', id_tutor=id_tutor)


def listar(request, id_tutor):
    bloqueio = _validar_tutor_logado(request, id_tutor)
    if bloqueio:
        return bloqueio

    tutor = get_object_or_404(Tutor, pk=id_tutor)

    if request.method == 'POST':
        principal_id = request.POST.get('principal')
        if principal_id and principal_id.isdigit() and definir_contato_principal(tutor, int(principal_id)):
            # O pop-up aparece na lista e, ao clicar em OK, leva para o ambiente do usuário
            messages.success(request, 'Contato principal atualizado com sucesso!', extra_tags='ir_ambiente')
            return redirect('listar_emergencia', id_tutor=id_tutor)
        return redirect('core:index')

    contatos = (
        ContatoEmergencia.objects.filter(id_tutor=tutor)
        .select_related('id_contato')
        .order_by('-principal', 'id_contato__nome')
    )

    return render(request, 'emergencia/listar.html', {'contatos': contatos, 'tutor': tutor})
