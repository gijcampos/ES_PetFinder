from datetime import datetime, timedelta
from decimal import Decimal
import json

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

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
        url = reverse("api_localizacao_tempo_real", args=[self.pet.id_coleira])
        response = client.get(url)

        self.assertEqual(response.status_code, 200)
        dados = json.loads(response.content)
        self.assertEqual(dados["id_coleira"], "COL000002")
        self.assertEqual(dados["nome"], "Rex")