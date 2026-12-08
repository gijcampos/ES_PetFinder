from datetime import datetime, time, timedelta
import json

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agendamento import services
from agendamento.models import Agendamento
from clinica.models import Clinica, HorarioFuncionamento
from clinica.services import eh_feriado
from pet.models import Pet, PetTutor
from tutor.models import Tutor, Usuario

TERCA = 3  # convenção da clínica: 1 = Domingo ... 7 = Sábado


def _proxima_terca():
    """Próxima terça-feira (a pelo menos 7 dias) que não seja feriado."""
    data = timezone.localtime(timezone.now()).date() + timedelta(days=7)
    while data.weekday() != 1 or eh_feriado(data):
        data += timedelta(days=1)
    return data


def _data_hora(hora, minuto=0):
    return timezone.make_aware(datetime.combine(_proxima_terca(), time(hora, minuto)))


class AgendamentoServicesTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="Ana Tutora", email="ana@teste.com",
            telefone="44999999999", senha_hash="hash",
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario)
        outro = Usuario.objects.create(
            nome="Outro Tutor", email="outro@teste.com",
            telefone="44988888888", senha_hash="hash",
        )
        self.outro_tutor = Tutor.objects.create(id_tutor=outro)

        self.pet = Pet.objects.create(id_coleira="COL000001", nome="Rex")
        PetTutor.objects.create(id_coleira=self.pet, id_tutor=self.tutor)

        self.clinica = Clinica.objects.create(nome="Vet Centro", endereco="Rua A, 100")
        HorarioFuncionamento.objects.create(
            id_clinica=self.clinica, dia_semana=TERCA, abre=time(8, 0), fecha=time(18, 0),
        )

    def test_cria_agendamento_valido(self):
        ag = services.criar_agendamento(
            self.tutor, self.pet, self.clinica, _data_hora(10), 'vacina',
        )
        self.assertEqual(Agendamento.objects.count(), 1)
        self.assertEqual(ag.tipo_atendimento, 'vacina')
        self.assertEqual(ag.id_clinica, self.clinica)

    def test_recusa_clinica_fechada_no_horario(self):
        with self.assertRaisesMessage(services.AgendamentoError, 'fechada'):
            services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(22))
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_recusa_horario_ja_reservado_com_sugestoes(self):
        services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        with self.assertRaises(services.AgendamentoError) as ctx:
            services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        msg = str(ctx.exception)
        self.assertIn('já está reservado', msg)
        self.assertIn('Sugestões disponíveis', msg)
        self.assertIn('09:30', msg)
        self.assertEqual(Agendamento.objects.count(), 1)

    def test_recusa_pet_de_outro_tutor(self):
        with self.assertRaisesMessage(services.AgendamentoError, 'não pertence'):
            services.criar_agendamento(self.outro_tutor, self.pet, self.clinica, _data_hora(10))

    def test_recusa_data_no_passado(self):
        passado = timezone.now() - timedelta(days=1)
        with self.assertRaisesMessage(services.AgendamentoError, 'futuro'):
            services.criar_agendamento(self.tutor, self.pet, self.clinica, passado)

    def test_recusa_agendamento_em_feriado_e_permite_em_clinica_24h(self):
        # Próximo Natal no futuro (25/12)
        hoje = timezone.localdate()
        ano = hoje.year if (hoje.month, hoje.day) < (12, 25) else hoje.year + 1
        natal = timezone.make_aware(datetime(ano, 12, 25, 10, 0))
        dia_natal = ((natal.date().weekday() + 1) % 7) + 1

        clinica_comercial = Clinica.objects.create(nome="Comercial", endereco="Rua B")
        HorarioFuncionamento.objects.create(
            id_clinica=clinica_comercial, dia_semana=dia_natal, abre=time(8, 0), fecha=time(18, 0),
        )
        with self.assertRaisesMessage(services.AgendamentoError, 'fechada'):
            services.criar_agendamento(self.tutor, self.pet, clinica_comercial, natal)

        clinica_24h = Clinica.objects.create(nome="Plantão 24h", endereco="Rua C")
        HorarioFuncionamento.objects.create(
            id_clinica=clinica_24h, dia_semana=dia_natal, abre=time(0, 0), fecha=time(23, 59),
        )
        ag = services.criar_agendamento(self.tutor, self.pet, clinica_24h, natal)
        self.assertEqual(ag.id_clinica, clinica_24h)

    def test_reagenda_proprio_agendamento(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        novo_horario = _data_hora(14, 30)
        atualizado = services.reagendar_agendamento(ag, self.tutor, novo_horario)
        self.assertEqual(timezone.localtime(atualizado.data_hora), novo_horario)

    def test_recusa_reagendar_para_horario_ocupado_ou_outro_tutor(self):
        ag1 = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(11))

        with self.assertRaisesMessage(services.AgendamentoError, 'outro tutor'):
            services.reagendar_agendamento(ag1, self.outro_tutor, _data_hora(14))

        with self.assertRaisesMessage(services.AgendamentoError, 'já está reservado'):
            services.reagendar_agendamento(ag1, self.tutor, _data_hora(11))

    def test_cancela_proprio_agendamento(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        services.cancelar_agendamento(ag, self.tutor)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_nao_cancela_agendamento_de_outro_tutor_ou_passado(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        with self.assertRaises(services.AgendamentoError):
            services.cancelar_agendamento(ag, self.outro_tutor)
        self.assertEqual(Agendamento.objects.count(), 1)

        agora_futuro = _data_hora(10) + timedelta(hours=1)
        with self.assertRaisesMessage(services.AgendamentoError, 'já passou'):
            services.cancelar_agendamento(ag, self.tutor, agora=agora_futuro)


class AgendamentoViewsTest(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nome="Ana Tutora", email="ana@teste.com",
            telefone="44999999999", senha_hash="hash",
        )
        self.tutor = Tutor.objects.create(id_tutor=self.usuario)
        self.pet = Pet.objects.create(id_coleira="COL000001", nome="Rex")
        PetTutor.objects.create(id_coleira=self.pet, id_tutor=self.tutor)
        self.clinica = Clinica.objects.create(nome="Vet Centro", endereco="Rua A, 100")
        HorarioFuncionamento.objects.create(
            id_clinica=self.clinica, dia_semana=TERCA, abre=time(8, 0), fecha=time(18, 0),
        )

    def _logar(self):
        sessao = self.client.session
        sessao['id_usuario'] = self.usuario.id_usuario
        sessao.save()

    def _dados(self, hora=10):
        return {
            'id_coleira': self.pet.id_coleira,
            'id_clinica': self.clinica.id_clinica,
            'data_hora': _data_hora(hora).strftime('%Y-%m-%dT%H:%M'),
            'tipo_atendimento': 'consulta',
        }

    def test_sem_login_redireciona_para_login(self):
        resp_lista = self.client.get(reverse('listar_agendamentos'))
        self.assertRedirects(resp_lista, reverse('tutor:login'), fetch_redirect_response=False)

        resp_post = self.client.post(reverse('criar_agendamento'), self._dados())
        self.assertRedirects(resp_post, reverse('tutor:login'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_get_novo_e_listar_renderizam_templates(self):
        self._logar()
        resp_novo = self.client.get(reverse('criar_agendamento'))
        self.assertEqual(resp_novo.status_code, 200)
        self.assertTemplateUsed(resp_novo, 'agendamento/agendamento.html')

        resp_lista = self.client.get(reverse('listar_agendamentos'))
        self.assertEqual(resp_lista.status_code, 200)
        self.assertTemplateUsed(resp_lista, 'agendamento/listar_agendamentos.html')

    def test_post_valido_cria_e_redireciona_para_a_lista(self):
        self._logar()
        resposta = self.client.post(reverse('criar_agendamento'), self._dados())
        self.assertRedirects(resposta, reverse('listar_agendamentos'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.get().id_tutor, self.tutor)

    def test_post_fora_do_horario_nao_cria(self):
        self._logar()
        resposta = self.client.post(reverse('criar_agendamento'), self._dados(hora=22))
        self.assertRedirects(resposta, reverse('criar_agendamento'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_reagendar_via_post_atualiza_horario(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        self._logar()
        nova = _data_hora(15)
        resposta = self.client.post(
            reverse('reagendar_agendamento', args=[ag.id_agendamento]),
            {'data_hora': nova.strftime('%Y-%m-%dT%H:%M')},
        )
        self.assertRedirects(resposta, reverse('listar_agendamentos'), fetch_redirect_response=False)
        ag.refresh_from_db()
        self.assertEqual(timezone.localtime(ag.data_hora), nova)

    def test_cancelar_via_post_remove_o_agendamento(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        self._logar()
        resposta = self.client.post(reverse('cancelar_agendamento', args=[ag.id_agendamento]))
        self.assertRedirects(resposta, reverse('listar_agendamentos'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_api_horarios_disponiveis_retorna_livres_e_ocupados(self):
        services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        self._logar()
        url = reverse('api_horarios_disponiveis', args=[self.clinica.id_clinica])
        resp = self.client.get(url, {'data': _proxima_terca().strftime('%Y-%m-%d')})

        self.assertEqual(resp.status_code, 200)
        dados = json.loads(resp.content)
        self.assertIn('10:00', dados['horarios_ocupados'])
        self.assertNotIn('10:00', dados['horarios_disponiveis'])
        self.assertIn('09:30', dados['horarios_disponiveis'])
        self.assertIn('10:30', dados['horarios_disponiveis'])
