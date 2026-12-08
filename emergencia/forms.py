from django import forms
from django.contrib.auth.hashers import make_password
from django.db import transaction

from tutor.models import Usuario
from .models import ContatoEmergencia


class ContatoEmergenciaForm(forms.ModelForm):

    nome = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    telefone = forms.CharField(max_length=15, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(max_length=120, widget=forms.EmailInput(attrs={'class': 'form-control'}))
    principal = forms.ChoiceField(
        choices=[('sim', 'Sim'), ('nao', 'Não')],
        required=False,
        initial='nao',
        widget=forms.RadioSelect,
    )

    class Meta:
        model = ContatoEmergencia
        fields = ['parentesco']
        widgets = {'parentesco': forms.Select(attrs={'class': 'form-control'})}

    field_order = ['nome', 'parentesco', 'telefone', 'email', 'principal']

    def __init__(self, *args, tutor=None, **kwargs):
        self.tutor = tutor
        super().__init__(*args, **kwargs)
        if self.instance.id_contato_id is not None:
            usuario = self.instance.id_contato
            for campo in ('nome', 'telefone', 'email'):
                self.fields[campo].initial = getattr(usuario, campo)
                self.fields[campo].disabled = True
            self.fields['principal'].initial = 'sim' if self.instance.principal else 'nao'

    def clean_nome(self):
        nome = (self.cleaned_data.get('nome') or '').strip()
        if not nome:
            raise forms.ValidationError('Informe o nome do contato.')
        return nome

    def clean_telefone(self):
        telefone = self.cleaned_data.get('telefone') or ''
        digitos = ''.join(c for c in str(telefone) if c.isdigit())
        if len(digitos) not in (10, 11):
            raise forms.ValidationError('Informe o telefone com DDD (10 ou 11 dígitos).')
        return digitos

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if self.instance.id_contato_id is None and self.tutor is not None:
            if email == (self.tutor.id_tutor.email or '').strip().lower():
                raise forms.ValidationError('Você não pode cadastrar o seu próprio e-mail como contato de emergência.')
            ja_cadastrado = ContatoEmergencia.objects.filter(
                id_tutor=self.tutor,
                id_contato__email__iexact=email,
            ).exists()
            if ja_cadastrado:
                raise forms.ValidationError('Este e-mail já está cadastrado como seu contato de emergência.')
        return email

    @transaction.atomic
    def save_para_tutor(self, tutor):
        """Cria (ou reaproveita, pelo e-mail) o Usuario e grava o contato de emergência."""
        if self.instance.id_contato_id is None:
            usuario, _ = Usuario.objects.get_or_create(
                email=self.cleaned_data['email'],
                defaults={
                    'nome': self.cleaned_data['nome'],
                    'telefone': self.cleaned_data['telefone'],
                    'senha_hash': make_password(None),
                },
            )
            self.instance.id_contato = usuario

        eh_principal = self.cleaned_data.get('principal') == 'sim'
        self.instance.id_tutor = tutor
        self.instance.principal = eh_principal

        if eh_principal:
            ContatoEmergencia.objects.filter(id_tutor=tutor).exclude(
                id_contato=self.instance.id_contato
            ).update(principal=False)

        self.instance.save()
        return self.instance
