"""TechFix: sistema de gestão para assistência técnica."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, abort, g, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db, utils


NO_SERVIDOR = bool(os.environ.get("RENDER"))


def _chave_secreta(pasta):
    """Usa SECRET_KEY do ambiente ou gera uma e guarda em instance/."""
    if utils.ambiente("SECRET_KEY"):
        return utils.ambiente("SECRET_KEY")
    if NO_SERVIDOR:
        # No servidor a chave precisa vir do ambiente; um arquivo local se perderia
        raise RuntimeError("Defina a variável de ambiente SECRET_KEY (ou SECRETKEY).")
    arquivo = Path(pasta) / "secret_key"
    if not arquivo.exists():
        arquivo.write_text(secrets.token_hex(32))
        os.chmod(arquivo, 0o600)  # só o dono do arquivo pode ler
    return arquivo.read_text()


# Regras de segurança do navegador: só carrega scripts e estilos do próprio site,
# não deixa outros sites abrirem o TechFix dentro de um iframe, etc.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",  # as barras dos gráficos usam style="width: ..."
    "img-src 'self' data:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=_chave_secreta(app.instance_path),
        DATABASE=os.path.join(app.instance_path, "techfix.sqlite"),
        DATABASE_URL=utils.ambiente("DATABASE_URL") or None,
        SESSION_COOKIE_HTTPONLY=True,  # JavaScript não lê o cookie de sessão
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=NO_SERVIDOR,  # cookie só trafega por HTTPS
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),  # login expira após 8 horas
        MAX_CONTENT_LENGTH=1024 * 1024,  # recusa envios maiores que 1 MB
    )
    if NO_SERVIDOR:
        # O Render fica na frente do app; assim o IP real do visitante é usado
        # no limite de tentativas de login.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    if config:
        app.config.update(config)

    db.init_app(app)

    @app.before_request
    def proteger_csrf():
        if request.method == "POST":
            token = session.get("csrf_token")
            enviado = request.form.get("csrf_token", "")
            if not token or not secrets.compare_digest(token.encode(), enviado.encode()):
                abort(400, "Formulário expirado. Volte, recarregue a página e tente de novo.")

    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return session["csrf_token"]

    @app.after_request
    def cabecalhos_de_seguranca(resposta):
        resposta.headers["Content-Security-Policy"] = CSP
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["X-Frame-Options"] = "DENY"
        resposta.headers["Referrer-Policy"] = "same-origin"
        resposta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if NO_SERVIDOR:
            resposta.headers["Strict-Transport-Security"] = "max-age=31536000"
        if g.get("usuario"):
            # Depois de sair, o botão "voltar" não mostra dados guardados no navegador
            resposta.headers["Cache-Control"] = "no-store"
        return resposta

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.filters["moeda"] = utils.moeda
    app.jinja_env.filters["data"] = utils.data_br

    from . import auth, clientes, ordens, painel, produtos

    for modulo in (auth, painel, clientes, produtos, ordens):
        app.register_blueprint(modulo.bp)

    return app
