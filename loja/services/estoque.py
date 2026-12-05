"""Serviço de Estoque: reserva durante o pagamento, baixa definitiva e devolução (RF04)."""
from django.db import transaction
from django.db.models import F

from loja.models import EstoquePorTamanho


class EstoqueInsuficiente(Exception):
    def __init__(self, produto, tamanho):
        self.produto, self.tamanho = produto, tamanho
        super().__init__(f"{produto} tamanho {tamanho or 'único'} esgotado")


def reservar(itens):
    """Diminui o estoque de cada item. Precisa rodar dentro de uma transação; trava as linhas para que duas clientes
    não levem a última peça ao mesmo tempo. Se faltar qualquer item, nada é alterado."""
    if not transaction.get_connection().in_atomic_block:  # não usar assert: o python -O remove
        raise RuntimeError("reservar() deve rodar dentro de transaction.atomic()")
    linhas = {}
    for item in itens:
        chave = (item["produto"].pk, item["tamanho"])
        estoque = (EstoquePorTamanho.objects.select_for_update()
                   .filter(produto_id=item["produto"].pk, tamanho=item["tamanho"]).first())
        if estoque is None or estoque.quantidade < item["quantidade"] + linhas.get(chave, (None, 0))[1]:
            raise EstoqueInsuficiente(item["produto"], item["tamanho"])
        linhas[chave] = (estoque, linhas.get(chave, (None, 0))[1] + item["quantidade"])
    for estoque, quantidade in linhas.values():
        EstoquePorTamanho.objects.filter(pk=estoque.pk).update(quantidade=F("quantidade") - quantidade)


def devolver(pedido):
    """Devolve ao estoque as peças de um pedido que não foi pago."""
    for item in pedido.itens.all():
        if item.produto_id:
            EstoquePorTamanho.objects.filter(produto_id=item.produto_id, tamanho=item.tamanho).update(
                quantidade=F("quantidade") + item.quantidade)
