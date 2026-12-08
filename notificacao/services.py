from math import radians, sin, cos, sqrt, atan2
from django.utils import timezone
from datetime import timedelta
from .models import Notificacao
from pet.models import HistoricoLocalizacao
from core.observers import Subject
from .observers import (
    NotificacaoBancoObserver,
    EmailAlertaObserver,
    ContatoEmergenciaObserver,
)


def calcular_distancia_metros(lat1, lon1, lat2, lon2):
    """Calcula a distância em metros entre duas coordenadas geográficas."""
    R = 6371000  # Raio da Terra em metros

    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)

    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c


# ===== SUBJECT =====

def criar_monitor_padrao() -> Subject:
    """Instancia o Subject e anexa todos os observers responsáveis pelas reações de alerta."""
    monitor = Subject()
    monitor.anexar(NotificacaoBancoObserver())
    monitor.anexar(EmailAlertaObserver())
    monitor.anexar(ContatoEmergenciaObserver())
    return monitor


def processar_monitoramento_pet(
    pet,
    tutor,
    endereco_tutor_lat,
    endereco_tutor_lon,
    monitor: Subject = None,
    agora=None,
):
    """
    Função principal que gerencia todas as regras da Issue #7:
    - Saída de raio (> 10m)
    - Retorno ao raio (<= 10m)
    - Perda de sinal GPS (sem atualização recente)
    """
    if monitor is None:
        monitor = criar_monitor_padrao()

    agora = agora or timezone.now()

    # Pega o histórico mais recente do pet
    historico_recente = HistoricoLocalizacao.objects.filter(id_coleira=pet).order_by('-data_hora').first()

    if not historico_recente:
        return  # Sem nenhuma localização registrada

    # --- 1. VERIFICAÇÃO DE PERDA DE SINAL GPS ---
    limiar_perda_sinal = agora - timedelta(hours=2)
    if historico_recente.data_hora < limiar_perda_sinal:
        ultima_alerta_gps = Notificacao.objects.filter(
            id_coleira=pet,
            id_usuario=tutor.id_tutor,
            tipo=Notificacao.Tipo.AVISO_CONTATO,
        ).order_by('-data_hora').first()

        if not ultima_alerta_gps or (agora - ultima_alerta_gps.data_hora) > timedelta(hours=24):
            monitor.notificar("PERDA_SINAL_GPS", {
                "pet": pet,
                "tutor": tutor,
                "historico_recente": historico_recente,
                "agora": agora,
            })
        return

    # --- 2. CÁLCULO DE DISTÂNCIA (SAÍDA E RETORNO AO RAIO) ---
    distancia = calcular_distancia_metros(
        lat1=endereco_tutor_lat,
        lon1=endereco_tutor_lon,
        lat2=float(historico_recente.latitude),
        lon2=float(historico_recente.longitude)
    )

    ultima_movimentacao = Notificacao.objects.filter(
        id_coleira=pet,
        tipo=Notificacao.Tipo.SAIDA_RAIO
    ).order_by('-data_hora').first()

    estava_fora = ultima_movimentacao and "saiu" in ultima_movimentacao.mensagem.lower()

    dados_evento = {
        "pet": pet,
        "tutor": tutor,
        "historico_recente": historico_recente,
        "distancia_metros": distancia,
        "agora": agora,
    }

    # CASO A: PET SAIU DO RAIO (> 10 metros)
    if distancia > 10:
        if not estava_fora or (agora - ultima_movimentacao.data_hora) > timedelta(minutes=5):
            monitor.notificar("SAIDA_RAIO", dados_evento)

    # CASO B: PET RETORNOU PARA O RAIO SEGURO (<= 10 metros)
    elif distancia <= 10 and estava_fora:
        monitor.notificar("RETORNO_RAIO", dados_evento)


# ===== CONSULTA E LEITURA DE NOTIFICAÇÕES =====

def listar_notificacoes_usuario(id_usuario, apenas_nao_lidas: bool = False):
    """Lista as notificações de um usuário da mais recente para a mais antiga."""
    qs = (
        Notificacao.objects.filter(id_usuario_id=id_usuario)
        .select_related('id_coleira', 'id_tutor_origem__id_tutor')
        .order_by('-data_hora', '-id_notificacao')
    )
    if apenas_nao_lidas:
        qs = qs.filter(lida=False)
    return qs


def contar_notificacoes_nao_lidas(id_usuario) -> int:
    return Notificacao.objects.filter(id_usuario_id=id_usuario, lida=False).count()


def marcar_notificacao_como_lida(id_notificacao, id_usuario) -> bool:
    """Marca uma notificação como lida apenas se pertencer ao usuário informado."""
    atualizadas = Notificacao.objects.filter(
        pk=id_notificacao,
        id_usuario_id=id_usuario,
    ).update(lida=True)
    return atualizadas > 0


def marcar_todas_como_lidas(id_usuario) -> int:
    """Marca todas as notificações não lidas do usuário como lidas."""
    return Notificacao.objects.filter(
        id_usuario_id=id_usuario,
        lida=False,
    ).update(lida=True)