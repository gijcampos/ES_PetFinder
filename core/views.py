from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.clickjacking import xframe_options_sameorigin
from tutor.models import Usuario

def index(request):
    id_usuario = request.session.get("id_usuario")
    if not id_usuario:
        return redirect("tutor:login")

    usuario = get_object_or_404(Usuario, pk=id_usuario)
    return render(request, "core/index.html", {"usuario": usuario})


@xframe_options_sameorigin
def mapa(request):
    id_usuario = request.session.get("id_usuario")
    if not id_usuario:
        return redirect("tutor:login")

    return render(request, "core/mapa.html")