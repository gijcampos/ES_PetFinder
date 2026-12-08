from django.urls import path
from . import views

app_name = 'notificacao'

urlpatterns = [
    path('', views.listar_notificacoes, name='listar'),
    path('<int:id_notificacao>/lida/', views.marcar_lida, name='marcar_lida'),
    path('lidas/', views.marcar_todas_lidas, name='marcar_todas_lidas'),
    path('api/', views.api_listar_notificacoes, name='api_listar'),
]
