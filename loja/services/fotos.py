"""Fotos enviadas pelo celular: reduzidas e convertidas para WebP antes de salvar (RNF03)."""
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

LADO_MAXIMO = 1200
QUALIDADE = 80


def otimizar(foto):
    arquivo = foto.imagem
    if not arquivo or getattr(arquivo, "_committed", True):
        return  # nada novo para converter
    imagem = ImageOps.exif_transpose(Image.open(arquivo)).convert("RGB")
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO * 4 // 3))
    saida = BytesIO()
    imagem.save(saida, "WEBP", quality=QUALIDADE)
    nome = Path(arquivo.name).stem + ".webp"
    foto.imagem = ContentFile(saida.getvalue(), name=nome)
