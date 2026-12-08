from decimal import Decimal
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from notificacao.models import Notificacao
from notificacao.services import processar_monitoramento_pet
from pet.models import HistoricoLocalizacao, Pet, PetTutor
from tutor.models import Tutor, Usuario
from .models import ContatoEmergencia
from .services import definir_contato_principal, notificar_contatos_emergencia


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


class EmergenciaViewsECrudUnitTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome='Juliana Tutora',
            email='juliana.em@teste.com',
            telefone='44999990101',
            senha_hash='hash',
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario, modo_fora_cidade=False)
        self.outro_usuario = Usuario.objects.create(
            nome='Outro Tutor',
            email='outro.em@teste.com',
            telefone='44988880202',
            senha_hash='hash',
        )
        self.outro_tutor = Tutor.objects.create(id_tutor=self.outro_usuario, modo_fora_cidade=False)

    def _logar(self, id_usuario):
        sessao = self.client.session
        sessao['id_usuario'] = id_usuario
        sessao.save()

    def test_views_exigem_login_e_bloqueiam_outro_tutor(self):
        url_listar = reverse('listar_emergencia', args=[self.tutor.pk])
        url_cadastro = reverse('cadastro_emergencia', args=[self.tutor.pk])

        self.assertRedirects(self.client.get(url_listar), reverse('tutor:login'), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(url_cadastro), reverse('tutor:login'), fetch_redirect_response=False)

        self._logar(self.outro_usuario.pk)
        self.assertRedirects(self.client.get(url_listar), reverse('core:index'), fetch_redirect_response=False)
        self.assertRedirects(self.client.post(url_cadastro, data={}), reverse('core:index'), fetch_redirect_response=False)

    def test_cadastra_multiplos_contatos_com_mascara_e_garante_apenas_um_principal(self):
        self._logar(self.usuario.pk)
        url_cadastro = reverse('cadastro_emergencia', args=[self.tutor.pk])

        # Primeiro contato marcado como principal
        resp1 = self.client.post(
            url_cadastro,
            data={
                'nome': 'Pai da Juliana',
                'parentesco': 'Pai',
                'telefone': '(44) 99111-2222',
                'email': 'pai@teste.com',
                'principal': 'sim',
            },
        )
        self.assertRedirects(resp1, reverse('listar_emergencia', args=[self.tutor.pk]), fetch_redirect_response=False)

        # Segundo contato também marcado como principal -> desmarca o primeiro
        resp2 = self.client.post(
            url_cadastro,
            data={
                'nome': 'Mãe da Juliana',
                'parentesco': 'Mãe',
                'telefone': '(44) 99333-4444',
                'email': 'mae@teste.com',
                'principal': 'sim',
            },
        )
        self.assertRedirects(resp2, reverse('listar_emergencia', args=[self.tutor.pk]), fetch_redirect_response=False)

        contatos = list(ContatoEmergencia.objects.filter(id_tutor=self.tutor).select_related('id_contato'))
        self.assertEqual(len(contatos), 2)

        pai = ContatoEmergencia.objects.get(id_tutor=self.tutor, id_contato__email='pai@teste.com')
        mae = ContatoEmergencia.objects.get(id_tutor=self.tutor, id_contato__email='mae@teste.com')
        self.assertEqual(pai.id_contato.telefone, '44991112222')
        self.assertFalse(pai.principal)
        self.assertTrue(mae.principal)

    def test_recusa_email_duplicado_e_proprio_email(self):
        self._logar(self.usuario.pk)
        url_cadastro = reverse('cadastro_emergencia', args=[self.tutor.pk])

        # Próprio e-mail do tutor
        resp_proprio = self.client.post(
            url_cadastro,
            data={
                'nome': 'Eu Mesma',
                'parentesco': 'Outros',
                'telefone': '44999990101',
                'email': 'juliana.em@teste.com',
                'principal': 'nao',
            },
        )
        self.assertEqual(resp_proprio.status_code, 200)
        self.assertEqual(ContatoEmergencia.objects.filter(id_tutor=self.tutor).count(), 0)

        # Cadastra uma vez e tenta repetir o mesmo e-mail
        self.client.post(
            url_cadastro,
            data={
                'nome': 'Amigo 1',
                'parentesco': 'Amigo(a)',
                'telefone': '44988887777',
                'email': 'amigo@teste.com',
                'principal': 'nao',
            },
        )
        resp_dup = self.client.post(
            url_cadastro,
            data={
                'nome': 'Amigo Repetido',
                'parentesco': 'Amigo(a)',
                'telefone': '44988887777',
                'email': 'amigo@teste.com',
                'principal': 'nao',
            },
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(ContatoEmergencia.objects.filter(id_tutor=self.tutor).count(), 1)

    def test_editar_alterar_principal_na_lista_e_excluir_contato(self):
        c1_usr = Usuario.objects.create(nome='Contato Um', email='c1@teste.com', telefone='44911111111', senha_hash='h')
        c2_usr = Usuario.objects.create(nome='Contato Dois', email='c2@teste.com', telefone='44922222222', senha_hash='h')
        c1 = ContatoEmergencia.objects.create(id_contato=c1_usr, id_tutor=self.tutor, parentesco='Amigo(a)', principal=True)
        c2 = ContatoEmergencia.objects.create(id_contato=c2_usr, id_tutor=self.tutor, parentesco='Outros', principal=False)

        self._logar(self.usuario.pk)

        # Troca contato principal pelo POST da tela de listagem
        url_listar = reverse('listar_emergencia', args=[self.tutor.pk])
        resp_principal = self.client.post(url_listar, data={'principal': str(c2_usr.pk)})
        self.assertRedirects(resp_principal, url_listar, fetch_redirect_response=False)
        c1.refresh_from_db()
        c2.refresh_from_db()
        self.assertFalse(c1.principal)
        self.assertTrue(c2.principal)

        # Edita parentesco de c1
        url_editar = reverse('editar_emergencia', args=[self.tutor.pk, c1_usr.pk])
        resp_edit = self.client.post(url_editar, data={'parentesco': 'Cônjuge', 'principal': 'nao'})
        self.assertRedirects(resp_edit, url_listar, fetch_redirect_response=False)
        c1.refresh_from_db()
        self.assertEqual(c1.parentesco, 'Cônjuge')

        # Exclui c1 via POST (GET não exclui)
        url_excluir = reverse('excluir_emergencia', args=[self.tutor.pk, c1_usr.pk])
        self.client.get(url_excluir)
        self.assertTrue(ContatoEmergencia.objects.filter(id_tutor=self.tutor, id_contato=c1_usr).exists())

        resp_del = self.client.post(url_excluir)
        self.assertRedirects(resp_del, url_listar, fetch_redirect_response=False)
        self.assertFalse(ContatoEmergencia.objects.filter(id_tutor=self.tutor, id_contato=c1_usr).exists())
        self.assertFalse(definir_contato_principal(self.tutor, c1_usr.pk))
