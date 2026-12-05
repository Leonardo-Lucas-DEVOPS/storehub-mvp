from django.urls import path

from . import views

app_name = "loja"

urlpatterns = [
    path("", views.vitrine, name="vitrine"),
    path("produto/<slug:slug>/", views.produto, name="produto"),
    path("checkout/", views.checkout, name="checkout"),
    path("pedido/<str:token>/", views.pedido, name="pedido"),
    path("pagamento/aviso/", views.aviso_pagamento, name="aviso_pagamento"),
    path("pagamento/simulado/<str:token>/", views.pagamento_demo, name="pagamento_demo"),
]
