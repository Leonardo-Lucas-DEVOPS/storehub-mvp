"""Testes de proteções do OWASP: XSS, CSRF, cabeçalhos e acesso ao pedido."""
import pytest
from django.test import Client
from django.urls import reverse

from loja.models import Pedido

pytestmark = pytest.mark.django_db


@pytest.fixture
def pedido(client, vestido, dados_cliente):
    client.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310000", "entrega": "motoboy", "acao": "confirmar"})
    return Pedido.objects.get()


def test_nome_com_script_aparece_escapado(client, vestido, dados_cliente):
    dados_cliente["nome"] = "<script>alert(1)</script>"
    client.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310000", "entrega": "motoboy", "acao": "confirmar"})
    pedido = Pedido.objects.get()
    from django.contrib.auth.models import User

    User.objects.create_user("dona", "d@exemplo.com", "Senha-teste-123", is_staff=True)
    client.login(username="dona", password="Senha-teste-123")
    html = client.get(reverse("painel:detalhe", args=[pedido.pk])).content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_formulario_sem_csrf_e_recusado(vestido):
    cliente_csrf = Client(enforce_csrf_checks=True)
    resposta = cliente_csrf.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    assert resposta.status_code == 403


def test_cabecalhos_de_seguranca(client, vestido):
    resposta = client.get(reverse("loja:vitrine"))
    assert "script-src 'self'" in resposta["Content-Security-Policy"]
    assert resposta["X-Frame-Options"] == "DENY"
    assert resposta["X-Content-Type-Options"] == "nosniff"


def test_token_do_pedido_nao_e_sequencial(client, pedido):
    assert len(pedido.token) == 32
    assert client.get(f"/pedido/{pedido.pk}/").status_code == 404
