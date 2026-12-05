from django.apps import AppConfig


class LojaConfig(AppConfig):
    name = "loja"
    verbose_name = "Loja"

    def ready(self):
        from . import checks  # noqa: F401 - registra as checagens
