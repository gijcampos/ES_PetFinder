from django import forms
from django.db import transaction

from .models import Clinica, HorarioFuncionamento
from .services import NOMES_DIAS

# Ordem em que os dias aparecem no formulário (Segunda ... Domingo).
# Os números seguem o padrão do banco: 1 = Domingo ... 7 = Sábado.
ORDEM_DIAS = [2, 3, 4, 5, 6, 7, 1]

WIDGET_HORA = {'class': 'form-control', 'type': 'time'}


class ClinicaForm(forms.ModelForm):
    preferida = forms.BooleanField(
        required=False,
        label='Marcar como clínica favorita',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    class Meta:
        model = Clinica
        fields = [
            'nome',
            'endereco',
            'telefone',
        ]

        labels = {
            'nome': 'Nome',
            'endereco': 'Endereço',
            'telefone': 'Telefone',
        }

        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Clinica Vet'}),
            'endereco': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Rua, N° - Bairro, Cidade'}),
            'telefone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '(41) 9999-9999'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Um par de campos (abre/fecha) para cada dia da semana.
        # Dia sem horário = clínica fechada naquele dia.
        # Abre == fecha (ex.: 00:00 e 00:00) = atendimento 24 horas.
        for dia in ORDEM_DIAS:
            self.fields[f'abre_{dia}'] = forms.TimeField(
                required=False, label='Abre', widget=forms.TimeInput(attrs=WIDGET_HORA, format='%H:%M')
            )
            self.fields[f'fecha_{dia}'] = forms.TimeField(
                required=False, label='Fecha', widget=forms.TimeInput(attrs=WIDGET_HORA, format='%H:%M')
            )

        # Na edição, preenche os horários já cadastrados no banco
        if self.instance.pk:
            for h in self.instance.horarios.all():
                self.initial[f'abre_{h.dia_semana}'] = h.abre
                self.initial[f'fecha_{h.dia_semana}'] = h.fecha

    # ----- Usados pelo template para separar os campos -----

    def campos_principais(self):
        return [self[nome] for nome in ('nome', 'endereco', 'telefone', 'preferida')]

    def campos_horario(self):
        """Lista de (nome do dia, campo abre, campo fecha) na ordem Segunda ... Domingo."""
        return [(NOMES_DIAS[dia], self[f'abre_{dia}'], self[f'fecha_{dia}']) for dia in ORDEM_DIAS]

    # ----- Validação e gravação -----

    def clean(self):
        dados = super().clean()
        for dia in ORDEM_DIAS:
            abre = dados.get(f'abre_{dia}')
            fecha = dados.get(f'fecha_{dia}')
            if (abre is None) != (fecha is None):
                self.add_error(
                    f'abre_{dia}' if abre is None else f'fecha_{dia}',
                    f'{NOMES_DIAS[dia]}: preencha o horário de abertura e o de fechamento (ou deixe os dois vazios).'
                )
        return dados

    @transaction.atomic
    def save(self, commit=True):
        clinica = super().save(commit=commit)
        if commit:
            self._salvar_horarios(clinica)
        return clinica

    def _salvar_horarios(self, clinica):
        """Substitui os horários da clínica pelos informados no formulário."""
        HorarioFuncionamento.objects.filter(id_clinica=clinica).delete()
        novos = []
        for dia in ORDEM_DIAS:
            abre = self.cleaned_data.get(f'abre_{dia}')
            fecha = self.cleaned_data.get(f'fecha_{dia}')
            if abre is not None and fecha is not None:
                novos.append(HorarioFuncionamento(id_clinica=clinica, dia_semana=dia, abre=abre, fecha=fecha))
        HorarioFuncionamento.objects.bulk_create(novos)
