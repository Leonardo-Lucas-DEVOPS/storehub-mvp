"""Fotos convertidas para WebP (RF01/RNF03) e o adaptador do Melhor Envio com a resposta da API simulada."""
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from loja.models import FotoProduto
from loja.services import frete

pytestmark = pytest.mark.django_db


def _jpeg(largura=3000, altura=4000):
    saida = BytesIO()
    Image.new("RGB", (largura, altura), (200, 30, 40)).save(saida, "JPEG")
    return SimpleUploadedFile("foto-do-celular.jpg", saida.getvalue(), content_type="image/jpeg")


def test_foto_do_celular_vira_webp_menor(vestido, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    foto = FotoProduto.objects.create(produto=vestido, imagem=_jpeg(), texto_alternativo="Vestido Céline vermelho, frente")
    assert foto.imagem.name.endswith(".webp")
    with Image.open(foto.imagem.path) as imagem:
        assert imagem.format == "WEBP" and max(imagem.size) <= 1600


class _Resposta:
    def __init__(self, dados):
        self.dados = dados

    def raise_for_status(self):
        pass

    def json(self):
        return self.dados


def test_melhor_envio_escolhe_a_cotacao_mais_barata(vestido, settings, monkeypatch):
    settings.MELHOR_ENVIO_TOKEN = "token-de-teste"
    vestido.peso_g, vestido.altura_cm, vestido.largura_cm, vestido.comprimento_cm = 400, 5, 25, 30
    cotacoes = [
        {"name": "SEDEX", "price": "35.10", "delivery_time": 2, "company": {"name": "Correios"}},
        {"name": "PAC", "price": "22.90", "delivery_time": 5, "company": {"name": "Correios"}},
        {"name": ".Package", "error": "Transportadora não atende este trecho."},
    ]
    monkeypatch.setattr(frete.requests, "post", lambda *a, **k: _Resposta(cotacoes))
    itens = [{"produto": vestido, "tamanho": "M", "quantidade": 1, "preco_centavos": vestido.preco_centavos}]
    opcao = frete.MelhorEnvio().cotar("30140071", itens)
    assert opcao.preco_centavos == 2290 and opcao.prazo == "até 5 dias úteis" and opcao.servico == "Correios PAC"


def test_distancia_pela_awesomeapi(settings, monkeypatch):
    monkeypatch.setattr(frete.requests, "get", lambda *a, **k: _Resposta({"lat": "-23.5505", "lng": "-46.6333"}))
    km = frete.DistanciaAwesomeAPI().km_ate("01001000")
    assert 5 < km < 7  # do Tatuapé ao centro de São Paulo, em linha reta
