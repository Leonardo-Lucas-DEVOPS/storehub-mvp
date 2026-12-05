"""Testes da rotina agendada: reservas vencidas e lembrete de pagamento (RF07)."""
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from loja.models import EstoquePorTamanho, Pedido

pytestmark = pytest.mark.django_db


@pytest.fixture
def pedido(client, vestido, dados_cliente):
    client.post(reverse("loja:produto", args=[vestido.slug]), {"tamanho": "M"})
    client.post(reverse("loja:checkout"), {**dados_cliente, "cep": "03310000", "entrega": "motoboy", "acao": "confirmar"})
    return Pedido.objects.get()


def test_reserva_vencida_devolve_a_peca_e_cancela(pedido, vestido):
    Pedido.objects.filter(pk=pedido.pk).update(reserva_ate=timezone.now() - timedelta(minutes=1))
    call_command("rotina")
    assert Pedido.objects.get().status == "cancelado"
    assert EstoquePorTamanho.objects.get(produto=vestido, tamanho="M").quantidade == 1


def test_lembrete_sai_uma_unica_vez(pedido):
    Pedido.objects.filter(pk=pedido.pk).update(criado_em=timezone.now() - timedelta(hours=3))
    call_command("rotina")
    call_command("rotina")
    assert len(mail.outbox) == 1
    assert "esperando o pagamento" in mail.outbox[0].subject


def test_pedido_pago_nao_recebe_lembrete(pedido):
    Pedido.objects.filter(pk=pedido.pk).update(status="pago", criado_em=timezone.now() - timedelta(hours=3))
    call_command("rotina")
    assert mail.outbox == []


def test_lembrete_mostra_o_prazo_no_horario_de_sao_paulo(pedido):
    """Revisão do PR #2: o prazo no e-mail não pode sair em UTC."""
    Pedido.objects.filter(pk=pedido.pk).update(criado_em=timezone.now() - timedelta(hours=3))
    call_command("rotina")
    prazo = timezone.localtime(Pedido.objects.get().reserva_ate)
    assert f"{prazo:%d/%m às %H:%M}" in mail.outbox[0].body
