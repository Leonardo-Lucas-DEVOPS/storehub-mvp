"""Modo de demonstração para a 2ª rodada de validação: pagamento simulado (nunca em produção) e pedidos fictícios."""
import pytest
from django.core import mail
from django.core.checks import run_checks
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.urls import reverse

from loja.models import Aviso, EstoquePorTamanho, Pedido
from loja.services.pagamento import GATEWAY_DEMONSTRACAO, GatewayDemonstracao

pytestmark = pytest.mark.django_db


@pytest.fixture
def demonstracao(settings):
    settings.PAGAMENTO_GATEWAY = GATEWAY_DEMONSTRACAO
    settings.DEBUG = True


def _comprar(client, vestido, dados_cliente):
    client.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    return client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310000", "entrega": "motoboy", "acao": "confirmar"})


def test_compra_vai_para_o_pagamento_simulado_e_fica_paga(client, vestido, dados_cliente, demonstracao):
    resposta = _comprar(client, vestido, dados_cliente)
    pedido = Pedido.objects.get()
    assert resposta.url == reverse("loja:pagamento_demo", args=[pedido.token])
    assert "nenhum dinheiro é cobrado" in client.get(resposta.url).content.decode()
    client.post(resposta.url)
    pedido.refresh_from_db()
    assert pedido.status == Pedido.Status.PAGO and pedido.forma_pagamento == "pix"
    assert len(mail.outbox) == 2  # cliente e dona


def test_pagar_de_novo_nao_muda_nada(client, vestido, dados_cliente, demonstracao):
    url = _comprar(client, vestido, dados_cliente).url
    client.post(url)
    client.post(url)
    assert len(mail.outbox) == 2


def test_pagamento_simulado_nao_existe_com_o_gateway_de_verdade(client, vestido, dados_cliente):
    _comprar(client, vestido, dados_cliente)
    pedido = Pedido.objects.get()
    assert client.get(reverse("loja:pagamento_demo", args=[pedido.token])).status_code == 404


def test_checagem_impede_pagamento_simulado_em_producao(settings):
    settings.PAGAMENTO_GATEWAY = GATEWAY_DEMONSTRACAO
    settings.DEBUG = False
    assert "loja.E001" in [e.id for e in run_checks()]
    settings.DEBUG = True
    assert "loja.E001" not in [e.id for e in run_checks()]


def test_sessao_comeca_do_zero_com_dois_pedidos_ficticios(client, vestido, dados_cliente):
    call_command("demo")
    _comprar(client, vestido, dados_cliente)
    Aviso.objects.update(texto="texto mudado no teste anterior")
    call_command("demo", sessao=True)
    assert sorted(Pedido.objects.values_list("status", flat=True)) == ["aguardando", "enviado"]
    assert EstoquePorTamanho.objects.get(produto__slug="vestido-celine", tamanho="M").quantidade == 1
    assert Aviso.objects.get().texto.startswith("Aviso de exemplo")


def test_painel_tem_atalho_para_produtos_e_avisos(client, django_user_model):
    dona = django_user_model.objects.create_user("dona", password="senha-de-teste-123", is_staff=True)
    client.force_login(dona)
    assert reverse("admin:index") in client.get(reverse("painel:pedidos")).content.decode()


def test_simulado_configurado_por_engano_em_producao_nao_marca_pago(client, vestido, dados_cliente, settings):
    """Revisão do PR #5: o Gunicorn não roda as checagens, então a página e o gateway também se protegem."""
    settings.PAGAMENTO_GATEWAY = GATEWAY_DEMONSTRACAO
    settings.DEBUG = False
    with pytest.raises(ImproperlyConfigured):
        GatewayDemonstracao()
    settings.DEBUG = True
    _comprar(client, vestido, dados_cliente)
    pedido = Pedido.objects.get()
    settings.DEBUG = False
    assert client.post(reverse("loja:pagamento_demo", args=[pedido.token])).status_code == 404
    pedido.refresh_from_db()
    assert pedido.status == Pedido.Status.AGUARDANDO
