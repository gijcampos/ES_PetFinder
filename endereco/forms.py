from django import forms
from django.core.exceptions import ValidationError
from .models import Endereco
import requests

# Formulário dos Endereços

class EndForm(forms.ModelForm):
    cep = forms.CharField(max_length=9)
    class Meta:
        model = Endereco
        fields = [
            'cep',
            'logradouro',
            'numero',
            'bairro',
            'cidade',
            'estado',
            'latitude',
            'longitude',
        ]

    # Função de Verificação de Endereço Inválido
    def clean_cep(self):
        cep = self.cleaned_data.get('cep')
        # Limpa o CEP para ter apenas números
        cep_formatado = ''.join(filter(str.isdigit, str(cep)))

        if len(cep_formatado) != 8:
            raise ValidationError("O CEP deve conter 8 dígitos válidos.")

        # Validação extra via API no backend para garantir que o CEP existe
        try:
            resposta = requests.get(f'https://viacep.com.br/ws/{cep_formatado}/json/', timeout=5)
            if resposta.status_code == 200:
                dados = resposta.json()
                if 'erro' in dados or 'error' in dados:
                    raise ValidationError("Endereço inválido. O CEP informado não existe.")
        except requests.RequestException:
            pass

        return cep_formatado