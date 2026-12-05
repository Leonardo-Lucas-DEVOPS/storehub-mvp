"""Cadastro de produtos pelo admin do Django (responsivo no celular): fotos e estoque por tamanho na mesma tela (RF01)."""
from django.contrib import admin
from django.shortcuts import redirect

from .models import Aviso, Cliente, EstoquePorTamanho, FotoProduto, ItemDoPedido, Pedido, Produto


class FotoInline(admin.TabularInline):
    model = FotoProduto
    extra = 1


class EstoqueInline(admin.TabularInline):
    model = EstoquePorTamanho
    extra = 3


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ("nome", "cor", "preco_centavos", "ativo", "destaque")
    list_filter = ("ativo", "destaque")
    search_fields = ("nome", "modelo", "cor")
    prepopulated_fields = {"slug": ("nome",)}
    inlines = [FotoInline, EstoqueInline]


class ItemInline(admin.TabularInline):
    model = ItemDoPedido
    extra = 0
    readonly_fields = ("produto", "nome_produto", "tamanho", "quantidade", "preco_unitario_centavos")


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "status", "forma_entrega", "total_centavos", "criado_em")
    list_filter = ("status", "forma_entrega")
    readonly_fields = ("token", "itens_centavos", "frete_centavos", "total_centavos", "pagamento_id", "pago_em")
    inlines = [ItemInline]


admin.site.register(Cliente)


@admin.register(Aviso)
class AvisoAdmin(admin.ModelAdmin):
    """A faixa tem um aviso só, que a dona edita no lugar (issue #6): na validação, trocar o texto virou "criar outro"."""
    list_display = ("texto", "ativo", "atualizado_em")
    list_editable = ("ativo",)

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not Aviso.objects.exists()

    def changelist_view(self, request, extra_context=None):
        ids = list(Aviso.objects.values_list("pk", flat=True)[:2])
        if len(ids) == 1:
            return redirect("admin:loja_aviso_change", ids[0])
        if not ids and self.has_add_permission(request):
            return redirect("admin:loja_aviso_add")
        return super().changelist_view(request, extra_context)  # dois ou mais (de antes da correção): lista para arrumar
