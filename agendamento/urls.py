from django.urls import path
from . import views

urlpatterns = [
    path('', views.listar_agendamentos, name='listar_agendamentos'),
    path('novo/', views.criar_agendamento, name='criar_agendamento'),
    path('reagendar/<int:id_agendamento>/', views.reagendar_agendamento, name='reagendar_agendamento'),
    path('cancelar/<int:id_agendamento>/', views.cancelar_agendamento, name='cancelar_agendamento'),
    path('api/horarios/<int:id_clinica>/', views.api_horarios_disponiveis, name='api_horarios_disponiveis'),
]
