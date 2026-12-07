from unittest.mock import MagicMock, patch
from django.test import TestCase

from .forms import EndForm


class EnderecoFormUnitTest(TestCase):
    def test_rejeita_cep_com_menos_de_8_digitos(self):
        form = EndForm(
            data={
                'cep': '1234',
                'logradouro': 'Rua A',
                'numero': '10',
                'bairro': 'Centro',
                'cidade': 'Campo Mourão',
                'estado': 'PR',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('cep', form.errors)

    @patch('endereco.forms.requests.get')
    def test_rejeita_cep_inexistente_no_viacep(self, mock_get):
        resposta = MagicMock(status_code=200)
        resposta.json.return_value = {'erro': True}
        mock_get.return_value = resposta

        form = EndForm(
            data={
                'cep': '00000000',
                'logradouro': 'Rua A',
                'numero': '10',
                'bairro': 'Centro',
                'cidade': 'Campo Mourão',
                'estado': 'PR',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('cep', form.errors)
