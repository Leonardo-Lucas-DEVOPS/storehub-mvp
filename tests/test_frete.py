"""Testes unitários do serviço de frete (RF03)."""
import pytest

from loja.services import frete
from tests.fakes import EnvioForaDoAr


@pytest.mark.parametrize("km, esperado", [
    (2.0, 1000),    # abaixo do mínimo: cobra R$ 10,00
    (5.0, 1500),    # 5 km a R$ 3,00
    (12.2, 3040),   # 5 x 3,00 + 2 x 2,50 + 5,2 x 2,00 = R$ 30,40
])
def test_preco_do_motoboy_e_progressivo_e_respeita_o_minimo(km, esperado):
    assert frete.preco_motoboy(km) == esperado


def test_cep_precisa_de_8_digitos():
    assert frete.normalizar_cep("03310-000") == "03310000"
    with pytest.raises(frete.CepInvalido, match="digite os 8 números"):
        frete.normalizar_cep("0331")


def test_capital_tem_envio_motoboy_e_retirada(vestido):
    itens = [{"produto": vestido, "tamanho": "M", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    opcoes = {o.codigo: o for o in frete.cotar("03310-000", itens)}
    assert set(opcoes) == {"envio", "motoboy", "retirada"}
    assert opcoes["motoboy"].preco_centavos == 3040
    assert opcoes["retirada"].preco_centavos == 0


def test_outro_estado_nao_tem_motoboy(vestido):
    itens = [{"produto": vestido, "tamanho": "M", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    assert {o.codigo for o in frete.cotar("30140-071", itens)} == {"envio", "retirada"}


def test_servico_fora_do_ar_nao_derruba_as_outras_opcoes(vestido):
    itens = [{"produto": vestido, "tamanho": "M", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    lista = [EnvioForaDoAr(), frete.Motoboy(), frete.Retirada()]
    assert {o.codigo for o in frete.cotar("03310000", itens, lista)} == {"motoboy", "retirada"}


def test_melhor_envio_sem_medidas_nao_cota(vestido, settings):
    settings.MELHOR_ENVIO_TOKEN = "token-de-teste"
    itens = [{"produto": vestido, "tamanho": "M", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    assert frete.MelhorEnvio().cotar("03310000", itens) is None
