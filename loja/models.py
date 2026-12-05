"""Modelo de dados do MVP: Produto, EstoquePorTamanho, Cliente, Pedido e ItemDoPedido (Experiência Prática 2) e Aviso."""
import secrets

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse


def novo_token():
    return secrets.token_hex(16)  # 32 caracteres, imprevisível: é o que dá acesso à página do pedido


class Produto(models.Model):
    nome = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    descricao = models.TextField(blank=True)
    preco_centavos = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    peso_g = models.PositiveIntegerField(null=True, blank=True)
    altura_cm = models.PositiveIntegerField(null=True, blank=True)
    largura_cm = models.PositiveIntegerField(null=True, blank=True)
    comprimento_cm = models.PositiveIntegerField(null=True, blank=True)
    ativo = models.BooleanField(default=True)
    destaque = models.BooleanField(default=False)
    modelo = models.CharField(
        max_length=120, blank=True,
        help_text="Mesmo modelo em cores diferentes: use o mesmo nome em todas, por exemplo \"Vestido Noel\".")
    cor = models.CharField(max_length=40, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-destaque", "nome"]

    def __str__(self):
        return self.nome

    def get_absolute_url(self):
        return reverse("loja:produto", args=[self.slug])

    @property
    def tem_medidas(self):
        return all([self.peso_g, self.altura_cm, self.largura_cm, self.comprimento_cm])

    @property
    def foto_principal(self):
        return self.fotos.first()

    def outras_cores(self):
        """As outras cores do mesmo modelo que estão à venda (cada cor tem o próprio estoque)."""
        if not self.modelo:
            return Produto.objects.none()
        return Produto.objects.filter(ativo=True, modelo=self.modelo).exclude(pk=self.pk).order_by("cor", "nome")


class Aviso(models.Model):
    """Faixa de aviso abaixo do cabeçalho (promoção, prazo, recado). A dona muda o texto no painel, sem programação."""
    texto = models.CharField(max_length=160)
    ativo = models.BooleanField(default=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "aviso da faixa"
        verbose_name_plural = "avisos da faixa"
        ordering = ["-atualizado_em", "-id"]

    def __str__(self):
        return self.texto

    @classmethod
    def atual(cls):
        return cls.objects.filter(ativo=True).first()


class FotoProduto(models.Model):
    produto = models.ForeignKey(Produto, related_name="fotos", on_delete=models.CASCADE)
    imagem = models.ImageField(upload_to="produtos/")
    texto_alternativo = models.CharField(max_length=200)
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "id"]

    def save(self, *args, **kwargs):
        from .services.fotos import otimizar

        otimizar(self)
        super().save(*args, **kwargs)


class EstoquePorTamanho(models.Model):
    produto = models.ForeignKey(Produto, related_name="estoques", on_delete=models.CASCADE)
    tamanho = models.CharField(max_length=40, blank=True)  # vazio = tamanho único
    quantidade = models.PositiveIntegerField(default=0)
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(fields=["produto", "tamanho"], name="estoque_unico_por_tamanho"),
            models.CheckConstraint(condition=models.Q(quantidade__gte=0), name="estoque_nunca_negativo"),
        ]

    def __str__(self):
        return f"{self.produto} – {self.tamanho or 'único'}: {self.quantidade}"

    @property
    def esgotado(self):
        return self.quantidade == 0


class Cliente(models.Model):
    nome = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    telefone = models.CharField(max_length=20, validators=[RegexValidator(r"^\d{10,11}$", "Telefone com DDD, só números.")])
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nome} <{self.email}>"


class Pedido(models.Model):
    class Status(models.TextChoices):
        AGUARDANDO = "aguardando", "Aguardando"
        PAGO = "pago", "Pago"
        ENVIADO = "enviado", "Enviado"
        ENTREGUE = "entregue", "Entregue"
        CANCELADO = "cancelado", "Cancelado"

    class Entrega(models.TextChoices):
        ENVIO = "envio", "Envio"
        MOTOBOY = "motoboy", "Motoboy"
        RETIRADA = "retirada", "Retirada"

    token = models.CharField(max_length=32, unique=True, default=novo_token, editable=False)
    cliente = models.ForeignKey(Cliente, related_name="pedidos", on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.AGUARDANDO, db_index=True)
    forma_entrega = models.CharField(max_length=10, choices=Entrega.choices)
    cep = models.CharField(max_length=8, blank=True)
    rua = models.CharField(max_length=160, blank=True)
    numero = models.CharField(max_length=20, blank=True)
    complemento = models.CharField(max_length=100, blank=True)
    bairro = models.CharField(max_length=100, blank=True)
    cidade = models.CharField(max_length=100, blank=True)
    uf = models.CharField(max_length=2, blank=True)
    frete_servico = models.CharField(max_length=100, blank=True)
    itens_centavos = models.PositiveIntegerField()
    frete_centavos = models.PositiveIntegerField(default=0)
    desconto_centavos = models.PositiveIntegerField(default=0)
    total_centavos = models.PositiveIntegerField()
    forma_pagamento = models.CharField(max_length=10, blank=True)
    pagamento_id = models.CharField(max_length=40, blank=True)
    reserva_ate = models.DateTimeField()
    codigo_rastreio = models.CharField(max_length=40, blank=True)
    lembrete_enviado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    pago_em = models.DateTimeField(null=True, blank=True)
    enviado_em = models.DateTimeField(null=True, blank=True)
    entregue_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em", "-id"]

    def __str__(self):
        return f"Pedido #{self.pk} ({self.get_status_display()})"

    def get_absolute_url(self):
        return reverse("loja:pedido", args=[self.token])


class ItemDoPedido(models.Model):
    pedido = models.ForeignKey(Pedido, related_name="itens", on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, null=True, on_delete=models.SET_NULL)
    nome_produto = models.CharField(max_length=160)  # cópia na hora da compra
    tamanho = models.CharField(max_length=40, blank=True)
    quantidade = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    preco_unitario_centavos = models.PositiveIntegerField()  # cópia na hora da compra

    @property
    def subtotal_centavos(self):
        return self.quantidade * self.preco_unitario_centavos
