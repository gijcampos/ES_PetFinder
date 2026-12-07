# emergencia/services.py
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from django.db import transaction
from emergencia.models import ContatoEmergencia
from notificacao.models import Notificacao
from pet.models import PetTutor


def notificar_ativacao_modo_fora_cidade(tutor):
    """
    Avisa os contatos de emergência por e-mail e registra uma notificação no banco
    quando o tutor ativa o modo 'Fora da cidade' (HU011).
    """
    if not tutor.modo_fora_cidade:
        return False

    contatos = list(ContatoEmergencia.objects.filter(id_tutor=tutor).select_related('id_contato'))
    if not contatos:
        return False

    pets = [
        v.id_coleira
        for v in PetTutor.objects.filter(id_tutor=tutor).select_related('id_coleira')
    ]
    nomes_pets = ', '.join(p.nome for p in pets) if pets else 'sem pets cadastrados'
    primeiro_pet = pets[0] if pets else None
    telefone_tutor = getattr(tutor.id_tutor, 'telefone', None) or 'Não informado'
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'petfinder@gmail.com')
    agora = timezone.now()

    for contato in contatos:
        usuario_contato = contato.id_contato
        Notificacao.objects.create(
            id_usuario=usuario_contato,
            id_tutor_origem=tutor,
            id_coleira=primeiro_pet,
            tipo=Notificacao.Tipo.AVISO_CONTATO,
            data_hora=agora,
            mensagem=(
                f"{tutor.id_tutor.nome} ativou o modo 'Fora da cidade' "
                f"(pets: {nomes_pets}). Contato: {telefone_tutor}."
            )[:255],
            lida=False,
        )

        if not usuario_contato.email:
            continue

        assunto = "PetFinder - Tutor ativou o modo 'Fora da cidade'"
        mensagem = (
            f"Olá {usuario_contato.nome},\n\n"
            f"O tutor {tutor.id_tutor.nome} ativou o modo 'Fora da cidade' no PetFinder "
            f"e conta com você como contato de emergência.\n\n"
            f"Pets vinculados: {nomes_pets}\n"
            f"Contato do tutor: {telefone_tutor} | {tutor.id_tutor.email}\n\n"
            f"Caso algum pet saia do raio seguro, você receberá um novo alerta com a última localização."
        )
        send_mail(
            subject=assunto,
            message=mensagem,
            from_email=from_email,
            recipient_list=[usuario_contato.email],
            fail_silently=False,
        )

    return True



@transaction.atomic
def definir_contato_principal(tutor, id_contato) -> bool:
    """Define qual contato de emergência é o principal do tutor (apenas um por tutor)."""
    existe = ContatoEmergencia.objects.filter(id_tutor=tutor, id_contato_id=id_contato).exists()
    if not existe:
        return False
    ContatoEmergencia.objects.filter(id_tutor=tutor).update(principal=False)
    ContatoEmergencia.objects.filter(id_tutor=tutor, id_contato_id=id_contato).update(principal=True)
    return True

def notificar_contatos_emergencia(pet, tutor, ultima_localizacao, distancia_metros):
    if not tutor.modo_fora_cidade:
        return False

    contatos = list(ContatoEmergencia.objects.filter(id_tutor=tutor).select_related('id_contato'))
    if not contatos:
    contatos = (
        ContatoEmergencia.objects.filter(id_tutor=tutor)
        .select_related('id_contato')
        .order_by('-principal', 'id_contato__nome')
    )
    if not contatos.exists():
        return False

    # Monta link do Google Maps com a última coordenada
    link_mapa = f"https://www.google.com/maps?q={ultima_localizacao.latitude},{ultima_localizacao.longitude}"
    telefone_tutor = getattr(tutor.id_tutor, 'telefone', None) or 'Não informado'
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'petfinder@gmail.com')
    agora = timezone.now()

    for contato in contatos:
        usuario_contato = contato.id_contato
        Notificacao.objects.create(
            id_usuario=usuario_contato,
            id_tutor_origem=tutor,
            id_coleira=pet,
            tipo=Notificacao.Tipo.AVISO_CONTATO,
            data_hora=agora,
            mensagem=(
                f"Alerta de emergência: pet {pet.nome} saiu do raio ({int(distancia_metros)}m). "
                f"Tutor {tutor.id_tutor.nome}: {telefone_tutor}."
            )[:255],
            lida=False,
        )

        if not usuario_contato.email:
            continue

        assunto = "Contato de emergência - o pet saiu do endereço cadastrado!"
        mensagem = (
            f"Olá {usuario_contato.nome},\n\n"
            f"A equipe PetFinder gostaria de te notificar que o pet que você é contato de emergência:\n\n"
            f"Nome do pet: {pet.nome}\n"
            f"ID do pet: {pet.id_coleira}\n"
            f"Última localização: {link_mapa}\n"
            f"Contato do tutor ({tutor.id_tutor.nome}): {telefone_tutor} | {tutor.id_tutor.email}\n\n"
            f"Saiu do endereço favoritado, ele está a mais de {int(distancia_metros)}m do raio da residência!\n"
            f"Fique atento(a), e qualquer coisa retorne à casa para encontrá-lo!"
        )

        send_mail(
            subject=assunto,
            message=mensagem,
            from_email=from_email,
            recipient_list=[usuario_contato.email],
            fail_silently=False,
        )
    return True
