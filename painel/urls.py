from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "painel"

urlpatterns = [
    path("entrar/", views.Entrar.as_view(), name="entrar"),
    path("sair/", auth_views.LogoutView.as_view(next_page="painel:entrar"), name="sair"),
    path("", views.lista, name="pedidos"),
    path("pedido/<int:pk>/", views.detalhe, name="detalhe"),
    path("pedido/<int:pk>/enviado/", views.marcar_enviado, name="enviado"),
]
