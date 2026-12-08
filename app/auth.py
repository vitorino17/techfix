"""Login, perfis de acesso, usuários e troca de senha."""
import functools
import hashlib
from datetime import datetime, timedelta, timezone

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .utils import erro_senha

bp = Blueprint("auth", __name__)

PAPEIS = {"tecnico": "Técnico", "admin": "Administrador"}

# Limite de tentativas de login erradas dentro da janela de tempo
MAX_FALHAS_EMAIL = 5
MAX_FALHAS_IP = 20
JANELA = timedelta(minutes=15)

# Usado quando o e-mail não existe: a verificação leva o mesmo tempo,
# assim ninguém descobre quais e-mails estão cadastrados pelo tempo de resposta.
_HASH_FALSO = generate_password_hash("e-mail-que-nao-existe")


def _agora(menos=timedelta(0)):
    return (datetime.now(timezone.utc) - menos).strftime("%Y-%m-%d %H:%M:%S")


def _marca_senha(senha_hash):
    """Identifica a senha atual sem expor o hash. Mudou a senha, as outras sessões caem."""
    return hashlib.sha256(senha_hash.encode()).hexdigest()[:16]


def _entrar(usuario):
    session.clear()  # nova sessão a cada login (evita fixação de sessão)
    session.permanent = True  # expira em PERMANENT_SESSION_LIFETIME
    session["usuario_id"] = usuario["id"]
    session["marca"] = _marca_senha(usuario["senha_hash"])


@bp.before_app_request
def carregar_usuario():
    g.usuario = None
    usuario_id = session.get("usuario_id")
    if not usuario_id:
        return
    usuario = get_db().execute(
        "SELECT id, nome, email, papel, senha_hash FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    # Usuário excluído ou senha trocada em outro lugar: encerra esta sessão
    if usuario is None or session.get("marca") != _marca_senha(usuario["senha_hash"]):
        session.clear()
        return
    g.usuario = usuario


def login_obrigatorio(view):
    @functools.wraps(view)
    def protegida(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return protegida


def admin_obrigatorio(view):
    @functools.wraps(view)
    def protegida(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        if g.usuario["papel"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return protegida


def _bloqueado(db, email, ip):
    desde = _agora(JANELA)
    sql = "SELECT COUNT(*) AS n FROM tentativas_login WHERE {} = ? AND criado_em > ?"
    por_email = db.execute(sql.format("email"), (email, desde)).fetchone()["n"]
    por_ip = db.execute(sql.format("ip"), (ip, desde)).fetchone()["n"]
    return por_email >= MAX_FALHAS_EMAIL or por_ip >= MAX_FALHAS_IP


def _registrar_falha(db, email, ip):
    db.execute("DELETE FROM tentativas_login WHERE criado_em < ?", (_agora(timedelta(days=1)),))
    db.execute(
        "INSERT INTO tentativas_login (email, ip, criado_em) VALUES (?, ?, ?)",
        (email, ip[:45], _agora()),
    )
    db.commit()


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.usuario:
        return redirect(url_for("painel.inicio"))
    if request.method == "POST":
        db = get_db()
        email = request.form.get("email", "").strip().lower()[:190]
        senha = request.form.get("senha", "")[:128]
        ip = request.remote_addr or "desconhecido"
        if _bloqueado(db, email, ip):
            flash("Muitas tentativas erradas. Espere 15 minutos e tente de novo.", "erro")
            return render_template("login.html"), 429
        usuario = db.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        senha_ok = check_password_hash(usuario["senha_hash"] if usuario else _HASH_FALSO, senha)
        if usuario and senha_ok:
            db.execute("DELETE FROM tentativas_login WHERE email = ?", (email,))
            db.commit()
            _entrar(usuario)
            return redirect(url_for("painel.inicio"))
        _registrar_falha(db, email, ip)
        flash("E-mail ou senha incorretos.", "erro")
    return render_template("login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/senha", methods=("GET", "POST"))
@login_obrigatorio
def senha():
    if request.method == "POST":
        db = get_db()
        atual = request.form.get("atual", "")[:128]
        nova = request.form.get("nova", "")
        confirmacao = request.form.get("confirmacao", "")
        if not check_password_hash(g.usuario["senha_hash"], atual):
            flash("A senha atual está incorreta.", "erro")
        elif nova != confirmacao:
            flash("A confirmação não confere com a nova senha.", "erro")
        elif erro_senha(nova):
            flash(erro_senha(nova), "erro")
        elif nova == atual:
            flash("A nova senha precisa ser diferente da atual.", "erro")
        else:
            novo_hash = generate_password_hash(nova)
            db.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (novo_hash, g.usuario["id"]))
            db.commit()
            session["marca"] = _marca_senha(novo_hash)  # mantém só esta sessão
            flash("Senha alterada. Outras sessões abertas foram encerradas.", "ok")
            return redirect(url_for("painel.inicio"))
    return render_template("senha.html")


@bp.route("/usuarios", methods=("GET", "POST"))
@admin_obrigatorio
def usuarios():
    db = get_db()
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()[:120]
        email = request.form.get("email", "").strip().lower()[:190]
        senha_nova = request.form.get("senha", "")
        papel = request.form.get("papel", "")
        if not nome or "@" not in email:
            flash("Informe nome e um e-mail válido.", "erro")
        elif papel not in PAPEIS:
            flash("Escolha um perfil.", "erro")
        elif erro_senha(senha_nova):
            flash(erro_senha(senha_nova), "erro")
        else:
            try:
                db.execute(
                    "INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?, ?, ?, ?)",
                    (nome, email, generate_password_hash(senha_nova), papel),
                )
                db.commit()
            except db.IntegrityError:
                db.rollback()
                flash("Esse e-mail já está cadastrado.", "erro")
            else:
                flash("Usuário criado. Passe a senha para a pessoa por um canal seguro.", "ok")
                return redirect(url_for("auth.usuarios"))
    lista = db.execute("SELECT id, nome, email, papel FROM usuarios ORDER BY nome").fetchall()
    return render_template("usuarios.html", usuarios=lista, papeis=PAPEIS)


@bp.route("/usuarios/<int:id>/excluir", methods=("POST",))
@admin_obrigatorio
def excluir_usuario(id):
    if id == g.usuario["id"]:
        flash("Você não pode excluir a própria conta.", "erro")
    else:
        db = get_db()
        db.execute("DELETE FROM usuarios WHERE id = ?", (id,))
        db.commit()
        flash("Usuário excluído.", "ok")
    return redirect(url_for("auth.usuarios"))
