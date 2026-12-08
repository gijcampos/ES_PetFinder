from datetime import datetime, time
from django.contrib.auth.hashers import make_password
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tutor.models import Tutor, Usuario
from .models import Clinica, HorarioFuncionamento, TutorClinica
from .services import listar_clinicas_com_status, verificar_status_clinica


class ClinicaViewEServiceTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="Tutor Clinica",
            email="tutor.clinica@teste.com",
            telefone="44999990001",
            senha_hash=make_password("senha1234"),
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario)

        self.outro_usuario = Usuario.objects.create(
            nome="Outro Tutor",
            email="outro.clinica@teste.com",
            telefone="44999990002",
            senha_hash=make_password("senha1234"),
        )
        self.outro_tutor = Tutor.objects.create(id_tutor=self.outro_usuario)

        self.clinica = Clinica.objects.create(
            nome="Clínica Vet Central",
            endereco="Rua das Flores, 100",
            telefone="(44) 3523-0000",
        )
        # Segunda (2) a Sexta (6), 08:00 às 18:00
        for dia in range(2, 7):
            HorarioFuncionamento.objects.create(
                id_clinica=self.clinica,
                dia_semana=dia,
                abre=time(8, 0),
                fecha=time(18, 0),
            )

    def _autenticar(self, id_usuario):
        session = self.client.session
        session["id_usuario"] = id_usuario
        session.save()

    def test_views_exigem_login_e_bloqueiam_outro_tutor(self):
        url_listar = reverse("clinica:listar_clinicas", args=[self.tutor.pk])
        resp_anon = self.client.get(url_listar)
        self.assertRedirects(resp_anon, reverse("tutor:login"), fetch_redirect_response=False)

        self._autenticar(self.outro_usuario.pk)
        resp_outro = self.client.get(url_listar)
        self.assertRedirects(resp_outro, reverse("core:index"), fetch_redirect_response=False)

    def test_listar_clinicas_retorna_dados_reais_e_favoritas_primeiro(self):
        clinica_fav = Clinica.objects.create(
            nome="Zeta Pet 24h",
            endereco="Av. Brasil, 500",
            telefone="(44) 3523-9999",
        )
        HorarioFuncionamento.objects.create(
            id_clinica=clinica_fav,
            dia_semana=2,
            abre=time(0, 0),
            fecha=time(0, 0),
        )
        TutorClinica.objects.create(id_tutor=self.tutor, id_clinica=clinica_fav)

        self._autenticar(self.usuario.pk)
        resp = self.client.get(reverse("clinica:listar_clinicas", args=[self.tutor.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Zeta Pet 24h")
        self.assertContains(resp, 'id="dados-clinicas"')
        nomes = [c["nome"] for c in resp.context["clinicas"]]
        self.assertEqual(nomes, ["Zeta Pet 24h", "Clínica Vet Central"])

    def test_cadastro_edicao_favorita_e_exclusao_somente_post(self):
        self._autenticar(self.usuario.pk)

        resp_cad = self.client.post(
            reverse("clinica:cadastrar_clinica", args=[self.tutor.pk]),
            {
                "nome": "Nova Clínica",
                "endereco": "Rua Nova, 123",
                "telefone": "(44) 3523-1111",
                "preferida": "on",
                "abre_2": "08:00",
                "fecha_2": "17:00",
            },
        )
        self.assertRedirects(resp_cad, reverse("clinica:listar_clinicas", args=[self.tutor.pk]))
        nova = Clinica.objects.get(nome="Nova Clínica")
        self.assertTrue(TutorClinica.objects.filter(id_tutor=self.tutor, id_clinica=nova).exists())
        self.assertEqual(nova.horarios.count(), 1)

        # GET em excluir não deve apagar a clínica
        self.client.get(reverse("clinica:excluir_clinica", args=[self.tutor.pk, nova.pk]))
        self.assertTrue(Clinica.objects.filter(pk=nova.pk).exists())

        # POST em favorita alterna favorito
        self.client.post(reverse("clinica:favorita", args=[self.tutor.pk, nova.pk]))
        self.assertFalse(TutorClinica.objects.filter(id_tutor=self.tutor, id_clinica=nova).exists())

        # POST em excluir remove a clínica
        self.client.post(reverse("clinica:excluir_clinica", args=[self.tutor.pk, nova.pk]))
        self.assertFalse(Clinica.objects.filter(pk=nova.pk).exists())

    def test_verificar_status_aberta_fechada_e_feriado(self):
        # Quarta-feira normal (2026-07-15 às 10:00) -> aberta
        quarta_10h = timezone.make_aware(datetime(2026, 7, 15, 10, 0))
        self.assertTrue(verificar_status_clinica(self.clinica, agora=quarta_10h)["aberta"])

        # Quarta-feira às 20:00 -> fechada
        quarta_20h = timezone.make_aware(datetime(2026, 7, 15, 20, 0))
        self.assertFalse(verificar_status_clinica(self.clinica, agora=quarta_20h)["aberta"])

        # Natal (feriado nacional) -> fechada se não for 24h
        natal_10h = timezone.make_aware(datetime(2026, 12, 25, 10, 0))
        self.assertFalse(verificar_status_clinica(self.clinica, agora=natal_10h)["aberta"])

        # Lista filtrando apenas abertas
        self.assertEqual(len(listar_clinicas_com_status(tutor=self.tutor, termo_busca="Central")), 1)
