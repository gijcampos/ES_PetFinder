from django.urls import path
from . import views

app_name = 'clinica'  # Namespace usado nos templates e redirects: {% url 'clinica:listar_clinicas' %}

urlpatterns = [
    path('cadastro/<int:id_tutor>/', views.cadastro, name='cadastrar_clinica'),
    path('listar/<int:id_tutor>/', views.listar, name='listar_clinicas'),
    path('editar/<int:id_tutor>/<int:id_clinica>/', views.editar, name='editar_clinica'),
    path('excluir/<int:id_tutor>/<int:id_clinica>/', views.excluir, name='excluir_clinica'),
    path('favorita/<int:id_tutor>/<int:id_clinica>/', views.favorita, name='favorita'),
]
