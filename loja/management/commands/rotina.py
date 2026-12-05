"""Rotina agendada (cron a cada 5 minutos): devolve reservas vencidas e manda o lembrete de pagamento (RF07)."""
from django.core.management.base import BaseCommand

from loja.services import pedidos


class Command(BaseCommand):
    help = "Cancela pedidos com reserva vencida e envia lembretes de pagamento pendente."

    def handle(self, *args, **opcoes):
        lembretes = pedidos.enviar_lembretes()
        cancelados = pedidos.cancelar_vencidos()
        self.stdout.write(f"lembretes enviados: {lembretes}; pedidos cancelados: {cancelados}")
