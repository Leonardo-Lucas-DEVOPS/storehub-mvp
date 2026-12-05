"""Testes do pagamento e do aviso (webhook) do Mercado Pago (RF05 e ameaça A08 do OWASP)."""
import pytest
from django.core import mail
from django.urls import reverse

from loja.models import Pedido
from loja.services import pagamento
from tests.conftest import SEGREDO
from tests.fakes import GatewayFalso

pytestmark = pytest.mark.django_db


@pytest.fixture
def pedido(client, vestido, dados_cliente):
    client.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310000", "entrega": "motoboy", "acao": "confirmar"})
    return Pedido.objects.get()


def _aviso(client, pagamento_id, segredo=SEGREDO):
    cabecalho = pagamento.assinar("req-1", pagamento_id, "1733400000", segredo)
    return client.post(f"{reverse('loja:aviso_pagamento')}?data.id={pagamento_id}&type=payment",
                       HTTP_X_SIGNATURE=cabecalho, HTTP_X_REQUEST_ID="req-1")


def test_assinatura_valida_e_invalida():
    cabecalho = pagamento.assinar("r1", "123", "1700000000", "abc")
    assert pagamento.assinatura_valida(cabecalho, "r1", "123", "abc")
    assert not pagamento.assinatura_valida(cabecalho, "r1", "124", "abc")
    assert not pagamento.assinatura_valida(cabecalho, "r1", "123", "outra")
    assert not pagamento.assinatura_valida("", "r1", "123", "abc")


def test_aviso_aprovado_marca_como_pago_e_avisa(client, pedido):
    GatewayFalso.aprovar("9001", pedido)
    assert _aviso(client, "9001").status_code == 200
    pedido.refresh_from_db()
    assert pedido.status == "pago" and pedido.pagamento_id == "9001" and pedido.forma_pagamento == "pix"
    assert len(mail.outbox) == 2  # cliente e dona


def test_aviso_repetido_nao_altera_de_novo(client, pedido):
    GatewayFalso.aprovar("9001", pedido)
    _aviso(client, "9001")
    pago_em = Pedido.objects.get().pago_em
    _aviso(client, "9001")
    assert Pedido.objects.get().pago_em == pago_em
    assert len(mail.outbox) == 2


def test_aviso_com_assinatura_errada_e_recusado(client, pedido):
    GatewayFalso.aprovar("9001", pedido)
    assert _aviso(client, "9001", segredo="falsificado").status_code == 403
    assert Pedido.objects.get().status == "aguardando"


def test_valor_diferente_nao_marca_como_pago(client, pedido):
    GatewayFalso.aprovar("9002", pedido, valor_centavos=100)
    _aviso(client, "9002")
    assert Pedido.objects.get().status == "aguardando"
