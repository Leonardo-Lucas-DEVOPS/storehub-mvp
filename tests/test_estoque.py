"""Testes unitários do serviço de estoque (RF04)."""
import pytest
from django.db import IntegrityError, transaction

from loja.models import EstoquePorTamanho
from loja.services import estoque


def _item(produto, tamanho, quantidade=1):
    return {"produto": produto, "tamanho": tamanho, "quantidade": quantidade, "preco_centavos": produto.preco_centavos}


def _qtd(produto, tamanho):
    return EstoquePorTamanho.objects.get(produto=produto, tamanho=tamanho).quantidade


def test_reserva_diminui_o_estoque(vestido):
    with transaction.atomic():
        estoque.reservar([_item(vestido, "P")])
    assert _qtd(vestido, "P") == 1


def test_sem_estoque_nada_e_alterado(vestido):
    with pytest.raises(estoque.EstoqueInsuficiente):
        with transaction.atomic():
            estoque.reservar([_item(vestido, "P"), _item(vestido, "G")])
    assert _qtd(vestido, "P") == 2  # a reserva do P foi desfeita junto


def test_quantidade_maior_que_o_estoque(vestido):
    with pytest.raises(estoque.EstoqueInsuficiente):
        with transaction.atomic():
            estoque.reservar([_item(vestido, "M", 2)])


def test_um_unico_registro_por_produto_e_tamanho(vestido):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            EstoquePorTamanho.objects.create(produto=vestido, tamanho="P", quantidade=5)


@pytest.mark.django_db(transaction=True)
def test_reserva_fora_de_transacao_e_recusada(vestido):
    """Revisão do PR #1: a proteção não pode depender de assert (removido com python -O)."""
    itens = [{"produto": vestido, "tamanho": "P", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    with pytest.raises(RuntimeError):
        estoque.reservar(itens)
    assert vestido.estoques.get(tamanho="P").quantidade == 2
