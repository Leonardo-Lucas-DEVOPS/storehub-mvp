"""Serviço de Pagamento (RF05): interface de gateway, implementação do Mercado Pago e verificação do aviso (webhook).

O sistema nunca confia no conteúdo do aviso: confere a assinatura e consulta o pagamento na API antes de agir.
Nenhum dado de cartão passa pelo sistema; a cliente paga no ambiente do Mercado Pago.
"""
import hashlib
import hmac
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass(frozen=True)
class Cobranca:
    id: str
    url: str


@dataclass(frozen=True)
class SituacaoPagamento:
    id: str
    status: str  # approved, pending, rejected...
    valor_centavos: int
    referencia: str  # token do pedido
    forma: str = ""


class GatewayPagamento:
    def criar_cobranca(self, pedido):  # pragma: no cover - contrato
        raise NotImplementedError

    def consultar(self, pagamento_id):  # pragma: no cover - contrato
        raise NotImplementedError


class MercadoPagoGateway(GatewayPagamento):
    def __init__(self):
        import mercadopago

        self.sdk = mercadopago.SDK(settings.MERCADOPAGO_ACCESS_TOKEN)

    def criar_cobranca(self, pedido):
        itens = [{"title": f"{i.nome_produto} {i.tamanho}".strip(), "quantity": i.quantidade,
                  "unit_price": i.preco_unitario_centavos / 100, "currency_id": "BRL"} for i in pedido.itens.all()]
        if pedido.frete_centavos:
            itens.append({"title": f"Frete ({pedido.get_forma_entrega_display()})", "quantity": 1,
                          "unit_price": pedido.frete_centavos / 100, "currency_id": "BRL"})
        url_pedido = settings.SITE_URL.rstrip("/") + pedido.get_absolute_url()
        resposta = self.sdk.preference().create({
            "items": itens,
            "external_reference": pedido.token,
            "payer": {"email": pedido.cliente.email, "name": pedido.cliente.nome},
            "back_urls": {"success": url_pedido, "pending": url_pedido, "failure": url_pedido},
            "auto_return": "approved",
            "notification_url": settings.SITE_URL.rstrip("/") + "/pagamento/aviso/",
            "expires": True,
            "expiration_date_to": pedido.reserva_ate.isoformat(),
        })
        dados = resposta["response"]
        return Cobranca(dados["id"], dados["init_point"])

    def consultar(self, pagamento_id):
        dados = self.sdk.payment().get(pagamento_id)["response"]
        return SituacaoPagamento(str(dados["id"]), dados.get("status", ""), round(float(dados.get("transaction_amount", 0)) * 100),
                                 dados.get("external_reference", ""), dados.get("payment_type_id", ""))


class GatewayDemonstracao(GatewayPagamento):
    """Pagamento simulado para os testes de usabilidade com a parceira, com dados fictícios: nenhum dinheiro é cobrado.
    Só funciona com DEBUG ligado (a checagem loja.E001 impede o uso em produção)."""
    PREFIXO = "demo-"

    def __init__(self):
        if not settings.DEBUG:  # defesa em profundidade: o Gunicorn não roda a checagem loja.E001
            from django.core.exceptions import ImproperlyConfigured

            raise ImproperlyConfigured("O pagamento simulado só funciona com DEBUG ligado.")

    def criar_cobranca(self, pedido):
        from django.urls import reverse

        return Cobranca(self.PREFIXO + pedido.token, reverse("loja:pagamento_demo", args=[pedido.token]))

    def consultar(self, pagamento_id):
        from loja.models import Pedido

        token = str(pagamento_id).removeprefix(self.PREFIXO)
        pedido = Pedido.objects.get(token=token)
        return SituacaoPagamento(str(pagamento_id), "approved", pedido.total_centavos, token, "pix")


GATEWAY_DEMONSTRACAO = "loja.services.pagamento.GatewayDemonstracao"


def em_demonstracao():
    """Pagamento simulado ligado na configuração. A página simulada também exige DEBUG (veja pagamento_demo)."""
    return settings.PAGAMENTO_GATEWAY == GATEWAY_DEMONSTRACAO


def gateway():
    return import_string(settings.PAGAMENTO_GATEWAY)()


def assinatura_valida(cabecalho_assinatura, request_id, data_id, segredo=None):
    """Confere o cabeçalho x-signature do Mercado Pago ("ts=...,v1=...") com HMAC-SHA256 da chave secreta."""
    segredo = segredo if segredo is not None else settings.MERCADOPAGO_WEBHOOK_SECRET
    if not segredo or not cabecalho_assinatura:
        return False
    partes = dict(p.strip().split("=", 1) for p in cabecalho_assinatura.split(",") if "=" in p)
    ts, v1 = partes.get("ts"), partes.get("v1")
    if not ts or not v1:
        return False
    manifesto = f"id:{str(data_id).lower()};request-id:{request_id};ts:{ts};"
    esperado = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, v1)


def assinar(request_id, data_id, ts, segredo):
    """Monta um cabeçalho x-signature válido (usado nos testes e na versão falsa do gateway)."""
    manifesto = f"id:{str(data_id).lower()};request-id:{request_id};ts:{ts};"
    return f"ts={ts},v1={hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()}"
