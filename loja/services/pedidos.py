"""Serviço de Pedido (RF04, RF05 e RF07): cria o pedido com reserva, confirma o pagamento e cuida das reservas vencidas."""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from loja.models import Cliente, ItemDoPedido, Pedido, Produto

from . import avisos, estoque
from .pagamento import gateway

log = logging.getLogger(__name__)


def montar_itens(carrinho):
    """Converte o carrinho da sessão em itens com o preço lido do banco (o valor do navegador nunca é usado)."""
    itens = []
    produtos = {p.pk: p for p in Produto.objects.filter(pk__in=[c["produto_id"] for c in carrinho], ativo=True)}
    for linha in carrinho:
        produto = produtos.get(linha["produto_id"])
        if produto is None:
            continue
        quantidade = max(1, int(linha.get("quantidade", 1)))
        itens.append({"produto": produto, "tamanho": linha.get("tamanho", ""), "quantidade": quantidade,
                      "preco_centavos": produto.preco_centavos})
    return itens


def total_itens(itens):
    return sum(i["preco_centavos"] * i["quantidade"] for i in itens)


@transaction.atomic
def criar_pedido(itens, dados, opcao_frete, endereco=None):
    """Grava Cliente, Pedido e Itens e reserva o estoque numa única transação. Se faltar peça, nada é gravado."""
    if not itens:
        raise ValueError("Carrinho vazio.")
    estoque.reservar(itens)
    cliente, _ = Cliente.objects.get_or_create(
        email=dados["email"].lower(), defaults={"nome": dados["nome"], "telefone": dados["telefone"]})
    itens_centavos = total_itens(itens)
    pedido = Pedido.objects.create(
        cliente=cliente,
        forma_entrega=opcao_frete.codigo,
        frete_servico=opcao_frete.servico or opcao_frete.nome,
        itens_centavos=itens_centavos,
        frete_centavos=opcao_frete.preco_centavos,
        total_centavos=itens_centavos + opcao_frete.preco_centavos,
        reserva_ate=timezone.now() + timedelta(hours=settings.LOJA["reserva_horas"]),
        **(endereco or {}),
    )
    ItemDoPedido.objects.bulk_create([ItemDoPedido(
        pedido=pedido, produto=i["produto"], nome_produto=i["produto"].nome, tamanho=i["tamanho"],
        quantidade=i["quantidade"], preco_unitario_centavos=i["preco_centavos"]) for i in itens])
    return pedido


def confirmar_pagamento(pagamento_id):
    """Consulta o pagamento no gateway e, se aprovado com o valor certo, marca o pedido como pago.
    É idempotente: o mesmo aviso recebido de novo não muda nada. Devolve o pedido (ou None)."""
    situacao = gateway().consultar(pagamento_id)
    with transaction.atomic():
        pedido = Pedido.objects.select_for_update().filter(token=situacao.referencia).first()
        if pedido is None:
            log.warning("Aviso de pagamento %s sem pedido", pagamento_id)
            return None
        if situacao.status != "approved" or pedido.status != Pedido.Status.AGUARDANDO:
            return pedido
        if situacao.valor_centavos != pedido.total_centavos:
            log.warning("Pagamento %s com valor diferente do pedido %s", pagamento_id, pedido.pk)
            return pedido
        pedido.status = Pedido.Status.PAGO
        pedido.pago_em = timezone.now()
        pedido.pagamento_id = situacao.id
        pedido.forma_pagamento = "pix" if situacao.forma in ("bank_transfer", "pix") else "cartao"
        pedido.save(update_fields=["status", "pago_em", "pagamento_id", "forma_pagamento"])
    avisos.pedido_pago(pedido)
    return pedido


def cancelar_vencidos(agora=None):
    """Pedidos aguardando com a reserva vencida: devolve as peças e cancela. Devolve quantos foram cancelados."""
    agora = agora or timezone.now()
    cancelados = 0
    for pedido in Pedido.objects.filter(status=Pedido.Status.AGUARDANDO, reserva_ate__lt=agora):
        with transaction.atomic():
            travado = Pedido.objects.select_for_update().get(pk=pedido.pk)
            if travado.status != Pedido.Status.AGUARDANDO:
                continue
            estoque.devolver(travado)
            travado.status = Pedido.Status.CANCELADO
            travado.save(update_fields=["status"])
            cancelados += 1
    return cancelados


def enviar_lembretes(agora=None):
    """RF07 (desejável): um único lembrete por pedido aguardando há mais de X horas, antes de a reserva vencer."""
    agora = agora or timezone.now()
    limite = agora - timedelta(hours=settings.LOJA["lembrete_horas"])
    enviados = 0
    for pedido in Pedido.objects.filter(status=Pedido.Status.AGUARDANDO, lembrete_enviado_em__isnull=True,
                                        criado_em__lte=limite, reserva_ate__gt=agora):
        avisos.lembrete_pagamento(pedido)
        Pedido.objects.filter(pk=pedido.pk).update(lembrete_enviado_em=agora)
        enviados += 1
    return enviados


def marcar_enviado(pedido, codigo_rastreio=""):
    if pedido.status != Pedido.Status.PAGO:
        raise ValueError("Só um pedido pago pode ser marcado como enviado.")
    pedido.status = Pedido.Status.ENVIADO
    pedido.enviado_em = timezone.now()
    pedido.codigo_rastreio = codigo_rastreio
    pedido.save(update_fields=["status", "enviado_em", "codigo_rastreio"])
