from unittest.mock import patch

from datetime import datetime, timedelta
from decimal import Decimal
import json

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.http import HttpResponse

from endereco.models import Endereco
from pet.models import Pet, HistoricoLocalizacao, PetTutor
from pet.services import (
    calcular_distancia_metros,
    obter_endereco_base_pet,
    obter_historico_diario,
    obter_status_tempo_real_pet,
)
from tutor.models import Usuario, Tutor


class PetServicesUnitTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="João Tutor",
            email="joao.pet@teste.com",
            telefone="44999999999",
            senha_hash="hash_senha_teste",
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
            id_coleira="COL000002",
            nome="Rex",
            especie="Cachorro",
            raca="Vira-lata",
            idade=3,
        )
        PetTutor.objects.create(
            id_coleira=self.pet,
            id_tutor=self.tutor,
        )

    def test_calcular_distancia_metros_haversine(self):
        # Mesma coordenada deve retornar 0 metros
        dist_zero = calcular_distancia_metros(
            -24.045800, -52.378200, -24.045800, -52.378200
        )
        self.assertEqual(dist_zero, 0)

        # Deslocamento de ~0.002 graus de latitude corresponde a ~222 metros
        dist_fora = calcular_distancia_metros(
            -24.045800, -52.378200, -24.047800, -52.378200
        )
        self.assertGreater(dist_fora, 200)
        self.assertLess(dist_fora, 250)

    def test_obter_endereco_base_pet_via_vinculo_tutor(self):
        endereco_encontrado = obter_endereco_base_pet(self.pet)
        self.assertIsNotNone(endereco_encontrado)
        self.assertEqual(endereco_encontrado.logradouro, "Rua Guarapuava")

    def test_obter_historico_diario_detecta_saida_e_retorno_ao_raio(self):
        hoje = timezone.localdate()
        base_dt = timezone.make_aware(datetime.combine(hoje, datetime.min.time()))

        # 1. Em casa (dentro do raio)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=base_dt + timedelta(hours=8),
            latitude=Decimal("-24.045810"),
            longitude=Decimal("-52.378200"),
        )
        # 2. Saiu do raio (> 100m)
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=base_dt + timedelta(hours=9),
            latitude=Decimal("-24.048000"),
            longitude=Decimal("-52.378200"),
        )
        # 3. Voltou ao raio seguro
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=base_dt + timedelta(hours=10),
            latitude=Decimal("-24.045805"),
            longitude=Decimal("-52.378200"),
        )

        resultado = obter_historico_diario(self.pet, hoje, tutor=self.tutor)

        self.assertEqual(resultado["total_registros"], 3)
        self.assertEqual(resultado["total_saidas_raio"], 1)
        self.assertEqual(resultado["registros"][0]["titulo"], "Em casa")
        self.assertEqual(resultado["registros"][1]["titulo"], "SAÍDA DO RAIO")
        self.assertTrue(resultado["registros"][1]["fora_do_raio"])
        self.assertEqual(resultado["registros"][2]["titulo"], "Voltou ao raio seguro")

    def test_obter_status_tempo_real_pet_sem_e_com_localizacao(self):
        # Caso 1: Sem nenhuma localização registrada
        status_vazio = obter_status_tempo_real_pet(self.pet, tutor=self.tutor)
        self.assertFalse(status_vazio["tem_localizacao"])
        self.assertFalse(status_vazio["ao_vivo"])

        # Caso 2: Com localização recente (agora -> ao_vivo=True) e dentro do raio
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=timezone.now(),
            latitude=Decimal("-24.045800"),
            longitude=Decimal("-52.378200"),
        )
        status_ativo = obter_status_tempo_real_pet(
            self.pet, tutor=self.tutor, raio_seguro_metros=50
        )
        self.assertTrue(status_ativo["tem_localizacao"])
        self.assertTrue(status_ativo["ao_vivo"])
        self.assertTrue(status_ativo["dentro_raio"])
        self.assertEqual(status_ativo["distancia_metros"], 0)

    def test_api_localizacao_tempo_real_retorna_json(self):
        client = Client()
        url = reverse("pet:api_localizacao_tempo_real", args=[self.pet.id_coleira])
        response = client.get(url)

        self.assertEqual(response.status_code, 200)
        dados = json.loads(response.content)
        self.assertEqual(dados["id_coleira"], "COL000002")
        self.assertEqual(dados["nome"], "Rex")

class PetViewsAndApisUnitTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.usuario = Usuario.objects.create(
            nome="João Tutor",
            email="joao.views@teste.com",
            telefone="44999999999",
            senha_hash="hash_senha_teste",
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
            id_coleira="COL000010",
            nome="Thor",
            especie="Cachorro",
            raca="Labrador",
            idade=4,
        )
        PetTutor.objects.create(
            id_coleira=self.pet,
            id_tutor=self.tutor,
        )

    def _autenticar_sessao(self, id_usuario):
        session = self.client.session
        session["id_usuario"] = id_usuario
        session.save()

    # ===== CRUD DE PETS =====

    @patch("pet.views.render", return_value=HttpResponse("OK"))
    def test_listar_pets(self, mock_render):
        resp_anonimo = self.client.get(reverse("pet:listar_pets"))
        self.assertRedirects(resp_anonimo, reverse("tutor:login"), fetch_redirect_response=False)

        outro_usuario = Usuario.objects.create(
            nome="Outro Tutor",
            email="outro.lista@teste.com",
            telefone="44988887777",
            senha_hash="hash_outro",
        )
        outro_tutor = Tutor.objects.create(id_tutor=outro_usuario, modo_fora_cidade=False)
        pet_outro = Pet.objects.create(id_coleira="COL000099", nome="Bob", especie="Cachorro")
        PetTutor.objects.create(id_coleira=pet_outro, id_tutor=outro_tutor)

        self._autenticar_sessao(self.usuario.pk)
        response = self.client.get(reverse("pet:listar_pets"))
        self.assertEqual(response.status_code, 200)
        contexto = mock_render.call_args[0][2]
        self.assertIn(self.pet, contexto["pets"])
        self.assertNotIn(pet_outro, contexto["pets"])

    @patch("pet.views.render", return_value=HttpResponse("OK"))
    def test_cadastrar_pets_get_e_post_valido(self, mock_render):
        self._autenticar_sessao(self.usuario.pk)
        url = reverse("pet:cadastrar_pets")

        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)

        dados = {
            "id_coleira": "COL000011",
            "nome": "Mia",
            "especie": "Gato",
            "raca": "Siamês",
            "idade": 2,
            "tutor": self.tutor.pk,
        }
        resp_post = self.client.post(url, data=dados)
        self.assertRedirects(resp_post, reverse("pet:listar_pets"), fetch_redirect_response=False)
        self.assertTrue(Pet.objects.filter(id_coleira="COL000011", nome="Mia").exists())
        self.assertTrue(PetTutor.objects.filter(id_coleira_id="COL000011", id_tutor=self.tutor).exists())

    def test_cadastrar_pet_valida_obrigatorios_e_coleira_unica(self):
        self._autenticar_sessao(self.usuario.pk)
        url = reverse("pet:cadastrar_pets")

        # Sem espécie (obrigatória na HU003)
        resp_sem_especie = self.client.post(url, data={
            "id_coleira": "COL000012",
            "nome": "Bidu",
            "especie": "",
        })
        self.assertEqual(resp_sem_especie.status_code, 200)
        self.assertFalse(Pet.objects.filter(id_coleira="COL000012").exists())

        # Coleira já vinculada a outro pet (mesmo em minúsculas ou com #)
        resp_dup = self.client.post(url, data={
            "id_coleira": "#col000010",
            "nome": "Clone",
            "especie": "Cachorro",
        })
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(Pet.objects.filter(id_coleira="COL000010").count(), 1)
        self.assertEqual(Pet.objects.get(id_coleira="COL000010").nome, "Thor")

    @patch("pet.views.render", return_value=HttpResponse("OK"))
    def test_editar_pets_get_e_post(self, mock_render):
        self._autenticar_sessao(self.usuario.pk)
        url = reverse("pet:editar_pets", args=[self.pet.id_coleira])

        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)

        dados_atualizados = {
            "id_coleira": self.pet.id_coleira,
            "nome": "Thor Atualizado",
            "especie": "Cachorro",
            "raca": "Labrador",
            "idade": 5,
            "tutor": self.tutor.pk,
        }
        resp_post = self.client.post(url, data=dados_atualizados)
        self.assertRedirects(resp_post, reverse("pet:listar_pets"), fetch_redirect_response=False)

        self.pet.refresh_from_db()
        self.assertEqual(self.pet.nome, "Thor Atualizado")
        self.assertEqual(self.pet.idade, 5)

    def test_editar_e_excluir_bloqueiam_outro_tutor(self):
        outro_usuario = Usuario.objects.create(
            nome="Invasor",
            email="invasor@teste.com",
            telefone="44988886666",
            senha_hash="hash_invasor",
        )
        Tutor.objects.create(id_tutor=outro_usuario, modo_fora_cidade=False)
        self._autenticar_sessao(outro_usuario.pk)

        resp_edit = self.client.post(
            reverse("pet:editar_pets", args=[self.pet.id_coleira]),
            data={"nome": "Hackeado", "especie": "Gato"},
        )
        self.assertRedirects(resp_edit, reverse("pet:listar_pets"), fetch_redirect_response=False)
        self.pet.refresh_from_db()
        self.assertEqual(self.pet.nome, "Thor")

        resp_del = self.client.post(reverse("pet:excluir_pets", args=[self.pet.id_coleira]))
        self.assertRedirects(resp_del, reverse("pet:listar_pets"), fetch_redirect_response=False)
        self.assertTrue(Pet.objects.filter(id_coleira=self.pet.id_coleira).exists())

    def test_excluir_pets_get_e_post(self):
        self._autenticar_sessao(self.usuario.pk)
        url = reverse("pet:excluir_pets", args=[self.pet.id_coleira])

        resp_get = self.client.get(url)
        self.assertRedirects(resp_get, reverse("pet:listar_pets"), fetch_redirect_response=False)

        resp_post = self.client.post(url)
        self.assertRedirects(resp_post, reverse("pet:listar_pets"), fetch_redirect_response=False)
        self.assertFalse(Pet.objects.filter(id_coleira=self.pet.id_coleira).exists())

    # ===== TELA DE HISTÓRICO DE LOCALIZAÇÃO =====

    @patch("pet.views.redirect", return_value=HttpResponse("Redirect Login", status=302))
    def test_historico_localizacao_sem_login_redireciona(self, mock_redirect):
        url = reverse("pet:historico_localizacao", args=[self.pet.id_coleira])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        mock_redirect.assert_called_once_with("tutor:login")

    def test_historico_localizacao_tutor_sem_permissao_redireciona(self):
        outro_usuario = Usuario.objects.create(
            nome="Outro Tutor",
            email="outro@teste.com",
            telefone="44988888888",
            senha_hash="hash_outro",
        )
        Tutor.objects.create(id_tutor=outro_usuario, modo_fora_cidade=False)
        self._autenticar_sessao(outro_usuario.pk)

        url = reverse("pet:historico_localizacao", args=[self.pet.id_coleira])
        response = self.client.get(url)
        self.assertRedirects(response, reverse("pet:listar_pets"), fetch_redirect_response=False)

    def test_historico_localizacao_autorizado_e_filtros_data(self):
        self._autenticar_sessao(self.usuario.pk)
        hoje = timezone.localdate()
        ontem = hoje - timedelta(days=1)
        amanha = hoje + timedelta(days=1)

        base_ontem = timezone.make_aware(datetime.combine(ontem, datetime.min.time()))
        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=base_ontem + timedelta(hours=14),
            latitude=Decimal("-24.045800"),
            longitude=Decimal("-52.378200"),
        )

        url = reverse("pet:historico_localizacao", args=[self.pet.id_coleira])

        # Data específica válida (ontem)
        resp_ontem = self.client.get(url, {"data": ontem.strftime("%Y-%m-%d")})
        self.assertEqual(resp_ontem.status_code, 200)
        self.assertEqual(resp_ontem.context["data_selecionada"], ontem)
        self.assertEqual(resp_ontem.context["total_registros"], 1)
        self.assertFalse(resp_ontem.context["bloquear_proxima"])

        # Data futura deve ser limitada para hoje
        resp_futuro = self.client.get(url, {"data": amanha.strftime("%Y-%m-%d")})
        self.assertEqual(resp_futuro.status_code, 200)
        self.assertEqual(resp_futuro.context["data_selecionada"], hoje)
        self.assertTrue(resp_futuro.context["bloquear_proxima"])

        # Data malformada cai no padrão de hoje
        resp_invalida = self.client.get(url, {"data": "invalida"})
        self.assertEqual(resp_invalida.status_code, 200)
        self.assertEqual(resp_invalida.context["data_selecionada"], hoje)

    def test_historico_localizacao_coleira_inexistente_404(self):
        self._autenticar_sessao(self.usuario.pk)
        url = reverse("pet:historico_localizacao", args=["COL999999"])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    # ===== TELA INICIAL E ENDPOINTS JSON NOVOS =====

    @patch("pet.views.render", return_value=HttpResponse("OK"))
    def test_tela_inicial_tutor(self, mock_render):
        url = reverse("pet:tela_inicial_tutor", args=[self.tutor.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        contexto = mock_render.call_args[0][2]
        self.assertIn(self.pet, contexto["pets"])
        self.assertIsNotNone(contexto["pet_inicial"])

    def test_api_listar_pets_tutor(self):
        url = reverse("pet:api_listar_pets_tutor")

        # Sem sessão -> retorna lista vazia
        resp_anonimo = self.client.get(url)
        self.assertEqual(resp_anonimo.status_code, 200)
        self.assertEqual(json.loads(resp_anonimo.content), [])

        # Autenticado -> retorna pets vinculados ao tutor
        self._autenticar_sessao(self.usuario.pk)
        resp_logado = self.client.get(url)
        self.assertEqual(resp_logado.status_code, 200)
        dados = json.loads(resp_logado.content)
        self.assertEqual(len(dados), 1)
        self.assertEqual(dados[0]["id"], "COL000010")
        self.assertEqual(dados[0]["nome"], "Thor")

    def test_api_historico_localizacao_pet(self):
        self._autenticar_sessao(self.usuario.pk)
        hoje = timezone.localdate()
        base_dt = timezone.make_aware(datetime.combine(hoje, datetime.min.time()))
        registro_dt = base_dt + timedelta(hours=9, minutes=30)

        HistoricoLocalizacao.objects.create(
            id_coleira=self.pet,
            data_hora=registro_dt,
            latitude=Decimal("-24.045800"),
            longitude=Decimal("-52.378200"),
        )

        url = reverse("pet:api_historico_localizacao_pet", args=[self.pet.id_coleira])
        response = self.client.get(url, {"data": hoje.strftime("%Y-%m-%d")})

        self.assertEqual(response.status_code, 200)
        dados = json.loads(response.content)
        self.assertIsNotNone(dados["casa"])
        self.assertEqual(dados["casa"]["endereco"], "Rua Guarapuava, Nº 1000")
        self.assertEqual(len(dados["registros"]), 1)
        self.assertEqual(dados["registros"][0]["hora"], timezone.localtime(registro_dt).strftime("%H:%M"),)
        self.assertEqual(dados["registros"][0]["titulo"], "Em casa")

    def test_api_endpoints_coleira_inexistente_404(self):
        resp_tempo_real = self.client.get(
            reverse("pet:api_localizacao_tempo_real", args=["COL999999"])
        )
        self.assertEqual(resp_tempo_real.status_code, 404)

        resp_historico = self.client.get(
            reverse("pet:api_historico_localizacao_pet", args=["COL999999"])
        )
        self.assertEqual(resp_historico.status_code, 404)

    def test_cadastro_edicao_e_exibicao_campo_observacao(self):
        self._autenticar_sessao(self.usuario.pk)
        resp = self.client.post(
            reverse("pet:cadastrar_pets"),
            {
                "id_coleira": "COL000777",
                "nome": "Rex",
                "especie": "Cachorro",
                "raca": "Vira-lata",
                "idade": 3,
                "observacao": "Alérgico a frango",
            },
        )
        self.assertRedirects(resp, reverse("pet:listar_pets"), fetch_redirect_response=False)
        pet = Pet.objects.get(pk="COL000777")
        self.assertEqual(pet.observacao, "Alérgico a frango")

        # Edição preserva e atualiza observacao
        resp_edit = self.client.post(
            reverse("pet:editar_pets", args=["COL000777"]),
            {
                "nome": "Rex",
                "especie": "Cachorro",
                "raca": "Vira-lata",
                "idade": 4,
                "observacao": "Toma remédio às 18h",
            },
        )
        self.assertRedirects(resp_edit, reverse("pet:listar_pets"), fetch_redirect_response=False)
        pet.refresh_from_db()
        self.assertEqual(pet.observacao, "Toma remédio às 18h")

        # Página pública da coleira exibe a observação
        resp_pub = self.client.get(reverse("pet:pet_encontrado", args=["COL000777"]))
        self.assertEqual(resp_pub.status_code, 200)
        self.assertContains(resp_pub, "Toma remédio às 18h")