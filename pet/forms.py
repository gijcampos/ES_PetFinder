from django import forms
from django.db import transaction

from tutor.models import Tutor
from .models import Pet, PetTutor


class PetsForm(forms.ModelForm):
    tutor = forms.ModelChoiceField(queryset=Tutor.objects.all())
    especie = forms.CharField(
        max_length=30,
        required=True,
        error_messages={'required': 'Informe a espécie do pet.'},
    )

    class Meta:
        model = Pet
        fields = ['id_coleira', 'nome', 'especie', 'raca', 'idade', 'observacao']
        error_messages = {
            'id_coleira': {
                'required': 'Informe o ID da coleira.',
                'unique': 'Esta coleira já está vinculada a outro pet.',
            },
            'nome': {
                'required': 'Informe o nome do pet.',
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Na edição, o ID da coleira (chave primária) não pode ser alterado.
        if self.instance and self.instance.pk:
            self.fields['id_coleira'].disabled = True

    def clean_nome(self):
        nome = (self.cleaned_data.get('nome') or '').strip()
        if not nome:
            raise forms.ValidationError('Informe o nome do pet.')
        return nome

    def clean_especie(self):
        especie = (self.cleaned_data.get('especie') or '').strip()
        if not especie:
            raise forms.ValidationError('Informe a espécie do pet.')
        return especie

    def clean_id_coleira(self):
        valor = (self.cleaned_data.get('id_coleira') or '').strip().lstrip('#').upper()
        if not valor:
            raise forms.ValidationError('Informe o ID da coleira.')
        if len(valor) > 9:
            raise forms.ValidationError('O ID da coleira deve ter no máximo 9 caracteres.')

        qs = Pet.objects.filter(id_coleira__iexact=valor)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Esta coleira já está vinculada a outro pet.')
        return valor

    @transaction.atomic
    def save(self, commit=True):
        pet = super().save(commit)
        if commit:
            PetTutor.objects.get_or_create(id_coleira=pet, id_tutor=self.cleaned_data['tutor'])
        return pet
