"""Carrega dados fictícios de demonstração: três peças da Coleção Privé com estoque por tamanho."""
from django.core.management.base import BaseCommand

from loja.models import EstoquePorTamanho, Produto

PECAS = [
    ("Vestido Céline", "vestido-celine", 14990, "Vestido longo de malha com alças finas, costas nua e franzido na cintura.", [("P", 2), ("M", 1), ("G", 0)]),
    ("Vestido Noel Preto", "vestido-noel-preto", 13990, "Vestido com amarração no pescoço e saia com babado.", [("P", 1), ("M", 1), ("G", 1)]),
    ("Conjunto Mon Amour", "conjunto-mon-amour", 19990, "Cropped com amarração no pescoço e calça de cintura alta.", [("P", 1), ("M", 0), ("G", 0)]),
]


class Command(BaseCommand):
    help = "Cria produtos de demonstração (dados fictícios)."

    def handle(self, *args, **opcoes):
        for nome, slug, preco, descricao, grade in PECAS:
            produto, _ = Produto.objects.update_or_create(slug=slug, defaults={
                "nome": nome, "preco_centavos": preco, "descricao": descricao, "destaque": True,
                "peso_g": 400, "altura_cm": 5, "largura_cm": 25, "comprimento_cm": 30})
            for ordem, (tamanho, qtd) in enumerate(grade):
                EstoquePorTamanho.objects.update_or_create(produto=produto, tamanho=tamanho, defaults={"quantidade": qtd, "ordem": ordem})
        self.stdout.write(self.style.SUCCESS(f"{len(PECAS)} produtos de demonstração prontos."))
