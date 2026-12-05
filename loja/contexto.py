from django.conf import settings

from .models import Aviso


def loja(request):
    """Dados da loja disponíveis em todos os templates, com o aviso da faixa que estiver ligado."""
    return {"loja": settings.LOJA, "aviso_faixa": Aviso.atual()}
