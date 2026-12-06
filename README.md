# StoreHub · MVP da loja Alure

[![CI](https://github.com/Leonardo-Lucas-DEVOPS/storehub-mvp/actions/workflows/ci.yml/badge.svg)](https://github.com/Leonardo-Lucas-DEVOPS/storehub-mvp/actions/workflows/ci.yml)
[![Monitoramento](https://github.com/Leonardo-Lucas-DEVOPS/storehub-mvp/actions/workflows/monitoramento.yml/badge.svg)](https://github.com/Leonardo-Lucas-DEVOPS/storehub-mvp/actions/workflows/monitoramento.yml)

Loja online simples para uma microempreendedora de moda feminina vender sozinha, a qualquer hora, sem depender do atendimento por mensagem.
A cliente escolhe a peça e o tamanho, calcula o frete pelo CEP e paga por Pix ou cartão no Mercado Pago. O pedido chega pago ao painel
da dona, com a baixa automática do estoque.

Projeto da disciplina **Projeto de Software** (Análise e Desenvolvimento de Sistemas), ligado ao **ODS 8, meta 8.3**: apoiar o
crescimento das micro e pequenas empresas, inclusive com acesso a serviços financeiros.

> O piloto que validou o fluxo com a parceira foi construído em PHP. Este repositório é o MVP formal, em Python e Django, com o
> mesmo desenho, os mesmos dados e as mesmas integrações.

## O que o MVP faz

| Requisito | Onde está |
|---|---|
| RF01 · cadastro de produto com fotos (convertidas para WebP) e estoque por tamanho | `loja/admin.py`, `loja/services/fotos.py` |
| RF02 · vitrine e página do produto com o tamanho esgotado por texto, símbolo e cor | `loja/views.py`, `loja/templates/loja/produto.html` |
| RF03 · frete pelo CEP: Melhor Envio, motoboy por distância e retirada (padrão Strategy) | `loja/services/frete.py` |
| RF04 · pedido com reserva do estoque na mesma transação e total recalculado no servidor | `loja/services/pedidos.py`, `loja/services/estoque.py` |
| RF05 · cobrança no Mercado Pago e confirmação pelo aviso (webhook) com assinatura conferida | `loja/services/pagamento.py`, `loja/views.py` |
| RF06 · painel da dona com login, filtro por situação e "marcar como enviado" | `painel/` |
| RF07 · lembrete de pagamento pendente e devolução das reservas vencidas (rotina agendada) | `loja/management/commands/rotina.py` |

## Arquitetura

Monólito em camadas no padrão MVT do Django, com uma camada de serviços:

```
Templates e Views  →  Serviços (catálogo, estoque, frete, pedido, pagamento, avisos)  →  Model (ORM)  →  MySQL
                                   ↘ Integrações: Mercado Pago, Melhor Envio, AwesomeAPI (CEP)
```

As integrações ficam atrás de interfaces (padrão Strategy). Nos testes, elas são trocadas por versões falsas (`tests/fakes.py`):
os testes rodam sem internet e sem movimentar dinheiro.

## Segurança (OWASP Top 10)

- Senhas com Argon2id; bloqueio de 15 minutos depois de 5 senhas erradas; mensagem de erro genérica.
- Consultas só pelo ORM, que usa parâmetros; validação no servidor com formulários do Django.
- Escape automático nos templates, CSP só com scripts do próprio site, cookies `HttpOnly` e `SameSite`, CSRF em todo POST.
- Aviso de pagamento aceito só com assinatura HMAC válida, e o pagamento é sempre conferido na API antes de mudar o pedido.
- Chaves e senhas só em variáveis de ambiente (veja `.env.exemplo`); `manage.py check --deploy` sem avisos no CI.

## Como rodar

```bash
python -m venv .venv
.venv/Scripts/activate        # no Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py demo          # três peças fictícias para testar
python manage.py createsuperuser
python manage.py runserver
```

Loja em `http://localhost:8000`, painel em `/painel/` e cadastro de produtos em `/admin/`.

Em produção, use `requirements-prod.txt` (MySQL e Gunicorn), preencha o `.env` e agende `python manage.py rotina` a cada 5 minutos.

## No ar e monitoramento

- Plataforma: https://storehub.com.br/
- Loja da parceira: https://usealureoficial.com.br/

O workflow [Monitoramento dos sites](.github/workflows/monitoramento.yml) confere os dois endereços a cada 15 minutos: HTTP
200 com o conteúdo certo, tempo de resposta e dias até o certificado SSL vencer. Cada execução fica verde com os dois sites UP e registra no log a
situação de cada um (código HTTP, tempo e dias do SSL); uma queda deixa a execução vermelha e o GitHub avisa por e-mail.

## Testes e integração contínua

```bash
python -m pytest
```

Há testes unitários (frete, estoque e assinatura do aviso) e de integração (checkout, pagamento, painel, rotina e segurança),
com relatório de cobertura. O GitHub Actions (`.github/workflows/ci.yml`) roda em todo push e pull request para a `main`: verifica
o projeto e as migrações, faz a checagem de segurança de produção e roda os testes, exigindo pelo menos 85% de cobertura.
