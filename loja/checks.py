"""Checagens do Django para a loja: o pagamento simulado nunca pode ir para produção."""
from django.conf import settings
from django.core.checks import Error, register

from .services.pagamento import em_demonstracao


@register()
def pagamento_simulado_so_em_teste(app_configs, **kwargs):
    if em_demonstracao() and not settings.DEBUG:
        return [Error("O pagamento simulado (GatewayDemonstracao) está ligado com DEBUG desligado.",
                      hint="Em produção, use loja.services.pagamento.MercadoPagoGateway.", id="loja.E001")]
    return []
