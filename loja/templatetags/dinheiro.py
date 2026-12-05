from django import template

register = template.Library()


@register.filter
def reais(centavos):
    """1234 -> 'R$ 12,34'; 123456 -> 'R$ 1.234,56'."""
    try:
        valor = int(centavos)
    except (TypeError, ValueError):
        return ""
    inteiro, resto = divmod(valor, 100)
    milhar = f"{inteiro:,}".replace(",", ".")
    return f"R$ {milhar},{resto:02d}"
