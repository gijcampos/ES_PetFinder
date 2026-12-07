from decimal import Decimal
from django.core import mail
from django.test import TestCase
from django.utils import timezone
from tutor.models import Tutor, Usuario
from pet.models import Pet, HistoricoLocalizacao
from .models import Notificacao
from .services import processar_monitoramento_pet


class MonitoramentoGeofenceUnitTest(TestCase):
    """
    Testes de unidade para validar o disparo do padrão Observer durante
    o monitoramento de rastreio e histórico de localização do pet.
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
        # Arrange: registra localização a ~150m de distância (fora do raio de 10m)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=timezone.now(),
            latitude=Decimal("-24.047150"),
            longitude=Decimal("-52.378200"),
        )

        # Act
        processar_monitoramento_pet(
            pet=self.pet,
            tutor=self.tutor,
            endereco_tutor_lat=self.lat_casa,
            endereco_tutor_lon=self.lon_casa,
        )

        # Assert 1: NotificacaoBancoObserver gravou o alerta no banco
        notificacoes = Notificacao.objects.filter(id_coleira=self.pet)
        self.assertEqual(notificacoes.count(), 1)
        self.assertEqual(notificacoes.first().tipo, Notificacao.Tipo.SAIDA_RAIO)
        self.assertIn("saiu do raio", notificacoes.first().mensagem)

        # Assert 2: EmailAlertaObserver enviou o e-mail para o tutor
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["joao@teste.com"])
        self.assertIn("Bolinha", mail.outbox[0].body)

    def test_nao_dispara_alerta_quando_pet_permanece_dentro_do_raio_seguro(self):
        # Arrange: registra localização praticamente no mesmo ponto da casa (< 10m)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=timezone.now(),
            latitude=Decimal("-24.045810"),
            longitude=Decimal("-52.378200"),
        )

        # Act
        processar_monitoramento_pet(
            pet=self.pet,
            tutor=self.tutor,
            endereco_tutor_lat=self.lat_casa,
            endereco_tutor_lon=self.lon_casa,
        )

        # Assert: nenhum observer deve ter criado notificação ou enviado e-mail
        self.assertEqual(Notificacao.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)