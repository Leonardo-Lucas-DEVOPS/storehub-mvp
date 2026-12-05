"""Testes de integração do fluxo de compra: vitrine, produto, frete e pedido (RF02, RF03 e RF04)."""
import pytest
from django.urls import reverse

from loja.models import EstoquePorTamanho, Pedido

pytestmark = pytest.mark.django_db


def _escolher(client, produto, tamanho):
    return client.post(reverse("loja:produto", args=[produto.slug]), {"tamanho": tamanho})


def _confirmar(client, dados, entrega="motoboy", cep="03310-000"):
    return client.post(reverse("loja:checkout"), {**dados, "cep": cep, "entrega": entrega, "acao": "confirmar"})


def test_pagina_do_produto_mostra_esgotado_sem_depender_da_cor(client, vestido):
    html = client.get(reverse("loja:produto", args=[vestido.slug])).content.decode()
    assert "esgotado" in html
    assert 'value="G" disabled' in html
    assert 'value="M"  required' in html or 'value="M" required' in html


def test_produto_inativo_some_da_vitrine(client, vestido):
    vestido.ativo = False
    vestido.save()
    assert client.get(reverse("loja:produto", args=[vestido.slug])).status_code == 404
    assert "Vestido Céline" not in client.get(reverse("loja:vitrine")).content.decode()


def test_tamanho_esgotado_nao_entra_no_carrinho(client, vestido):
    resposta = _escolher(client, vestido, "G")
    assert resposta.status_code == 400
    assert "Escolha um tamanho disponível" in resposta.content.decode()


def test_calcular_frete_mostra_as_tres_opcoes(client, vestido):
    _escolher(client, vestido, "M")
    resposta = client.post(reverse("loja:checkout"), {"cep": "03310-000", "acao": "calcular"})
    html = resposta.content.decode()
    assert "Frete calculado" in html
    assert "R$ 30,40" in html and "R$ 22,90" in html and "Grátis" in html


def test_cep_incompleto_explica_e_mantem_os_dados(client, vestido, dados_cliente):
    _escolher(client, vestido, "M")
    resposta = client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "0331", "acao": "calcular"})
    html = resposta.content.decode()
    assert "CEP incompleto: digite os 8 números." in html
    assert 'value="Mariana Lima"' in html


def test_compra_reserva_a_peca_e_vai_para_o_pagamento(client, vestido, dados_cliente):
    _escolher(client, vestido, "M")
    resposta = _confirmar(client, dados_cliente)
    pedido = Pedido.objects.get()
    assert resposta.status_code == 302 and "mercadopago" in resposta.url
    assert pedido.status == "aguardando"
    assert pedido.total_centavos == 14990 + 3040
    assert pedido.itens.get().nome_produto == "Vestido Céline"
    assert EstoquePorTamanho.objects.get(produto=vestido, tamanho="M").quantidade == 0


def test_preco_vindo_do_navegador_e_ignorado(client, vestido, dados_cliente):
    _escolher(client, vestido, "M")
    client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310-000", "entrega": "motoboy",
                                           "acao": "confirmar", "preco_centavos": "1", "total_centavos": "1"})
    assert Pedido.objects.get().total_centavos == 18030


def test_ultima_peca_nao_e_vendida_duas_vezes(client, vestido, dados_cliente):
    _escolher(client, vestido, "M")
    _confirmar(client, dados_cliente)
    outra = client.__class__()
    resposta = _escolher(outra, vestido, "M")
    assert resposta.status_code == 400  # o M já aparece esgotado para a segunda cliente
    assert Pedido.objects.count() == 1


def test_entrega_precisa_de_endereco(client, vestido, dados_cliente):
    _escolher(client, vestido, "M")
    dados_cliente["rua"] = ""
    resposta = _confirmar(client, dados_cliente)
    assert resposta.status_code == 200
    assert "Preencha este campo para a entrega." in resposta.content.decode()
    assert not Pedido.objects.exists()


def test_retirada_dispensa_endereco(client, vestido, dados_cliente):
    _escolher(client, vestido, "P")
    dados_cliente.update(rua="", numero="", bairro="", cidade="", uf="")
    _confirmar(client, dados_cliente, entrega="retirada")
    pedido = Pedido.objects.get()
    assert pedido.forma_entrega == "retirada" and pedido.total_centavos == 14990


def test_pagamento_fora_do_ar_salva_o_pedido(client, vestido, dados_cliente, settings):
    settings.PAGAMENTO_GATEWAY = "tests.fakes.GatewayForaDoAr"
    _escolher(client, vestido, "M")
    resposta = _confirmar(client, dados_cliente)
    pedido = Pedido.objects.get()
    assert resposta.url == pedido.get_absolute_url()
    assert "combine o pagamento pelo WhatsApp" in client.get(resposta.url).content.decode()
