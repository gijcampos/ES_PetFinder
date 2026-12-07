from decimal import Decimal
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from pet.models import HistoricoLocalizacao, Pet
from tutor.models import Tutor, Usuario
from .models import ContatoEmergencia
from .services import notificar_contatos_emergencia


class EmergenciaServiceUnitTest(TestCase):
    def test_notificar_contatos_emergencia_usa_dados_do_usuario_vinculado(self):
        usuario_tutor = Usuario.objects.create(
            nome='Carlos Tutor',
            email='carlos@teste.com',
            telefone='44999991111',
            senha_hash='hash',
        )
        tutor = Tutor.objects.create(id_tutor=usuario_tutor, modo_fora_cidade=True)
        usuario_contato = Usuario.objects.create(
            nome='Maria Contato',
            email='maria@teste.com',
            telefone='44988882222',
            senha_hash='hash',
        )
        ContatoEmergencia.objects.create(
            id_contato=usuario_contato,
            id_tutor=tutor,
            parentesco=ContatoEmergencia.Parentesco.MAE,
        )
        pet = Pet.objects.create(id_coleira='COL000099', nome='Pipoca')
        loc = HistoricoLocalizacao.objects.create(
            id_coleira=pet,
            data_hora=timezone.now(),
            latitude=Decimal('-24.048000'),
            longitude=Decimal('-52.378200'),
        )

        enviado = notificar_contatos_emergencia(pet, tutor, loc, distancia_metros=120)

        self.assertTrue(enviado)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['maria@teste.com'])
        self.assertIn('Maria Contato', mail.outbox[0].body)
        self.assertIn('44999991111', mail.outbox[0].body)
