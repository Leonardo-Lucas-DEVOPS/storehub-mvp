"""Versões falsas dos serviços externos, com o mesmo contrato das reais (padrão Strategy).
Os testes rodam sem internet e sem movimentar dinheiro de verdade."""
from loja.services.frete import EstrategiaFrete, OpcaoFrete
from loja.services.pagamento import Cobranca, GatewayPagamento, SituacaoPagamento


class GatewayFalso(GatewayPagamento):
    pagamentos = {}  # id -> SituacaoPagamento, preenchido pelo teste

    def criar_cobranca(self, pedido):
        return Cobranca(f"pref-{pedido.pk}", f"https://www.mercadopago.com.br/checkout/teste/{pedido.token}")

    def consultar(self, pagamento_id):
        return self.pagamentos[str(pagamento_id)]

    @classmethod
    def aprovar(cls, pagamento_id, pedido, valor_centavos=None, forma="bank_transfer"):
        cls.pagamentos[str(pagamento_id)] = SituacaoPagamento(
            str(pagamento_id), "approved", pedido.total_centavos if valor_centavos is None else valor_centavos, pedido.token, forma)


class GatewayForaDoAr(GatewayPagamento):
    def criar_cobranca(self, pedido):
        raise ConnectionError("Mercado Pago fora do ar")


class DistanciaFixa:
    """9,4 km em linha reta x fator 1,3 = 12,2 km de rota."""

    def km_ate(self, cep):
        return 9.4


class EnvioFalso(EstrategiaFrete):
    codigo = "envio"

    def cotar(self, cep, itens):
        return OpcaoFrete("envio", "Envio", 2290, "até 5 dias úteis", "Correios PAC")


class EnvioForaDoAr(EstrategiaFrete):
    codigo = "envio"

    def cotar(self, cep, itens):
        raise ConnectionError("Melhor Envio fora do ar")
