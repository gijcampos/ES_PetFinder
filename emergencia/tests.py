from decimal import Decimal
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from notificacao.models import Notificacao
from notificacao.services import processar_monitoramento_pet
from pet.models import HistoricoLocalizacao, Pet, PetTutor
from tutor.models import Tutor, Usuario
from .models import ContatoEmergencia
from .services import notificar_ativacao_modo_fora_cidade, notificar_contatos_emergencia


class EmergenciaServiceUnitTest(TestCase):
    def setUp(self):
        self.usuario_tutor = Usuario.objects.create(
            nome='Carlos Tutor',
            email='carlos@teste.com',
            telefone='44999991111',
            senha_hash='hash',
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario_tutor, modo_fora_cidade=True)
        self.usuario_contato = Usuario.objects.create(
            nome='Maria Contato',
            email='maria@teste.com',
            telefone='44988882222',
            senha_hash='hash',
        )
        ContatoEmergencia.objects.create(
            id_contato=self.usuario_contato,
            id_tutor=self.tutor,
            parentesco=ContatoEmergencia.Parentesco.MAE,
        )
        self.pet = Pet.objects.create(id_coleira='COL000099', nome='Pipoca')
        PetTutor.objects.create(id_coleira=self.pet, id_tutor=self.tutor)
        self.loc = HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=timezone.now(),
            latitude=Decimal('-24.048000'),
            longitude=Decimal('-52.378200'),
        )

    def test_notificar_contatos_emergencia_usa_dados_do_usuario_vinculado_e_grava_notificacao(self):
        enviado = notificar_contatos_emergencia(self.pet, self.tutor, self.loc, distancia_metros=120)

        self.assertTrue(enviado)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['maria@teste.com'])
        self.assertIn('Maria Contato', mail.outbox[0].body)
        self.assertIn('Pipoca', mail.outbox[0].body)
        self.assertIn('-24.048000,-52.378200', mail.outbox[0].body)
        self.assertIn('44999991111', mail.outbox[0].body)

        notifs = Notificacao.objects.filter(
            id_usuario=self.usuario_contato,
            tipo=Notificacao.Tipo.AVISO_CONTATO,
        )
        self.assertEqual(notifs.count(), 1)
        self.assertIn('Pipoca', notifs.first().mensagem)

    def test_notificar_ativacao_modo_fora_cidade_avisa_contato(self):
        enviado = notificar_ativacao_modo_fora_cidade(self.tutor)

        self.assertTrue(enviado)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['maria@teste.com'])
        self.assertIn('Pipoca', mail.outbox[0].body)
        self.assertIn('44999991111', mail.outbox[0].body)
        self.assertEqual(
            Notificacao.objects.filter(
                id_usuario=self.usuario_contato,
                tipo=Notificacao.Tipo.AVISO_CONTATO,
            ).count(),
            1,
        )

    def test_observer_so_aciona_contato_emergencia_com_modo_fora_cidade_ativo(self):
        # Com modo desativado: apenas e-mail do tutor (HU007)
        self.tutor.modo_fora_cidade = False
        self.tutor.save()
        processar_monitoramento_pet(self.pet, self.tutor, -24.045800, -52.378200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['carlos@teste.com'])

        # Com modo ativado após cooldown: e-mail para o tutor E para o contato de emergência
        mail.outbox.clear()
        self.tutor.modo_fora_cidade = True
        self.tutor.save()
        Notificacao.objects.all().delete()
        processar_monitoramento_pet(self.pet, self.tutor, -24.045800, -52.378200)
        destinatarios = [dest for e in mail.outbox for dest in e.to]
        self.assertIn('carlos@teste.com', destinatarios)
        self.assertIn('maria@teste.com', destinatarios)
