"""Configuração do StoreHub (MVP da loja da Alure).

Tudo o que muda entre ambientes vem de variáveis de ambiente (veja .env.exemplo). Sem nenhuma variável, o projeto
roda em modo de desenvolvimento com SQLite.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(nome, padrao=""):
    return os.environ.get(nome, padrao)


def env_bool(nome, padrao=False):
    return env(nome, "1" if padrao else "0").lower() in ("1", "true", "sim", "yes")


DEBUG = env_bool("DEBUG", True)
SECRET_KEY = env("SECRET_KEY") or ("dev-inseguro-apenas-local" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("Defina SECRET_KEY em produção.")
ALLOWED_HOSTS = [h.strip() for h in env("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "loja",
    "painel",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "storehub.middleware.PoliticaDeConteudo",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "storehub.urls"
WSGI_APPLICATION = "storehub.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "loja.contexto.loja",
            ],
        },
    },
]

# Banco: SQLite no desenvolvimento e nos testes; MySQL 8 em produção (DB_ENGINE=mysql).
if env("DB_ENGINE") == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

# Senhas: Argon2id primeiro (RNF01). Os outros só existem para refazer hashes antigos no próximo login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 3600  # link de recuperação vale 1 hora

LOGIN_URL = "painel:entrar"
LOGIN_REDIRECT_URL = "painel:pedidos"

# Sessão e cookies (RNF01 e RNF02)
SESSION_COOKIE_AGE = 2 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Alure <loja@exemplo.com>")

# Dados da loja e regras de negócio
LOJA = {
    "nome": env("LOJA_NOME", "Alure"),
    "email_dona": env("LOJA_EMAIL_DONA", "dona@exemplo.com"),
    "whatsapp": env("LOJA_WHATSAPP", "5511900000000"),
    "reserva_horas": int(env("LOJA_RESERVA_HORAS", "12")),
    "lembrete_horas": int(env("LOJA_LEMBRETE_HORAS", "2")),
    "cep_origem": env("LOJA_CEP_ORIGEM", "03310000"),
    "lat": float(env("LOJA_LAT", "-23.5428")),
    "lng": float(env("LOJA_LNG", "-46.5770")),
}
# Motoboy: preço por km em faixas (a partir de X km, R$ Y por km), valor mínimo, fator de rota e CEPs atendidos
MOTOBOY = {
    "minimo_centavos": 1000,
    "faixas": [(0, 300), (5, 250), (7, 200)],
    "fator_rota": 1.3,
    "ceps": [("01000000", "05999999"), ("08000000", "08499999")],
}

# Integrações (as chaves nunca ficam no código)
MERCADOPAGO_ACCESS_TOKEN = env("MERCADOPAGO_ACCESS_TOKEN")
MERCADOPAGO_WEBHOOK_SECRET = env("MERCADOPAGO_WEBHOOK_SECRET")
MELHOR_ENVIO_TOKEN = env("MELHOR_ENVIO_TOKEN")
MELHOR_ENVIO_URL = env("MELHOR_ENVIO_URL", "https://melhorenvio.com.br/api/v2/me/shipment/calculate")
SITE_URL = env("SITE_URL", "http://localhost:8000")

# Implementações trocáveis (padrão Strategy): nos testes entram versões falsas
PAGAMENTO_GATEWAY = env("PAGAMENTO_GATEWAY", "loja.services.pagamento.MercadoPagoGateway")
FRETE_ESTRATEGIAS = [
    "loja.services.frete.MelhorEnvio",
    "loja.services.frete.Motoboy",
    "loja.services.frete.Retirada",
]
DISTANCIA_PROVEDOR = env("DISTANCIA_PROVEDOR", "loja.services.frete.DistanciaAwesomeAPI")
HTTP_TIMEOUT = float(env("HTTP_TIMEOUT", "5"))

# Login: bloqueio depois de 5 erros em 15 minutos (RNF01)
LOGIN_MAX_TENTATIVAS = 5
LOGIN_JANELA_SEGUNDOS = 15 * 60

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
