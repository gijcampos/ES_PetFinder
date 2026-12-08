from typing import Any
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from core.observers import Observer
from emergencia.services import notificar_contatos_emergencia
from .models import Notificacao


class NotificacaoBancoObserver(Observer):
    """
    Observer concreto responsável por registrar os alertas na tabela `notificacao`.
    """

    def atualizar(self, evento: str, dados: dict[str, Any]) -> None:
        pet = dados["pet"]
        tutor = dados["tutor"]
        usuario = tutor.id_tutor
        agora = dados.get("agora", timezone.now())
        historico = dados.get("historico_recente")
        hora_local = (
            timezone.localtime(historico.data_hora).strftime("%d/%m/%Y %H:%M")
            if historico
            else timezone.localtime(agora).strftime("%d/%m/%Y %H:%M")
        )

        if evento == "PERDA_SINAL_GPS":
            Notificacao.objects.create(
                id_usuario=usuario,
                id_tutor_origem=tutor,
                id_coleira=pet,
                tipo=Notificacao.Tipo.AVISO_CONTATO,
                data_hora=agora,
                mensagem=f"Perda de sinal GPS detectada para o pet {pet.nome} (último sinal: {hora_local}).",
                lida=False,
            )
        elif evento == "SAIDA_RAIO":
            coord = f" (Lat {historico.latitude}, Lon {historico.longitude})" if historico else ""
            Notificacao.objects.create(
                id_usuario=usuario,
                id_tutor_origem=tutor,
                id_coleira=pet,
                tipo=Notificacao.Tipo.SAIDA_RAIO,
                data_hora=agora,
                mensagem=f"Pet {pet.nome} saiu do raio de 10m às {hora_local}{coord}.",
                lida=False,
            )
        elif evento == "RETORNO_RAIO":
            Notificacao.objects.create(
                id_usuario=usuario,
                id_tutor_origem=tutor,
                id_coleira=pet,
                tipo=Notificacao.Tipo.SAIDA_RAIO,
                data_hora=agora,
                mensagem=f"Pet {pet.nome} retornou para dentro do raio de 10m às {hora_local}.",
                lida=False,
            )


class EmailAlertaObserver(Observer):
    """
    Observer concreto responsável por disparar os e-mails de alerta ao tutor.
    """

    def atualizar(self, evento: str, dados: dict[str, Any]) -> None:
        pet = dados["pet"]
        tutor = dados["tutor"]
        usuario = tutor.id_tutor
        historico = dados["historico_recente"]
        data_local = timezone.localtime(historico.data_hora)

        if evento == "PERDA_SINAL_GPS":
            assunto = "[Alerta] Possível perda de sinal GPS do pet"
            mensagem = (
                f"Olá {usuario.nome},\n\n"
                f"Aviso importante da equipe PetFinder:\n"
                f"Não recebemos atualizações de localização do pet {pet.nome} "
                f"desde {data_local.strftime('%d/%m/%Y às %H:%M')}.\n"
                f"Pode haver perda de sinal GPS na coleira. Verifique o dispositivo!"
            )
        elif evento == "SAIDA_RAIO":
            assunto = "Seu pet saiu do endereço cadastrado!"
            mensagem = (
                f"Olá {usuario.nome},\n\n"
                f"A equipe PetFinder gostaria de te notificar que o seu pet:\n"
                f"- Nome do pet: {pet.nome}\n"
                f"- ID do pet: {pet.id_coleira}\n"
                f"- Horário: {data_local.strftime('%d/%m/%Y às %H:%M')}\n"
                f"- Localização atual: Lat {historico.latitude}, Lon {historico.longitude}\n\n"
                f"Saiu do seu endereço favoritado! Ele está a mais de 10m do raio da residência.\n"
                f"Fique atenta(o)!"
            )
        elif evento == "RETORNO_RAIO":
            assunto = "Seu pet retornou para o raio seguro!"
            mensagem = (
                f"Olá {usuario.nome},\n\n"
                f"Boas notícias! O seu pet {pet.nome} retornou para dentro do raio de segurança de 10 metros "
                f"do endereço cadastrado às {data_local.strftime('%H:%M')}.\n"
                f"Ele está seguro!"
            )
        else:
            return

        send_mail(
            subject=assunto,
            message=mensagem,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "petfinder@gmail.com"),
            recipient_list=[usuario.email],
            fail_silently=False,
        )


class ContatoEmergenciaObserver(Observer):
    """
    Observer concreto responsável por acionar os contatos de emergência
    caso o pet saia do raio enquanto o tutor estiver com o modo fora da cidade ativo.
    """

    def atualizar(self, evento: str, dados: dict[str, Any]) -> None:
        if evento != "SAIDA_RAIO":
            return

        tutor = dados["tutor"]
        if tutor.modo_fora_cidade:
            notificar_contatos_emergencia(
                pet=dados["pet"],
                tutor=tutor,
                ultima_localizacao=dados["historico_recente"],
                distancia_metros=dados["distancia_metros"],
            )