"""Ajustes pedidos pela parceira na 1ª rodada de validação (18/11/2026): faixa de aviso que a dona muda sozinha e o mesmo
modelo em cores diferentes, cada cor com o próprio estoque."""
import pytest
from django.core.management import call_command
from django.urls import reverse

from loja.models import Aviso, EstoquePorTamanho, Produto

pytestmark = pytest.mark.django_db


def _noel(cor, ativo=True):
    produto = Produto.objects.create(nome=f"Vestido Noel {cor}", slug=f"vestido-noel-{cor.lower()}", preco_centavos=13990,
                                     modelo="Vestido Noel", cor=cor, ativo=ativo)
    EstoquePorTamanho.objects.create(produto=produto, tamanho="", quantidade=1)
    return produto


def test_faixa_aparece_em_todas_as_paginas_quando_ligada(client, vestido):
    Aviso.objects.create(texto="Black Friday: segunda peça com 20% de desconto")
    for url in (reverse("loja:vitrine"), reverse("loja:produto", args=[vestido.slug])):
        assert "Black Friday: segunda peça com 20% de desconto" in client.get(url).content.decode()


def test_faixa_fica_numa_regiao_com_nome_para_o_leitor_de_tela(client):
    """Revisão do PR #4: fora de uma região, quem navega por regiões no leitor de tela pula o aviso."""
    Aviso.objects.create(texto="Black Friday: segunda peça com 20% de desconto")
    assert '<aside class="faixa" aria-label="Aviso da loja">' in client.get(reverse("loja:vitrine")).content.decode()


def test_faixa_desligada_some_sem_apagar_o_texto(client):
    aviso = Aviso.objects.create(texto="Frete grátis no fim de semana", ativo=False)
    assert 'class="faixa"' not in client.get(reverse("loja:vitrine")).content.decode()
    assert Aviso.objects.filter(pk=aviso.pk).exists()


def test_vale_o_aviso_mudado_por_ultimo(client):
    Aviso.objects.create(texto="Aviso antigo")
    novo = Aviso.objects.create(texto="Aviso novo")
    html = client.get(reverse("loja:vitrine")).content.decode()
    assert novo.texto in html and "Aviso antigo" not in html


def test_texto_da_faixa_e_escapado(client):
    Aviso.objects.create(texto='<script>alert("x")</script>')
    html = client.get(reverse("loja:vitrine")).content.decode()
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_cada_cor_mostra_as_outras_do_mesmo_modelo(client):
    preto, vermelho = _noel("Preto"), _noel("Vermelho")
    _noel("Branco", ativo=False)
    html = client.get(reverse("loja:produto", args=[preto.slug])).content.decode()
    assert 'aria-current="page">Preto<' in html
    assert vermelho.get_absolute_url() in html
    assert "vestido-noel-branco" not in html  # cor fora de venda não aparece


def test_cada_cor_tem_o_proprio_estoque(client):
    preto, vermelho = _noel("Preto"), _noel("Vermelho")
    client.post(reverse("loja:produto", args=[preto.slug]), {"tamanho": ""})
    assert client.session["carrinho"][0]["produto_id"] == preto.pk
    assert EstoquePorTamanho.objects.get(produto=vermelho).quantidade == 1


def test_produto_sem_modelo_nao_mostra_cores(client, vestido):
    assert "Cores deste modelo" not in client.get(reverse("loja:produto", args=[vestido.slug])).content.decode()


def test_demo_cria_as_pecas_e_um_aviso_de_exemplo():
    call_command("demo")
    call_command("demo")  # rodar de novo não duplica nada
    assert Produto.objects.filter(modelo="Vestido Noel").count() == 3
    assert Aviso.objects.count() == 1
