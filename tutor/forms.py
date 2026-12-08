from django import forms
from .models import Usuario


class CadastroForm(forms.ModelForm):
    # Senha entra como texto puro no form e vira hash na view (coluna senha_hash)
    senha = forms.CharField(max_length=128, widget=forms.PasswordInput)

    # Declarado aqui para aceitar a máscara "(44) 99999-9999" (15 caracteres).
    # O clean_telefone guarda só os 11 dígitos, que é o que o model aceita.
    telefone = forms.CharField(max_length=15)

    class Meta:
        model = Usuario
        fields = ['nome', 'email', 'telefone']

    def clean_telefone(self):
        telefone = self.cleaned_data.get('telefone', '')
        digitos = ''.join(c for c in telefone if c.isdigit())
        if len(digitos) != 11:
            raise forms.ValidationError("Informe o telefone com DDD: (44) 99999-9999.")
        return digitos

    # Validação de requisito mínimo de senha
    def clean_senha(self):
        senha = self.cleaned_data.get('senha')
        if len(senha) < 8:
            raise forms.ValidationError("A senha deve ter pelo menos 8 caracteres")
        return senha


class PerfilForm(CadastroForm):
    # Na edição a senha é opcional: vazia = manter a atual
    senha = forms.CharField(max_length=128, widget=forms.PasswordInput, required=False)

    def clean_senha(self):
        senha = self.cleaned_data.get('senha')
        if senha and len(senha) < 8:
            raise forms.ValidationError("A senha deve ter pelo menos 8 caracteres")
        return senha