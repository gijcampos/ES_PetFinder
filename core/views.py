from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.clickjacking import xframe_options_sameorigin
from tutor.models import Usuario
from pet.models import PetTutor


def index(request):
    id_usuario = request.session.get("id_usuario")
    if not id_usuario:
        return redirect("tutor:login")

    usuario = get_object_or_404(Usuario, pk=id_usuario)

    # Primeiro pet do tutor: o atalho "Histórico de localização" abre o histórico dele
    vinculo = PetTutor.objects.filter(id_tutor_id=id_usuario).select_related("id_coleira").first()
    pet_historico = vinculo.id_coleira if vinculo else None

    return render(request, "core/index.html", {
        "usuario": usuario,
        "pet_historico": pet_historico,
    })


@xframe_options_sameorigin
def mapa(request):
    id_usuario = request.session.get("id_usuario")
    if not id_usuario:
        return redirect("tutor:login")

    return render(request, "core/mapa.html")