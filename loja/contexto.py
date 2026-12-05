from django.conf import settings


def loja(request):
    """Dados da loja disponíveis em todos os templates."""
    return {"loja": settings.LOJA}
