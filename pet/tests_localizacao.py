from decimal import Decimal
import json
from unittest.mock import patch

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from emergencia.models import ContatoEmergencia
from endereco.models import Endereco
from notificacao.models import Notificacao
from pet.models import HistoricoLocalizacao, Pet, PetTutor
from pet.services import LocalizacaoInvalida, registrar_localizacao
from tutor.models import Tutor, Usuario


class LocalizacaoColeiraPublicaTest(TestCase):
    """
    Testes da HU012: página pública da coleira (/pet/<id>/encontrado/),
    API pública de registro (/pet/<id>/localizacao/), cadeia posição -> alerta
    e exibição na API em tempo real (/pet/api/localizacao/<id>/).
    """

    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="Paula Tutora",
            email="paula.loc@teste.com",
            telefone="44999991234",
            senha_hash="hash",
        )
        self.tutor = Tutor.objects.create(
            id_tutor=self.usuario,
            modo_fora_cidade=False,
        )
        self.endereco = Endereco.objects.create(
            id_tutor=self.tutor,
            cep="87300000",
            logradouro="Rua Guarapuava",
            numero="1000",
            bairro="Centro",
            cidade="Campo Mourão",
            estado="PR",
            latitude=Decimal("-24.045800"),
            longitude=Decimal("-52.378200"),
        )
        self.pet = Pet.objects.create(
            id_coleira="COL000120",
            nome="Mel",
            especie="Cachorro",
            raca="Poodle",
            idade=4,
        )
        PetTutor.objects.create(id_coleira=self.pet, id_tutor=self.tutor)

    # ===== PÁGINA PÚBLICA DA COLEIRA =====

    def test_pagina_pet_encontrado_abre_sem_login_e_exibe_dados_do_pet_e_tutor(self):
        url = reverse("pet:pet_encontrado", args=[self.pet.id_coleira])
        resp = self.client.get(url)

        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "pet/pet_encontrado.html")
        self.assertContains(resp, "Mel")
        self.assertContains(resp, "Cachorro")
        self.assertContains(resp, "Poodle")
        self.assertContains(resp, "Paula Tutora")
        self.assertContains(resp, "44999991234")

    def test_pagina_pet_encontrado_coleira_inexistente_retorna_404(self):
        url = reverse("pet:pet_encontrado", args=["COL999999"])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)

    # ===== SERVIÇO registrar_localizacao =====

    def test_registrar_localizacao_salva_no_historico_com_6_casas(self):
        reg = registrar_localizacao(self.pet, "-24,04580123", "-52.37820456")

        self.assertEqual(HistoricoLocalizacao.objects.count(), 1)
        self.assertEqual(reg.latitude, Decimal("-24.045801"))
        self.assertEqual(reg.longitude, Decimal("-52.378205"))
        self.assertIsNotNone(reg.data_hora)

    def test_registrar_localizacao_recusa_coordenadas_invalidas_sem_gravar(self):
        casos_invalidos = [
            (None, "-52.378200"),
            ("-24.045800", None),
            ("abc", "-52.378200"),
            ("-24.045800", "xyz"),
            ("91.0", "-52.378200"),
            ("-90.1", "-52.378200"),
            ("-24.045800", "180.5"),
            ("-24.045800", "-181.0"),
            ("NaN", "-52.378200"),
        ]
        for lat, lon in casos_invalidos:
            with self.assertRaises(LocalizacaoInvalida):
                registrar_localizacao(self.pet, lat, lon)

        self.assertEqual(HistoricoLocalizacao.objects.count(), 0)

    # ===== API PÚBLICA POST /pet/<id>/localizacao/ =====

    def test_api_localizacao_aceita_json_e_formulario_e_atualiza_tempo_real(self):
        url_post = reverse("pet:registrar_localizacao_pet", args=[self.pet.id_coleira])

        resp_json = self.client.post(
            url_post,
            data=json.dumps({"latitude": -24.045805, "longitude": -52.378200}),
            content_type="application/json",
        )
        self.assertEqual(resp_json.status_code, 201)
        corpo = json.loads(resp_json.content)
        self.assertTrue(corpo["ok"])
        self.assertIn("Obrigado", corpo["mensagem"])

        resp_form = self.client.post(
            url_post,
            data={"latitude": "-24.045806", "longitude": "-52.378201"},
        )
        self.assertEqual(resp_form.status_code, 201)
        self.assertEqual(HistoricoLocalizacao.objects.count(), 2)

        # Verifica atualização na API em tempo real
        resp_rt = self.client.get(reverse("pet:api_localizacao_tempo_real", args=[self.pet.id_coleira]))
        self.assertEqual(resp_rt.status_code, 200)
        rt = json.loads(resp_rt.content)
        self.assertTrue(rt["tem_localizacao"])
        self.assertTrue(rt["ao_vivo"])
        self.assertTrue(rt["dentro_raio"])
        self.assertAlmostEqual(rt["latitude"], -24.045806, places=6)
        self.assertIn("ultima_atualizacao", rt)

    def test_api_localizacao_recusa_coleira_inexistente_e_payloads_invalidos(self):
        resp_404 = self.client.post(
            reverse("pet:registrar_localizacao_pet", args=["COL999999"]),
            data=json.dumps({"latitude": -24.0458, "longitude": -52.3782}),
            content_type="application/json",
        )
        self.assertEqual(resp_404.status_code, 404)

        url = reverse("pet:registrar_localizacao_pet", args=[self.pet.id_coleira])

        resp_json_quebrado = self.client.post(url, data="{invalido", content_type="application/json")
        self.assertEqual(resp_json_quebrado.status_code, 400)

        resp_lista = self.client.post(url, data="[1, 2]", content_type="application/json")
        self.assertEqual(resp_lista.status_code, 400)

        resp_fora_intervalo = self.client.post(
            url,
            data=json.dumps({"latitude": 95, "longitude": -52.3782}),
            content_type="application/json",
        )
        self.assertEqual(resp_fora_intervalo.status_code, 400)

        self.assertEqual(HistoricoLocalizacao.objects.count(), 0)

    # ===== CADEIA POSIÇÃO -> ALERTA (HU007 / HU011) =====

    def test_posicao_fora_do_raio_dispara_alerta_e_contato_emergencia(self):
        self.tutor.modo_fora_cidade = True
        self.tutor.save()
        contato_usr = Usuario.objects.create(
            nome="Lucas Contato",
            email="lucas.emerg@teste.com",
            telefone="44988880000",
            senha_hash="hash",
        )
        ContatoEmergencia.objects.create(
            id_contato=contato_usr,
            id_tutor=self.tutor,
            parentesco=ContatoEmergencia.Parentesco.AMIGO_A,
        )

        url = reverse("pet:registrar_localizacao_pet", args=[self.pet.id_coleira])
        # ~200m de distância da casa (> 10m)
        resp = self.client.post(
            url,
            data=json.dumps({"latitude": -24.047600, "longitude": -52.378200}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(HistoricoLocalizacao.objects.count(), 1)
        self.assertEqual(
            Notificacao.objects.filter(id_coleira=self.pet, tipo=Notificacao.Tipo.SAIDA_RAIO).count(),
            1,
        )
        self.assertEqual(
            Notificacao.objects.filter(id_coleira=self.pet, tipo=Notificacao.Tipo.AVISO_CONTATO).count(),
            1,
        )

        # Deve ter enviado e-mail para a tutora (HU007) e para o contato de emergência (HU011)
        destinatarios = [dest for email in mail.outbox for dest in email.to]
        self.assertIn("paula.loc@teste.com", destinatarios)
        self.assertIn("lucas.emerg@teste.com", destinatarios)

    @patch("notificacao.observers.send_mail", side_effect=RuntimeError("SMTP indisponível"))
    def test_falha_no_envio_de_email_nao_perde_localizacao(self, _mock_send_mail):
        url = reverse("pet:registrar_localizacao_pet", args=[self.pet.id_coleira])
        resp = self.client.post(
            url,
            data=json.dumps({"latitude": -24.047600, "longitude": -52.378200}),
            content_type="application/json",
        )

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(HistoricoLocalizacao.objects.count(), 1)
