"""Telas da cliente: vitrine, produto, checkout e pedido, e o aviso de pagamento (webhook)."""
import json
import logging

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .forms import CepForm, CheckoutForm
from .models import EstoquePorTamanho, Pedido, Produto
from .services import frete, pagamento, pedidos
from .services.estoque import EstoqueInsuficiente

log = logging.getLogger(__name__)
CARRINHO = "carrinho"
FRETE = "frete"


def vitrine(request):
    produtos = Produto.objects.filter(ativo=True).prefetch_related("fotos", "estoques")
    return render(request, "loja/vitrine.html", {"produtos": produtos})


def produto(request, slug):
    item = get_object_or_404(Produto.objects.prefetch_related("fotos", "estoques"), slug=slug, ativo=True)
    erro = ""
    if request.method == "POST":
        tamanho = request.POST.get("tamanho", "")
        disponivel = EstoquePorTamanho.objects.filter(produto=item, tamanho=tamanho, quantidade__gt=0).exists()
        if disponivel:
            carrinho = [c for c in request.session.get(CARRINHO, []) if not (c["produto_id"] == item.pk and c["tamanho"] == tamanho)]
            carrinho.append({"produto_id": item.pk, "tamanho": tamanho, "quantidade": 1})
            request.session[CARRINHO] = carrinho
            request.session.pop(FRETE, None)
            return redirect("loja:checkout")
        erro = "Escolha um tamanho disponível para comprar."
    return render(request, "loja/produto.html", {"produto": item, "erro": erro}, status=400 if erro else 200)


def _opcoes_da_sessao(request):
    dados = request.session.get(FRETE)
    if not dados:
        return None, []
    return dados["cep"], [frete.OpcaoFrete(**o) for o in dados["opcoes"]]


def checkout(request):
    itens = pedidos.montar_itens(request.session.get(CARRINHO, []))
    if not itens:
        messages.info(request, "Seu carrinho está vazio.")
        return redirect("loja:vitrine")
    cep_salvo, opcoes = _opcoes_da_sessao(request)
    form = CheckoutForm(initial={"cep": cep_salvo or ""})
    aviso_frete = ""

    if request.method == "POST":
        acao = request.POST.get("acao")
        if acao == "calcular":
            form = CheckoutForm(request.POST)  # mantém o que a cliente já digitou
            cep_form = CepForm(request.POST)
            if cep_form.is_valid():
                opcoes = frete.cotar(cep_form.cleaned_data["cep"], itens)
                request.session[FRETE] = {"cep": cep_form.cleaned_data["cep"], "opcoes": [o.__dict__ for o in opcoes]}
                aviso_frete = "Frete calculado." if opcoes else "Não encontramos entrega para esse CEP."
                form.errors.clear()
            else:
                opcoes = []
                form.errors.clear()
                form.add_error("cep", cep_form.errors["cep"][0])
        elif acao == "confirmar":
            form = CheckoutForm(request.POST)
            if form.is_valid():
                cep = form.cleaned_data["cep"]
                # o frete é recalculado no servidor: o preço que vem do navegador não é usado
                opcoes = frete.cotar(cep, itens)
                escolhida = next((o for o in opcoes if o.codigo == form.cleaned_data["entrega"]), None)
                if escolhida is None:
                    form.add_error("entrega", "Essa entrega não está disponível para o CEP informado.")
                else:
                    try:
                        pedido = pedidos.criar_pedido(itens, form.cleaned_data, escolhida, form.endereco())
                    except EstoqueInsuficiente as falta:
                        messages.error(request, f"{falta.produto} no tamanho {falta.tamanho or 'único'} acabou de esgotar.")
                        request.session[CARRINHO] = []
                        return redirect(falta.produto.get_absolute_url())
                    request.session[CARRINHO] = []
                    request.session.pop(FRETE, None)
                    try:
                        cobranca = pagamento.gateway().criar_cobranca(pedido)
                    except Exception:  # a loja não para: o pedido fica salvo e a cliente combina pelo WhatsApp
                        log.exception("Falha ao criar a cobrança do pedido %s", pedido.pk)
                        messages.warning(request, "O pagamento online está indisponível agora. Seu pedido foi salvo: "
                                                  "combine o pagamento pelo WhatsApp ou tente de novo mais tarde.")
                        return redirect(pedido)
                    return redirect(cobranca.url)

    contexto = {"itens": itens, "form": form, "opcoes": opcoes, "aviso_frete": aviso_frete,
                "total_itens": pedidos.total_itens(itens)}
    return render(request, "loja/checkout.html", contexto)


def pedido(request, token):
    item = get_object_or_404(Pedido.objects.select_related("cliente").prefetch_related("itens"), token=token)
    return render(request, "loja/pedido.html", {"pedido": item})


@csrf_exempt
@require_POST
def aviso_pagamento(request):
    """Webhook do Mercado Pago. Só aceita aviso com assinatura válida e sempre confere o pagamento na API."""
    data_id = request.GET.get("data.id") or request.GET.get("id")
    if not data_id:
        try:
            data_id = str(json.loads(request.body or b"{}").get("data", {}).get("id", ""))
        except (ValueError, AttributeError):
            data_id = ""
    if not data_id:
        raise Http404
    if not pagamento.assinatura_valida(request.headers.get("x-signature", ""), request.headers.get("x-request-id", ""), data_id):
        return HttpResponseForbidden("assinatura inválida")
    pedidos.confirmar_pagamento(data_id)
    return HttpResponse("ok")


def pagamento_demo(request, token):
    """Tela de pagamento simulado, usada só nos testes de usabilidade (dados fictícios, nenhum dinheiro é cobrado)."""
    if not (pagamento.em_demonstracao() and settings.DEBUG):  # nunca em produção, mesmo configurado por engano
        raise Http404
    item = get_object_or_404(Pedido.objects.select_related("cliente").prefetch_related("itens"), token=token)
    if request.method == "POST" and item.status == Pedido.Status.AGUARDANDO:
        pedidos.confirmar_pagamento(pagamento.GatewayDemonstracao.PREFIXO + item.token)
        messages.success(request, "Pagamento aprovado (simulado). Obrigada pela compra!")
        return redirect(item)
    return render(request, "loja/pagamento_demo.html", {"pedido": item})
