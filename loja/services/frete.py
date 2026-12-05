"""Serviço de Frete com o padrão Strategy (RF03).

O checkout pede "as opções de entrega para este CEP" a um único ponto (cotar). Cada forma de entrega é uma estratégia
com o mesmo contrato: recebe o CEP e os itens e devolve uma OpcaoFrete ou None (quando não atende aquele CEP). Se uma
estratégia falhar (serviço externo fora do ar), as outras continuam aparecendo.
"""
import logging
import math
import re
from dataclasses import dataclass

import requests
from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger(__name__)


class CepInvalido(ValueError):
    pass


def normalizar_cep(cep):
    digitos = re.sub(r"\D", "", cep or "")
    if len(digitos) != 8:
        raise CepInvalido("CEP incompleto: digite os 8 números.")
    return digitos


@dataclass(frozen=True)
class OpcaoFrete:
    codigo: str  # envio, motoboy ou retirada
    nome: str
    preco_centavos: int
    prazo: str
    servico: str = ""


class EstrategiaFrete:
    codigo = ""

    def cotar(self, cep, itens):  # pragma: no cover - contrato
        raise NotImplementedError


class MelhorEnvio(EstrategiaFrete):
    """Cotação de Correios e transportadoras pela API do Melhor Envio. Só vale se todas as peças têm peso e medidas."""
    codigo = "envio"

    def cotar(self, cep, itens):
        if not settings.MELHOR_ENVIO_TOKEN or not all(i["produto"].tem_medidas for i in itens):
            return None
        corpo = {
            "from": {"postal_code": settings.LOJA["cep_origem"]},
            "to": {"postal_code": cep},
            "products": [{
                "id": str(i["produto"].pk), "width": i["produto"].largura_cm, "height": i["produto"].altura_cm,
                "length": i["produto"].comprimento_cm, "weight": i["produto"].peso_g / 1000,
                "insurance_value": i["preco_centavos"] / 100, "quantity": i["quantidade"],
            } for i in itens],
        }
        resposta = requests.post(settings.MELHOR_ENVIO_URL, json=corpo, timeout=settings.HTTP_TIMEOUT, headers={
            "Authorization": f"Bearer {settings.MELHOR_ENVIO_TOKEN}", "Accept": "application/json",
            "User-Agent": "StoreHub MVP",
        })
        resposta.raise_for_status()
        cotacoes = [c for c in resposta.json() if not c.get("error") and c.get("price")]
        if not cotacoes:
            return None
        melhor = min(cotacoes, key=lambda c: float(c["price"]))
        dias = melhor.get("delivery_time") or melhor.get("custom_delivery_time")
        return OpcaoFrete("envio", "Envio", round(float(melhor["price"]) * 100),
                          f"até {dias} dias úteis" if dias else "prazo informado no envio",
                          f"{melhor.get('company', {}).get('name', '')} {melhor.get('name', '')}".strip())


class DistanciaAwesomeAPI:
    """Distância aproximada até o CEP: coordenadas do CEP (AwesomeAPI) e distância em linha reta vezes um fator de rota."""

    def km_ate(self, cep):
        resposta = requests.get(f"https://cep.awesomeapi.com.br/json/{cep}", timeout=settings.HTTP_TIMEOUT)
        resposta.raise_for_status()
        dados = resposta.json()
        return haversine_km(settings.LOJA["lat"], settings.LOJA["lng"], float(dados["lat"]), float(dados["lng"]))


def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def preco_motoboy(km, regras=None):
    """Preço pela distância, progressivo: cada faixa cobra o seu preço só pelos km dentro dela (de 0 a 5 km a R$ 3,00,
    de 5 a 7 km a R$ 2,50 e acima de 7 km a R$ 2,00, por exemplo). Respeita o valor mínimo."""
    regras = regras or settings.MOTOBOY
    faixas = regras["faixas"]
    total = 0.0
    for n, (inicio, centavos) in enumerate(faixas):
        fim = faixas[n + 1][0] if n + 1 < len(faixas) else float("inf")
        if km > inicio:
            total += (min(km, fim) - inicio) * centavos
    return max(regras["minimo_centavos"], round(total))


def cep_atendido_motoboy(cep, regras=None):
    regras = regras or settings.MOTOBOY
    return any(inicio <= cep <= fim for inicio, fim in regras["ceps"])


class Motoboy(EstrategiaFrete):
    codigo = "motoboy"

    def __init__(self, distancia=None):
        self.distancia = distancia or import_string(settings.DISTANCIA_PROVEDOR)()

    def cotar(self, cep, itens):
        if not cep_atendido_motoboy(cep):
            return None
        km = round(self.distancia.km_ate(cep) * settings.MOTOBOY["fator_rota"], 1)
        return OpcaoFrete("motoboy", "Motoboy", preco_motoboy(km), f"hoje · {km:.1f} km".replace(".", ","))


class Retirada(EstrategiaFrete):
    codigo = "retirada"

    def cotar(self, cep, itens):
        return OpcaoFrete("retirada", "Retirada", 0, "combinar pelo WhatsApp")


def estrategias():
    return [import_string(caminho)() for caminho in settings.FRETE_ESTRATEGIAS]


def cotar(cep, itens, lista=None):
    """Todas as opções de entrega para o CEP, da mais barata para a mais cara. Uma estratégia que falha é ignorada."""
    cep = normalizar_cep(cep)
    opcoes = []
    for estrategia in (lista if lista is not None else estrategias()):
        try:
            opcao = estrategia.cotar(cep, itens)
        except Exception:  # serviço externo fora do ar ou resposta inválida: segue sem essa opção
            log.warning("Frete %s indisponível para o CEP %s", estrategia.codigo, cep, exc_info=True)
            continue
        if opcao:
            opcoes.append(opcao)
    return opcoes
