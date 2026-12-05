"""Política de Segurança de Conteúdo (CSP): só scripts, estilos e imagens do próprio site (RNF02)."""

CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self' https://www.mercadopago.com.br; frame-ancestors 'none'; base-uri 'self'"


class PoliticaDeConteudo:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        resposta.setdefault("Content-Security-Policy", CSP)
        return resposta
