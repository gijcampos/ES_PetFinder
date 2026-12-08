from datetime import timedelta
from decimal import Decimal
import json

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tutor.models import Tutor, Usuario
from pet.models import Pet, HistoricoLocalizacao
from .models import Notificacao
from .services import processar_monitoramento_pet


class MonitoramentoGeofenceUnitTest(TestCase):
    """
    Testes de unidade para validar as regras da HU007 e o disparo do padrão Observer
    durante o monitoramento de rastreio e histórico de localização do pet.
    """

    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="João Tutor",
            email="joao@teste.com",
            telefone="44999999999",
            senha_hash="hash_senha_teste",
        )
        self.tutor = Tutor.objects.create(
            id_tutor=self.usuario,
            modo_fora_cidade=False,
        )
        self.pet = Pet.objects.create(
            id_coleira="COL000001",
            nome="Bolinha",
            especie="Cachorro",
        )
        # Coordenada base da residência do tutor
        self.lat_casa = -24.045800
        self.lon_casa = -52.378200

    def test_dispara_observers_de_notificacao_e_email_quando_pet_sai_do_raio(self):
        agora = timezone.now()
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=agora,
            latitude=Decimal("-24.047150"),
            longitude=Decimal("-52.378200"),
        )

        processar_monitoramento_pet(
            pet=self.pet,
            tutor=self.tutor,
            endereco_tutor_lat=self.lat_casa,
            endereco_tutor_lon=self.lon_casa,
            agora=agora,
        )

        notificacoes = Notificacao.objects.filter(id_coleira=self.pet)
        self.assertEqual(notificacoes.count(), 1)
        notif = notificacoes.first()
        self.assertEqual(notif.tipo, Notificacao.Tipo.SAIDA_RAIO)
        self.assertIn("saiu do raio", notif.mensagem)
        self.assertIn("Bolinha", notif.mensagem)
        self.assertIn("-24.047150", notif.mensagem)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["joao@teste.com"])
        self.assertIn("Bolinha", mail.outbox[0].body)
        self.assertIn("-24.047150", mail.outbox[0].body)

    def test_nao_dispara_alerta_quando_pet_permanece_dentro_do_raio_seguro(self):
        agora = timezone.now()
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=agora,
            latitude=Decimal("-24.045810"),
            longitude=Decimal("-52.378200"),
        )

        processar_monitoramento_pet(
            pet=self.pet,
            tutor=self.tutor,
            endereco_tutor_lat=self.lat_casa,
            endereco_tutor_lon=self.lon_casa,
            agora=agora,
        )

        self.assertEqual(Notificacao.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_respeita_intervalo_minimo_entre_notificacoes_repetidas(self):
        t0 = timezone.now()
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=t0,
            latitude=Decimal("-24.047150"),
            longitude=Decimal("-52.378200"),
        )

        # Primeiro alerta dispara
        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=t0)
        self.assertEqual(Notificacao.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

        # 2 minutos depois ainda fora do raio -> não repete
        t1 = t0 + timedelta(minutes=2)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=t1,
            latitude=Decimal("-24.047200"),
            longitude=Decimal("-52.378200"),
        )
        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=t1)
        self.assertEqual(Notificacao.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

        # 6 minutos depois -> passa do intervalo mínimo e reenvia
        t2 = t0 + timedelta(minutes=6)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=t2,
            latitude=Decimal("-24.047250"),
            longitude=Decimal("-52.378200"),
        )
        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=t2)
        self.assertEqual(Notificacao.objects.count(), 2)
        self.assertEqual(len(mail.outbox), 2)

    def test_dispara_alerta_de_retorno_quando_pet_volta_ao_raio(self):
        t0 = timezone.now()
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=t0,
            latitude=Decimal("-24.047150"),
            longitude=Decimal("-52.378200"),
        )
        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=t0)
        self.assertEqual(Notificacao.objects.count(), 1)

        # Retorna para dentro do raio (<= 10m)
        t1 = t0 + timedelta(minutes=3)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=t1,
            latitude=Decimal("-24.045805"),
            longitude=Decimal("-52.378200"),
        )
        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=t1)

        self.assertEqual(Notificacao.objects.count(), 2)
        ultima = Notificacao.objects.order_by("-data_hora", "-id_notificacao").first()
        self.assertIn("retornou", ultima.mensagem.lower())
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("retornou", mail.outbox[1].subject.lower())

    def test_dispara_alerta_de_perda_de_sinal_gps_com_cooldown_24h(self):
        agora = timezone.now()
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=agora - timedelta(hours=3),
            latitude=Decimal("-24.045800"),
            longitude=Decimal("-52.378200"),
        )

        processar_monitoramento_pet(self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=agora)
        self.assertEqual(Notificacao.objects.count(), 1)
        notif = Notificacao.objects.first()
        self.assertEqual(notif.tipo, Notificacao.Tipo.AVISO_CONTATO)
        self.assertIn("GPS", notif.mensagem)
        self.assertEqual(len(mail.outbox), 1)

        # Nova verificação 2h depois não deve duplicar o alerta de GPS
        processar_monitoramento_pet(
            self.pet, self.tutor, self.lat_casa, self.lon_casa, agora=agora + timedelta(hours=2)
        )
        self.assertEqual(Notificacao.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)


class NotificacaoViewsUnitTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="Carla Tutora",
            email="carla.notif@teste.com",
            telefone="44999990010",
            senha_hash="hash",
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario, modo_fora_cidade=False)

        self.outro_usuario = Usuario.objects.create(
            nome="Outro Usuário",
            email="outro.notif@teste.com",
            telefone="44999990011",
            senha_hash="hash",
        )
        self.outro_tutor = Tutor.objects.create(id_tutor=self.outro_usuario, modo_fora_cidade=False)

        self.pet = Pet.objects.create(id_coleira="COL000050", nome="Luna")

        self.n1 = Notificacao.objects.create(
            id_usuario=self.usuario,
            id_tutor_origem=self.tutor,
            id_coleira=self.pet,
            tipo=Notificacao.Tipo.SAIDA_RAIO,
            data_hora=timezone.now(),
            mensagem="Pet Luna saiu do raio de 10m.",
            lida=False,
        )
        self.n2 = Notificacao.objects.create(
            id_usuario=self.usuario,
            id_tutor_origem=self.tutor,
            id_coleira=self.pet,
            tipo=Notificacao.Tipo.SAIDA_RAIO,
            data_hora=timezone.now(),
            mensagem="Pet Luna retornou para dentro do raio de 10m.",
            lida=False,
        )
        self.n_outro = Notificacao.objects.create(
            id_usuario=self.outro_usuario,
            id_tutor_origem=self.outro_tutor,
            id_coleira=self.pet,
            tipo=Notificacao.Tipo.SAIDA_RAIO,
            data_hora=timezone.now(),
            mensagem="Alerta de outro tutor",
            lida=False,
        )

    def _logar(self, id_usuario):
        sessao = self.client.session
        sessao["id_usuario"] = id_usuario
        sessao.save()

    def test_rotas_exigem_login(self):
        resp_lista = self.client.get(reverse("notificacao:listar"))
        self.assertRedirects(resp_lista, reverse("tutor:login"), fetch_redirect_response=False)

        resp_api = self.client.get(reverse("notificacao:api_listar"))
        self.assertEqual(resp_api.status_code, 401)

    def test_listar_exibe_apenas_notificacoes_do_usuario_logado(self):
        self._logar(self.usuario.pk)
        resp = self.client.get(reverse("notificacao:listar"))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "notificacao/listar.html")
        self.assertEqual(resp.context["total_nao_lidas"], 2)
        self.assertContains(resp, "Pet Luna saiu do raio de 10m.")
        self.assertNotContains(resp, "Alerta de outro tutor")

    def test_marcar_lida_e_isolamento_entre_usuarios(self):
        self._logar(self.usuario.pk)

        # Marca a própria notificação como lida
        resp = self.client.post(reverse("notificacao:marcar_lida", args=[self.n1.pk]))
        self.assertRedirects(resp, reverse("notificacao:listar"), fetch_redirect_response=False)
        self.n1.refresh_from_db()
        self.assertTrue(self.n1.lida)

        # Tentar marcar a notificação de outro usuário não altera nada
        self.client.post(reverse("notificacao:marcar_lida", args=[self.n_outro.pk]))
        self.n_outro.refresh_from_db()
        self.assertFalse(self.n_outro.lida)

    def test_marcar_todas_como_lidas_e_api_json(self):
        self._logar(self.usuario.pk)

        resp_api_antes = self.client.get(reverse("notificacao:api_listar"))
        self.assertEqual(resp_api_antes.status_code, 200)
        dados_antes = json.loads(resp_api_antes.content)
        self.assertEqual(dados_antes["total_nao_lidas"], 2)
        self.assertEqual(len(dados_antes["notificacoes"]), 2)

        resp_todas = self.client.post(reverse("notificacao:marcar_todas_lidas"))
        self.assertRedirects(resp_todas, reverse("notificacao:listar"), fetch_redirect_response=False)

        resp_api_depois = self.client.get(reverse("notificacao:api_listar"))
        dados_depois = json.loads(resp_api_depois.content)
        self.assertEqual(dados_depois["total_nao_lidas"], 0)
        self.n_outro.refresh_from_db()
        self.assertFalse(self.n_outro.lida)
