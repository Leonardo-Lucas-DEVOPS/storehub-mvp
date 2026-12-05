"""Issue #6, vinda da 2ª rodada de validação (05/12/2026): para trocar o texto da faixa, foi criado um aviso novo em vez
de editar o que existia, e ficaram dois cadastrados. Agora a faixa tem um aviso só, e o painel leva direto a ele."""
import pytest
from django.urls import reverse

from loja.models import Aviso

pytestmark = pytest.mark.django_db


def test_com_um_aviso_nao_da_para_criar_outro(admin_client):
    Aviso.objects.create(texto="Aviso de exemplo")
    assert admin_client.get(reverse("admin:loja_aviso_add")).status_code == 403


def test_lista_de_avisos_abre_direto_o_aviso(admin_client):
    aviso = Aviso.objects.create(texto="Aviso de exemplo")
    resposta = admin_client.get(reverse("admin:loja_aviso_changelist"))
    assert resposta.status_code == 302 and resposta.url == reverse("admin:loja_aviso_change", args=[aviso.pk])


def test_sem_aviso_a_lista_abre_o_cadastro(admin_client):
    resposta = admin_client.get(reverse("admin:loja_aviso_changelist"))
    assert resposta.status_code == 302 and resposta.url == reverse("admin:loja_aviso_add")


def test_editar_troca_a_faixa_sem_criar_outro_aviso(admin_client, client):
    aviso = Aviso.objects.create(texto="Aviso de exemplo")
    admin_client.post(reverse("admin:loja_aviso_change", args=[aviso.pk]),
                      {"texto": "Black Friday: segunda peça com 20% de desconto", "ativo": "on", "_save": "Salvar"})
    assert Aviso.objects.count() == 1
    assert "segunda peça com 20%" in client.get(reverse("loja:vitrine")).content.decode()


def test_com_dois_avisos_antigos_a_lista_aparece_para_arrumar(admin_client):
    """Lojas que já ficaram com dois avisos antes da correção veem a lista normal e apagam o que sobra."""
    Aviso.objects.create(texto="Aviso de exemplo")
    Aviso.objects.create(texto="Teste")
    assert admin_client.get(reverse("admin:loja_aviso_changelist")).status_code == 200


def test_painel_tem_atalho_para_o_aviso_da_faixa(client, django_user_model):
    dona = django_user_model.objects.create_user("dona", password="senha-de-teste-123", is_staff=True)
    client.force_login(dona)
    html = client.get(reverse("painel:pedidos")).content.decode()
    assert reverse("admin:loja_aviso_changelist") in html and "Aviso da faixa" in html
