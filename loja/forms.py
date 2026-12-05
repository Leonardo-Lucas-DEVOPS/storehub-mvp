import re

from django import forms

from .services.frete import CepInvalido, normalizar_cep

UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()


class CepForm(forms.Form):
    cep = forms.CharField(label="CEP", max_length=9, widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "postal-code"}))

    def clean_cep(self):
        try:
            return normalizar_cep(self.cleaned_data["cep"])
        except CepInvalido as erro:
            raise forms.ValidationError(str(erro))


class CheckoutForm(CepForm):
    entrega = forms.ChoiceField(label="Forma de entrega", choices=[("envio", "Envio"), ("motoboy", "Motoboy"), ("retirada", "Retirada")],
                                error_messages={"required": "Escolha uma forma de entrega."})
    nome = forms.CharField(label="Nome", max_length=120, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    email = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs={"autocomplete": "email"}),
                             error_messages={"invalid": "E-mail inválido: confira se tem @ e o domínio."})
    telefone = forms.CharField(label="Telefone (WhatsApp)", max_length=20, widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "tel"}))
    rua = forms.CharField(label="Rua", max_length=160, required=False)
    numero = forms.CharField(label="Número", max_length=20, required=False)
    complemento = forms.CharField(label="Complemento", max_length=100, required=False)
    bairro = forms.CharField(label="Bairro", max_length=100, required=False)
    cidade = forms.CharField(label="Cidade", max_length=100, required=False)
    uf = forms.ChoiceField(label="Estado", choices=[("", "—")] + [(u, u) for u in UFS], required=False)

    def clean_telefone(self):
        digitos = re.sub(r"\D", "", self.cleaned_data["telefone"])
        if len(digitos) not in (10, 11):
            raise forms.ValidationError("Telefone incompleto: digite o DDD e o número.")
        return digitos

    def clean(self):
        dados = super().clean()
        if dados.get("entrega") in ("envio", "motoboy"):
            for campo in ("rua", "numero", "bairro", "cidade", "uf"):
                if not dados.get(campo):
                    self.add_error(campo, "Preencha este campo para a entrega.")
        return dados

    def endereco(self):
        d = self.cleaned_data
        if d["entrega"] == "retirada":
            return {}
        return {k: d.get(k, "") for k in ("cep", "rua", "numero", "complemento", "bairro", "cidade", "uf")}
