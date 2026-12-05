"""Avisos por e-mail para a cliente e para a dona."""
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from loja.templatetags.dinheiro import reais


def _url(pedido):
    return settings.SITE_URL.rstrip("/") + pedido.get_absolute_url()


def pedido_pago(pedido):
    loja = settings.LOJA["nome"]
    send_mail(f"{loja}: pagamento confirmado (pedido #{pedido.pk})",
              f"Olá, {pedido.cliente.nome}! Recebemos o pagamento de {reais(pedido.total_centavos)}.\n"
              f"Acompanhe o pedido em {_url(pedido)}", None, [pedido.cliente.email])
    send_mail(f"Novo pedido pago: #{pedido.pk}",
              f"{pedido.cliente.nome} pagou {reais(pedido.total_centavos)} ({pedido.get_forma_entrega_display()}).",
              None, [settings.LOJA["email_dona"]])


def lembrete_pagamento(pedido):
    send_mail(f"{settings.LOJA['nome']}: seu pedido está esperando o pagamento",
              f"Olá, {pedido.cliente.nome}! As peças estão reservadas para você até "
              f"{timezone.localtime(pedido.reserva_ate):%d/%m às %H:%M}. Para pagar: {_url(pedido)}", None, [pedido.cliente.email])
