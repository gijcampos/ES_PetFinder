from decimal import Decimal
from unittest.mock import MagicMock, patch
import requests
from django.test import TestCase
from django.urls import reverse

from tutor.models import Tutor, Usuario
from .forms import EndForm
from .models import Endereco
from .services import geocodificar_endereco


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


class GeocodificacaoServiceUnitTest(TestCase):
    @patch('endereco.services.requests.get')
    def test_geocodificar_retorna_decimal_com_6_casas(self, mock_get):
        resposta = MagicMock(status_code=200)
        resposta.json.return_value = [{'lat': '-24.04581234', 'lon': '-52.37829876'}]
        mock_get.return_value = resposta

        lat, lon = geocodificar_endereco(
            logradouro='Rua Guarapuava',
            numero='1000',
            bairro='Centro',
            cidade='Campo Mourão',
            estado='PR',
            cep='87300000',
        )

        self.assertEqual(lat, Decimal('-24.045812'))
        self.assertEqual(lon, Decimal('-52.378299'))
        self.assertEqual(mock_get.call_count, 1)

    @patch('endereco.services.requests.get')
    def test_geocodificar_usa_fallback_quando_primeira_consulta_vazia(self, mock_get):
        vazio = MagicMock(status_code=200)
        vazio.json.return_value = []
        encontrado = MagicMock(status_code=200)
        encontrado.json.return_value = [{'lat': '-24.045800', 'lon': '-52.378200'}]
        mock_get.side_effect = [vazio, encontrado]

        lat, lon = geocodificar_endereco(
            logradouro='Rua Guarapuava',
            numero='99999',
            bairro='Centro',
            cidade='Campo Mourão',
            estado='PR',
            cep='87300000',
        )

        self.assertEqual(lat, Decimal('-24.045800'))
        self.assertEqual(lon, Decimal('-52.378200'))
        self.assertEqual(mock_get.call_count, 2)

    @patch('endereco.services.requests.get', side_effect=requests.Timeout('timeout'))
    def test_geocodificar_interrompe_em_falha_de_rede(self, mock_get):
        lat, lon = geocodificar_endereco(
            logradouro='Rua Guarapuava',
            numero='1000',
            bairro='Centro',
            cidade='Campo Mourão',
            estado='PR',
            cep='87300000',
        )

        self.assertIsNone(lat)
        self.assertIsNone(lon)
        self.assertEqual(mock_get.call_count, 1)


class EnderecoViewsGeocodificacaoUnitTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome='Maria Tutora',
            email='maria.end@teste.com',
            telefone='44999990000',
            senha_hash='hash',
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario, modo_fora_cidade=False)
        session = self.client.session
        session['id_usuario'] = self.usuario.pk
        session.save()

    @patch('endereco.services.geocodificar_endereco', return_value=(Decimal('-24.045800'), Decimal('-52.378200')))
    @patch('endereco.forms.requests.get')
    def test_cadastrar_preenche_latitude_e_longitude_automaticamente(self, mock_viacep, mock_geo):
        mock_viacep.return_value = MagicMock(status_code=200, json=lambda: {'cep': '87300-000'})

        resp = self.client.post(
            reverse('cadastrar'),
            data={
                'cep': '87300000',
                'logradouro': 'Rua Guarapuava',
                'numero': '1000',
                'bairro': 'Centro',
                'cidade': 'Campo Mourão',
                'estado': 'PR',
            },
        )

        self.assertRedirects(resp, reverse('cadastrar'), fetch_redirect_response=False)
        endereco = Endereco.objects.get(id_tutor=self.tutor)
        self.assertEqual(endereco.latitude, Decimal('-24.045800'))
        self.assertEqual(endereco.longitude, Decimal('-52.378200'))
        mock_geo.assert_called_once()

    @patch('endereco.services.geocodificar_endereco')
    @patch('endereco.forms.requests.get')
    def test_cadastrar_reaproveita_coordenadas_se_endereco_nao_mudou(self, mock_viacep, mock_geo):
        mock_viacep.return_value = MagicMock(status_code=200, json=lambda: {'cep': '87300-000'})
        Endereco.objects.create(
            id_tutor=self.tutor,
            cep='87300000',
            logradouro='Rua Guarapuava',
            numero='1000',
            bairro='Centro',
            cidade='Campo Mourão',
            estado='PR',
            latitude=Decimal('-24.045800'),
            longitude=Decimal('-52.378200'),
        )

        self.client.post(
            reverse('cadastrar'),
            data={
                'cep': '87300000',
                'logradouro': 'Rua Guarapuava',
                'numero': '1000',
                'bairro': 'Centro',
                'cidade': 'Campo Mourão',
                'estado': 'PR',
            },
        )

        endereco = Endereco.objects.get(id_tutor=self.tutor)
        self.assertEqual(endereco.latitude, Decimal('-24.045800'))
        self.assertEqual(endereco.longitude, Decimal('-52.378200'))
        mock_geo.assert_not_called()

    @patch('endereco.services.geocodificar_endereco', return_value=(Decimal('-24.060000'), Decimal('-52.390000')))
    @patch('endereco.forms.requests.get')
    def test_editar_atualiza_coordenadas_quando_endereco_muda(self, mock_viacep, mock_geo):
        mock_viacep.return_value = MagicMock(status_code=200, json=lambda: {'cep': '87301-899'})
        endereco = Endereco.objects.create(
            id_tutor=self.tutor,
            cep='87300000',
            logradouro='Rua Guarapuava',
            numero='1000',
            bairro='Centro',
            cidade='Campo Mourão',
            estado='PR',
            latitude=Decimal('-24.045800'),
            longitude=Decimal('-52.378200'),
        )

        resp = self.client.post(
            reverse('editar', args=[endereco.pk]),
            data={
                'cep': '87301899',
                'logradouro': 'Via Rosalina Maria dos Santos',
                'numero': '1233',
                'bairro': 'Vila Carolo',
                'cidade': 'Campo Mourão',
                'estado': 'PR',
            },
        )

        self.assertRedirects(resp, reverse('cadastrar'), fetch_redirect_response=False)
        endereco.refresh_from_db()
        self.assertEqual(endereco.latitude, Decimal('-24.060000'))
        self.assertEqual(endereco.longitude, Decimal('-52.390000'))
        mock_geo.assert_called_once()
