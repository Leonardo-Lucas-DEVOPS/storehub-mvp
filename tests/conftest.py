import pytest
from django.core.cache import cache

from loja.models import EstoquePorTamanho, Produto
from tests.fakes import GatewayFalso

SEGREDO = "segredo-de-teste"


@pytest.fixture(autouse=True)
def servicos_falsos(settings):
    settings.PAGAMENTO_GATEWAY = "tests.fakes.GatewayFalso"
    settings.DISTANCIA_PROVEDOR = "tests.fakes.DistanciaFixa"
    settings.FRETE_ESTRATEGIAS = ["tests.fakes.EnvioFalso", "loja.services.frete.Motoboy", "loja.services.frete.Retirada"]
    settings.MERCADOPAGO_WEBHOOK_SECRET = SEGREDO
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    GatewayFalso.pagamentos.clear()
    cache.clear()
    yield


@pytest.fixture
def vestido(db):
    """Vestido Céline: P com 2, M com 1 e G esgotado."""
    produto = Produto.objects.create(nome="Vestido Céline", slug="vestido-celine", preco_centavos=14990,
                                     descricao="Vestido longo de malha com costas nua.")
    for ordem, (tamanho, qtd) in enumerate([("P", 2), ("M", 1), ("G", 0)]):
        EstoquePorTamanho.objects.create(produto=produto, tamanho=tamanho, quantidade=qtd, ordem=ordem)
    return produto


DADOS_CLIENTE = {
    "nome": "Mariana Lima", "email": "mariana.teste@exemplo.com", "telefone": "(11) 90000-0000",
    "rua": "Rua das Flores", "numero": "100", "complemento": "", "bairro": "Tatuapé", "cidade": "São Paulo", "uf": "SP",
}


@pytest.fixture
def dados_cliente():
    return dict(DADOS_CLIENTE)
