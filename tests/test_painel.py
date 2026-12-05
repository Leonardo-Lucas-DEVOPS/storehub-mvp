"""Testes do painel da dona (RF06) e do acesso (RNF01)."""
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from loja.models import Cliente, Pedido

pytestmark = pytest.mark.django_db
SENHA = "Senha-de-teste-123"


@pytest.fixture
def dona(db):
    return User.objects.create_user("beatriz", "dona@exemplo.com", SENHA, is_staff=True)


@pytest.fixture
def pedidos_exemplo(db):
    from django.utils import timezone

    cliente = Cliente.objects.create(nome="Mariana Lima", email="m@exemplo.com", telefone="11900000000")
    base = {"cliente": cliente, "itens_centavos": 14990, "total_centavos": 14990, "reserva_ate": timezone.now()}
    pago = Pedido.objects.create(status="pago", forma_entrega="motoboy", pago_em=timezone.now(), **base)
    aguardando = Pedido.objects.create(status="aguardando", forma_entrega="envio", **base)
    return pago, aguardando


def test_painel_exige_login(client):
    resposta = client.get(reverse("painel:pedidos"))
    assert resposta.status_code == 302 and reverse("painel:entrar") in resposta.url


def test_cliente_sem_perfil_de_dona_nao_entra(client, db):
    User.objects.create_user("cliente", "c@exemplo.com", SENHA)
    client.login(username="cliente", password=SENHA)
    assert client.get(reverse("painel:pedidos")).status_code == 302


def test_lista_e_filtro_por_situacao(client, dona, pedidos_exemplo):
    client.login(username="beatriz", password=SENHA)
    html = client.get(reverse("painel:pedidos")).content.decode()
    assert "Novo pedido pago" in html and "Mariana Lima" in html
    filtrado = client.get(reverse("painel:pedidos") + "?status=pago").context["pedidos"]
    assert [p.status for p in filtrado] == ["pago"]


def test_marcar_como_enviado(client, dona, pedidos_exemplo):
    pago, _ = pedidos_exemplo
    client.login(username="beatriz", password=SENHA)
    client.post(reverse("painel:enviado", args=[pago.pk]), {"codigo_rastreio": "BR123"})
    pago.refresh_from_db()
    assert pago.status == "enviado" and pago.codigo_rastreio == "BR123"


def test_senha_guardada_com_argon2(dona):
    assert dona.password.startswith("argon2$argon2id$")


def test_bloqueio_depois_de_5_senhas_erradas(client, dona):
    for _ in range(5):
        resposta = client.post(reverse("painel:entrar"), {"username": "beatriz", "password": "errada"})
        assert "E-mail ou senha incorretos." in resposta.content.decode()
    resposta = client.post(reverse("painel:entrar"), {"username": "beatriz", "password": SENHA})
    assert resposta.status_code == 429
    assert "Muitas tentativas" in resposta.content.decode()


def test_sair_encerra_a_sessao(client, dona):
    client.login(username="beatriz", password=SENHA)
    client.post(reverse("painel:sair"))
    assert client.get(reverse("painel:pedidos")).status_code == 302
