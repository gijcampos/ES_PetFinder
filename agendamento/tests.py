from datetime import datetime, time, timedelta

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


def _data_hora(hora):
    return timezone.make_aware(datetime.combine(_proxima_terca(), time(hora, 0)))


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

    def test_recusa_horario_ja_reservado(self):
        services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        with self.assertRaisesMessage(services.AgendamentoError, 'já está reservado'):
            services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        self.assertEqual(Agendamento.objects.count(), 1)

    def test_recusa_pet_de_outro_tutor(self):
        with self.assertRaisesMessage(services.AgendamentoError, 'não pertence'):
            services.criar_agendamento(self.outro_tutor, self.pet, self.clinica, _data_hora(10))

    def test_recusa_data_no_passado(self):
        passado = timezone.now() - timedelta(days=1)
        with self.assertRaisesMessage(services.AgendamentoError, 'futuro'):
            services.criar_agendamento(self.tutor, self.pet, self.clinica, passado)

    def test_cancela_proprio_agendamento(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        services.cancelar_agendamento(ag, self.tutor)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_nao_cancela_agendamento_de_outro_tutor(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        with self.assertRaises(services.AgendamentoError):
            services.cancelar_agendamento(ag, self.outro_tutor)
        self.assertEqual(Agendamento.objects.count(), 1)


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
        resposta = self.client.post(reverse('criar_agendamento'), self._dados())
        self.assertRedirects(resposta, reverse('tutor:login'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.count(), 0)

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

    def test_cancelar_via_post_remove_o_agendamento(self):
        ag = services.criar_agendamento(self.tutor, self.pet, self.clinica, _data_hora(10))
        self._logar()
        resposta = self.client.post(reverse('cancelar_agendamento', args=[ag.id_agendamento]))
        self.assertRedirects(resposta, reverse('listar_agendamentos'), fetch_redirect_response=False)
        self.assertEqual(Agendamento.objects.count(), 0)