"""Painel da dona (RF06): entrar com limite de tentativas, lista de pedidos com filtro e detalhe do pedido."""
from django.conf import settings
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from loja.models import Pedido
from loja.services import pedidos as servico

e_dona = user_passes_test(lambda u: u.is_active and u.is_staff, login_url="painel:entrar")


def _ip(request):
    return request.META.get("REMOTE_ADDR", "")


def _chaves(request, usuario):
    return [f"login-falhas:ip:{_ip(request)}", f"login-falhas:usuario:{(usuario or '').lower()}"]


class FormularioEntrar(AuthenticationForm):
    error_messages = {
        "invalid_login": "E-mail ou senha incorretos.",
        "inactive": "E-mail ou senha incorretos.",
    }


class Entrar(auth_views.LoginView):
    """Bloqueia por 15 minutos depois de 5 senhas erradas para a mesma conta ou o mesmo IP (RNF01)."""
    template_name = "painel/entrar.html"
    authentication_form = FormularioEntrar
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        chaves = _chaves(request, request.POST.get("username"))
        if max(cache.get(c, 0) for c in chaves) >= settings.LOGIN_MAX_TENTATIVAS:
            form = self.get_form()
            form.errors.clear()
            form.add_error(None, "Muitas tentativas. Tente de novo em 15 minutos.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        for chave in _chaves(self.request, self.request.POST.get("username")):
            cache.set(chave, cache.get(chave, 0) + 1, settings.LOGIN_JANELA_SEGUNDOS)
        return super().form_invalid(form)

    def form_valid(self, form):
        for chave in _chaves(self.request, self.request.POST.get("username")):
            cache.delete(chave)
        return super().form_valid(form)


@e_dona
def lista(request):
    status = request.GET.get("status", "")
    consulta = Pedido.objects.select_related("cliente").prefetch_related("itens")
    if status in Pedido.Status.values:
        consulta = consulta.filter(status=status)
    novos_pagos = Pedido.objects.filter(status=Pedido.Status.PAGO).order_by("-pago_em")[:1]
    return render(request, "painel/pedidos.html", {
        "pedidos": consulta, "status": status, "filtros": Pedido.Status.choices, "novo_pago": novos_pagos.first()})


@e_dona
def detalhe(request, pk):
    pedido = get_object_or_404(Pedido.objects.select_related("cliente").prefetch_related("itens"), pk=pk)
    return render(request, "painel/pedido.html", {"pedido": pedido})


@e_dona
@require_POST
def marcar_enviado(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    servico.marcar_enviado(pedido, request.POST.get("codigo_rastreio", "")[:40])
    return redirect("painel:detalhe", pk=pk)
