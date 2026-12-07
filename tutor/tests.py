from django.test import TestCase
from django.urls import reverse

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
