from django.core import mail
from django.test import TestCase
from django.urls import reverse

from emergencia.models import ContatoEmergencia
from pet.models import Pet, PetTutor
from .models import Tutor, Usuario


class TutorCadastroUnitTest(TestCase):
    def test_cadastro_cria_usuario_e_tutor(self):
        response = self.client.post(
            reverse('tutor:cadastro'),
            data={
                'nome': 'Ana Silva',
                'email': 'ana@teste.com',
                'telefone': '(44) 99999-8888',
                'senha': 'senha_segura_123',
            },
        )
        self.assertRedirects(response, reverse('tutor:login'), fetch_redirect_response=False)
        usuario = Usuario.objects.get(email='ana@teste.com')
        self.assertTrue(Tutor.objects.filter(id_tutor=usuario).exists())


class ModoForaDaCidadeUnitTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome='Fernanda Tutora',
            email='fernanda@teste.com',
            telefone='44999993333',
            senha_hash='hash',
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario, modo_fora_cidade=False)
        self.outro_usuario = Usuario.objects.create(
            nome='Outro Tutor',
            email='outro.fora@teste.com',
            telefone='44988884444',
            senha_hash='hash',
        )
        Tutor.objects.create(id_tutor=self.outro_usuario, modo_fora_cidade=False)
        self.pet = Pet.objects.create(id_coleira='COL000111', nome='Toby')
        PetTutor.objects.create(id_coleira=self.pet, id_tutor=self.tutor)

    def _logar(self, id_usuario):
        sessao = self.client.session
        sessao['id_usuario'] = id_usuario
        sessao.save()

    def test_alternar_modo_exige_login_dono_e_post(self):
        url = reverse('tutor:alternar_modo_fora_cidade', args=[self.tutor.pk])

        resp_anonimo = self.client.post(url)
        self.assertRedirects(resp_anonimo, reverse('tutor:login'), fetch_redirect_response=False)

        self._logar(self.outro_usuario.pk)
        resp_outro = self.client.post(url)
        self.assertRedirects(resp_outro, reverse('core:index'), fetch_redirect_response=False)

        self._logar(self.usuario.pk)
        resp_get = self.client.get(url)
        self.assertRedirects(
            resp_get,
            reverse('tutor:editar_perfil', args=[self.tutor.pk]),
            fetch_redirect_response=False,
        )
        self.tutor.refresh_from_db()
        self.assertFalse(self.tutor.modo_fora_cidade)

    def test_ativar_sem_contato_orienta_cadastro_de_emergencia(self):
        self._logar(self.usuario.pk)
        url = reverse('tutor:alternar_modo_fora_cidade', args=[self.tutor.pk])

        resp = self.client.post(url)
        self.assertRedirects(
            resp,
            reverse('cadastro_emergencia', args=[self.tutor.pk]),
            fetch_redirect_response=False,
        )
        self.tutor.refresh_from_db()
        self.assertFalse(self.tutor.modo_fora_cidade)

    def test_ativar_e_desativar_modo_fora_cidade_notifica_contato(self):
        contato_usr = Usuario.objects.create(
            nome='João Familiar',
            email='joao.familiar@teste.com',
            telefone='44977775555',
            senha_hash='hash',
        )
        ContatoEmergencia.objects.create(
            id_contato=contato_usr,
            id_tutor=self.tutor,
            parentesco=ContatoEmergencia.Parentesco.PAI,
        )

        self._logar(self.usuario.pk)
        url = reverse('tutor:alternar_modo_fora_cidade', args=[self.tutor.pk])

        # Ativa
        resp_ativar = self.client.post(url)
        self.assertRedirects(
            resp_ativar,
            reverse('tutor:editar_perfil', args=[self.tutor.pk]),
            fetch_redirect_response=False,
        )
        self.tutor.refresh_from_db()
        self.assertTrue(self.tutor.modo_fora_cidade)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['joao.familiar@teste.com'])
        self.assertIn('Toby', mail.outbox[0].body)

        # Desativa
        resp_desativar = self.client.post(url)
        self.assertRedirects(
            resp_desativar,
            reverse('tutor:editar_perfil', args=[self.tutor.pk]),
            fetch_redirect_response=False,
        )
        self.tutor.refresh_from_db()
        self.assertFalse(self.tutor.modo_fora_cidade)

    def test_login_invalido_exibe_mensagem_de_erro_no_template(self):
        resp = self.client.post(
            reverse('tutor:login'),
            {'email': 'naoexiste@teste.com', 'senha': 'errada123'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'E-mail ou senha inválidos.')

    def test_hub_index_exibe_atalhos_notificacao_agendamento_e_historico(self):
        self._logar(self.usuario.pk)
        resp = self.client.get(reverse('core:index'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, reverse('notificacao:listar'))
        self.assertContains(resp, reverse('listar_agendamentos'))
        self.assertContains(resp, reverse('pet:historico_localizacao', args=[self.pet.id_coleira]))
