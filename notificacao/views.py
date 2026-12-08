from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from . import services


def listar_notificacoes(request):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    apenas_nao_lidas = request.GET.get('nao_lidas') in ['1', 'true', 'on']
    notificacoes = services.listar_notificacoes_usuario(
        id_usuario,
        apenas_nao_lidas=apenas_nao_lidas,
    )
    total_nao_lidas = services.contar_notificacoes_nao_lidas(id_usuario)

    return render(request, 'notificacao/listar.html', {
        'notificacoes': notificacoes,
        'total_nao_lidas': total_nao_lidas,
        'apenas_nao_lidas': apenas_nao_lidas,
    })


def marcar_lida(request, id_notificacao):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    if request.method == 'POST':
        services.marcar_notificacao_como_lida(id_notificacao, id_usuario)

    return redirect('notificacao:listar')


def marcar_todas_lidas(request):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return redirect('tutor:login')

    if request.method == 'POST':
        services.marcar_todas_como_lidas(id_usuario)

    return redirect('notificacao:listar')


def api_listar_notificacoes(request):
    id_usuario = request.session.get('id_usuario')
    if not id_usuario:
        return JsonResponse({'erro': 'Autenticação necessária.'}, status=401)

    apenas_nao_lidas = request.GET.get('nao_lidas') in ['1', 'true', 'on']
    notificacoes = services.listar_notificacoes_usuario(
        id_usuario,
        apenas_nao_lidas=apenas_nao_lidas,
    )
    itens = [
        {
            'id_notificacao': n.id_notificacao,
            'tipo': n.tipo,
            'mensagem': n.mensagem,
            'lida': n.lida,
            'data_hora': timezone.localtime(n.data_hora).strftime('%d/%m/%Y %H:%M'),
            'id_coleira': n.id_coleira_id,
            'pet_nome': n.id_coleira.nome if n.id_coleira_id else None,
        }
        for n in notificacoes
    ]
    return JsonResponse({
        'total_nao_lidas': services.contar_notificacoes_nao_lidas(id_usuario),
        'notificacoes': itens,
    })
