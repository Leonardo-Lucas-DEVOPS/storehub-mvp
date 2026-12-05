"""Carrega dados fictícios de demonstração: peças da Coleção Privé com estoque por tamanho, o Vestido Noel em três cores
(uma peça de cada, como na loja de verdade) e um aviso de exemplo na faixa do topo."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from loja.models import Aviso, Cliente, EstoquePorTamanho, ItemDoPedido, Pedido, Produto

PECAS = [
    # nome, slug, preço, descrição, modelo, cor, estoque por tamanho ("" = tamanho único)
    ("Vestido Céline", "vestido-celine", 14990, "Vestido longo de malha com alças finas, costas nua e franzido na cintura.",
     "", "", [("P", 2), ("M", 1), ("G", 0)]),
    ("Vestido Noel Preto", "vestido-noel-preto", 13990, "Vestido com amarração no pescoço e saia com babado.",
     "Vestido Noel", "Preto", [("", 1)]),
    ("Vestido Noel Vermelho", "vestido-noel-vermelho", 13990, "Vestido com amarração no pescoço e saia com babado.",
     "Vestido Noel", "Vermelho", [("", 1)]),
    ("Vestido Noel Branco", "vestido-noel-branco", 13990, "Vestido com amarração no pescoço e saia com babado.",
     "Vestido Noel", "Branco", [("", 1)]),
    ("Conjunto Mon Amour", "conjunto-mon-amour", 19990, "Cropped com amarração no pescoço e calça de cintura alta.",
     "", "", [("P", 1), ("M", 0), ("G", 0)]),
]
AVISO_EXEMPLO = "Aviso de exemplo: troque este texto no painel, em Avisos da faixa."

# Pedidos fictícios para a tarefa do painel na sessão de validação (nomes inventados, e-mails de exemplo)
PEDIDOS_SESSAO = [
    ("Joana Prado", "joana.teste@exemplo.com", "conjunto-mon-amour", "P", "envio", "Envio", 2290, Pedido.Status.AGUARDANDO),
    ("Carla Nunes", "carla.teste@exemplo.com", "vestido-noel-preto", "", "retirada", "Retirada", 0, Pedido.Status.ENVIADO),
]


class Command(BaseCommand):
    help = "Cria produtos de demonstração (dados fictícios) e um aviso de exemplo."

    def add_arguments(self, parser):
        parser.add_argument("--sessao", action="store_true",
                            help="Prepara a sessão de validação: apaga os pedidos, volta o estoque e o aviso de exemplo e "
                                 "cria dois pedidos fictícios para a tarefa do painel.")

    @transaction.atomic
    def handle(self, *args, **opcoes):
        if opcoes["sessao"]:
            Pedido.objects.all().delete()
            Cliente.objects.all().delete()
            Aviso.objects.all().delete()
        for nome, slug, preco, descricao, modelo, cor, grade in PECAS:
            produto, _ = Produto.objects.update_or_create(slug=slug, defaults={
                "nome": nome, "preco_centavos": preco, "descricao": descricao, "destaque": True, "modelo": modelo, "cor": cor,
                "peso_g": 400, "altura_cm": 5, "largura_cm": 25, "comprimento_cm": 30})
            produto.estoques.exclude(tamanho__in=[t for t, _ in grade]).delete()
            for ordem, (tamanho, qtd) in enumerate(grade):
                EstoquePorTamanho.objects.update_or_create(produto=produto, tamanho=tamanho, defaults={"quantidade": qtd, "ordem": ordem})
        if not Aviso.objects.exists():
            Aviso.objects.create(texto=AVISO_EXEMPLO)
        if opcoes["sessao"]:
            self._pedidos_da_sessao()
        self.stdout.write(self.style.SUCCESS(f"{len(PECAS)} produtos de demonstração prontos."))

    def _pedidos_da_sessao(self):
        agora = timezone.now()
        for nome, email, slug, tamanho, entrega, servico, frete, status in PEDIDOS_SESSAO:
            produto = Produto.objects.get(slug=slug)
            cliente = Cliente.objects.create(nome=nome, email=email, telefone="11900000000")
            pedido = Pedido.objects.create(
                cliente=cliente, status=status, forma_entrega=entrega, frete_servico=servico,
                itens_centavos=produto.preco_centavos, frete_centavos=frete, total_centavos=produto.preco_centavos + frete,
                reserva_ate=agora + timedelta(hours=12),
                **({"enviado_em": agora} if status == Pedido.Status.ENVIADO else {}),
                **({"rua": "Rua de Teste", "numero": "10", "bairro": "Centro", "cidade": "São Paulo", "uf": "SP"}
                   if entrega != "retirada" else {}))
            ItemDoPedido.objects.create(pedido=pedido, produto=produto, nome_produto=produto.nome, tamanho=tamanho,
                                        quantidade=1, preco_unitario_centavos=produto.preco_centavos)
        self.stdout.write(f"{len(PEDIDOS_SESSAO)} pedidos fictícios criados para a tarefa do painel.")
