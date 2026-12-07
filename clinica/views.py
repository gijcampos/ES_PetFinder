from django.shortcuts import render, redirect, get_object_or_404
from .models import Clinica, TutorClinica
from .forms import ClinicaForm
from tutor.models import Tutor
from .services import listar_clinicas_com_status

# ===== AUXILIAR: FAVORITA =====

def _atualizar_favorita(tutor, clinica, marcada):
    """Marca ou desmarca a clínica como favorita do tutor, conforme o checkbox do formulário."""
    if marcada:
        TutorClinica.objects.get_or_create(id_tutor=tutor, id_clinica=clinica)
    else:
        TutorClinica.objects.filter(id_tutor=tutor, id_clinica=clinica).delete()

# ===== CADASTRO DA CLINICA =====

def cadastro(request, id_tutor):
    tutor = get_object_or_404(Tutor, pk=id_tutor)

    if request.method == 'POST':
        form = ClinicaForm(request.POST)

        if form.is_valid():
            clinica = form.save()  # também grava os horários de funcionamento
            _atualizar_favorita(tutor, clinica, form.cleaned_data.get('preferida'))
            return redirect('clinica:listar_clinicas', id_tutor=tutor.pk)
    else:
        form = ClinicaForm()

    return render(request, 'clinica/cadastro_clinica.html', {'form': form, 'tutor': tutor})

# ===== LISTAGEM DAS CLINICAS =====

def listar(request, id_tutor):
    tutor = get_object_or_404(Tutor, pk=id_tutor)
    termo_busca = request.GET.get('q', '')
    apenas_abertas = request.GET.get('apenas_abertas') in ['1', 'true', 'on']

    clinicas = listar_clinicas_com_status(
        tutor=tutor,
        termo_busca=termo_busca,
        apenas_abertas=apenas_abertas
    )

    context = {
        'clinicas': clinicas,
        'tutor': tutor,
        'termo_busca': termo_busca,
        'apenas_abertas': apenas_abertas,
    }

    return render(request, 'clinica/clinica_veterinaria.html', context)

# ===== CLINICA FAVORITA =====

def favorita(request, id_tutor, id_clinica):
    """Favorita ou desfavorita uma clínica (estrela) para o tutor."""
    if request.method == 'POST':
        tutor = get_object_or_404(Tutor, pk=id_tutor)
        clinica = get_object_or_404(Clinica, pk=id_clinica)

        vinculo = TutorClinica.objects.filter(id_tutor=tutor, id_clinica=clinica)
        if vinculo.exists():
            vinculo.delete()
        else:
            TutorClinica.objects.create(id_tutor=tutor, id_clinica=clinica)

    return redirect('clinica:listar_clinicas', id_tutor=id_tutor)

# ===== EDITAR =====

def editar(request, id_tutor, id_clinica):
    tutor = get_object_or_404(Tutor, pk=id_tutor)
    clinica = get_object_or_404(Clinica, pk=id_clinica)

    if request.method == 'POST':
        form = ClinicaForm(request.POST, instance=clinica)

        if form.is_valid():
            form.save()  # também grava os horários de funcionamento
            _atualizar_favorita(tutor, clinica, form.cleaned_data.get('preferida'))
            return redirect('clinica:listar_clinicas', id_tutor=id_tutor)
    else:
        ja_favorita = TutorClinica.objects.filter(id_tutor=tutor, id_clinica=clinica).exists()
        form = ClinicaForm(instance=clinica, initial={'preferida': ja_favorita})

    return render(request, 'clinica/editar_clinica.html', {'form': form, 'clinica': clinica, 'id_tutor': id_tutor})

# ===== EXCLUSÃO =====

def excluir(request, id_tutor, id_clinica):
    clinica = get_object_or_404(Clinica, pk=id_clinica)
    clinica.delete()

    return redirect('clinica:listar_clinicas', id_tutor=id_tutor)