"""Acesso ao banco: SQLite no computador, MySQL na nuvem (quando há DATABASE_URL).

O SQL do projeto é escrito com '?' e convertido para '%s' no MySQL.
"""
import os
import secrets
import sqlite3
import ssl
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlsplit

import click
from flask import current_app, g
from werkzeug.security import check_password_hash, generate_password_hash

from .utils import erro_senha


class Banco:
    def __init__(self, config):
        url = config.get("DATABASE_URL")
        self.mysql = bool(url)
        if self.mysql:
            import pymysql
            import pymysql.cursors

            partes = urlsplit(url)
            if not partes.scheme.startswith("mysql"):
                raise RuntimeError("DATABASE_URL deve começar com mysql://")
            local = partes.hostname in ("localhost", "127.0.0.1")
            self.conexao = pymysql.connect(
                host=partes.hostname,
                port=partes.port or 3306,
                user=unquote(partes.username or ""),
                password=unquote(partes.password or ""),
                database=partes.path.lstrip("/"),
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                init_command="SET time_zone = '+00:00'",
                # Serviços na nuvem exigem conexão criptografada
                ssl=None if local else ssl.create_default_context(),
            )
            self.IntegrityError = pymysql.err.IntegrityError
        else:
            self.conexao = sqlite3.connect(config["DATABASE"])
            self.conexao.row_factory = sqlite3.Row
            self.conexao.execute("PRAGMA foreign_keys = ON")
            self.IntegrityError = sqlite3.IntegrityError

    def execute(self, sql, parametros=()):
        if self.mysql:
            cursor = self.conexao.cursor()
            cursor.execute(sql.replace("?", "%s"), tuple(parametros))
            return cursor
        return self.conexao.execute(sql, tuple(parametros))

    def commit(self):
        self.conexao.commit()

    def rollback(self):
        self.conexao.rollback()

    def close(self):
        self.conexao.close()


def get_db():
    if "db" not in g:
        g.db = Banco(current_app.config)
    return g.db


def close_db(erro=None):
    banco = g.pop("db", None)
    if banco is not None:
        banco.close()


def init_db():
    db = get_db()
    arquivo = "schema_mysql.sql" if db.mysql else "schema.sql"
    with current_app.open_resource(arquivo) as f:
        comandos = f.read().decode("utf-8").split(";")
    for comando in comandos:
        if comando.strip():
            db.execute(comando)
    db.commit()
    migrar(db)


def migrar(db):
    """Atualiza bancos criados por versões antigas (sem a coluna 'papel')."""
    try:
        db.execute("SELECT papel FROM usuarios LIMIT 1").fetchall()
    except Exception:
        db.rollback()
        tipo = "VARCHAR(20)" if db.mysql else "TEXT"
        db.execute(f"ALTER TABLE usuarios ADD COLUMN papel {tipo} NOT NULL DEFAULT 'tecnico'")
        db.commit()
    # Versões antigas criavam um login de demonstração com senha publicada no README.
    # Se ele ainda usa essa senha, é removido: qualquer pessoa conseguiria entrar.
    demo = db.execute(
        "SELECT id, senha_hash FROM usuarios WHERE email = ?", ("demo@techfix.com",)
    ).fetchone()
    if demo and check_password_hash(demo["senha_hash"], "demo1234"):
        db.execute("DELETE FROM usuarios WHERE id = ?", (demo["id"],))
        db.commit()


def criar_admin(nome, email, senha, conferir_senha=True):
    """Cria um usuário administrador. Levanta ValueError se algo estiver errado."""
    email = email.strip().lower()
    if not nome.strip() or "@" not in email:
        raise ValueError("Informe nome e um e-mail válido.")
    if conferir_senha and erro_senha(senha):
        raise ValueError(erro_senha(senha))
    db = get_db()
    try:
        db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?, ?, ?, 'admin')",
            (nome.strip()[:120], email[:190], generate_password_hash(senha)),
        )
        db.commit()
    except db.IntegrityError:
        db.rollback()
        raise ValueError("Esse e-mail já está cadastrado.")


def existe_admin():
    return bool(get_db().execute("SELECT id FROM usuarios WHERE papel = 'admin' LIMIT 1").fetchone())


def popular():
    """Insere dados fictícios para demonstração (só se não houver clientes).

    Não cria nenhum usuário: o acesso é feito pelo administrador (veja seed_command).
    """
    db = get_db()
    if db.execute("SELECT id FROM clientes LIMIT 1").fetchone():
        return False

    def inserir(sql, linhas):
        return [db.execute(sql, linha).lastrowid for linha in linhas]

    c = inserir(
        "INSERT INTO clientes (nome, telefone, email) VALUES (?, ?, ?)",
        [
            ("Ana Exemplo", "(00) 90000-0001", "ana@example.com"),
            ("Bruno Teste", "(00) 90000-0002", "bruno@example.com"),
            ("Carla Modelo", "(00) 90000-0003", ""),
        ],
    )
    p = inserir(
        "INSERT INTO produtos (nome, preco, estoque, estoque_minimo) VALUES (?, ?, ?, ?)",
        [
            ("Tela de notebook 15,6\"", 45000, 4, 2),
            ("SSD 480 GB", 22000, 7, 3),
            ("Bateria de celular", 9000, 1, 3),
            ("Pasta térmica", 2500, 12, 4),
        ],
    )

    def dias_atras(dias):
        data = datetime.now(timezone.utc) - timedelta(days=dias)
        return data.strftime("%Y-%m-%d %H:%M:%S")

    o = inserir(
        "INSERT INTO ordens (cliente_id, equipamento, defeito, status, mao_de_obra, criado_em)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [
            (c[0], "Notebook", "Tela trincada", "Em andamento", 12000, dias_atras(2)),
            (c[1], "Celular", "Bateria descarrega rápido", "Entregue", 8000, dias_atras(0)),
            (c[2], "Computador", "Muito lento para ligar", "Aberta", 10000, dias_atras(0)),
            (c[0], "Computador", "Formatação", "Entregue", 15000, dias_atras(35)),
            (c[2], "Notebook", "Superaquecimento", "Entregue", 22000, dias_atras(65)),
            (c[1], "Impressora", "Não puxa papel", "Entregue", 9000, dias_atras(95)),
        ],
    )
    inserir(
        "INSERT INTO itens_ordem (ordem_id, produto_id, quantidade, preco_unitario)"
        " VALUES (?, ?, ?, ?)",
        [(o[0], p[0], 1, 45000), (o[1], p[2], 1, 9000)],
    )
    db.commit()
    return True


@click.command("seed")
def seed_command():
    """Cria os dados de demonstração e, se não houver, um administrador."""
    if popular():
        click.echo("Dados de demonstração criados.")
    else:
        click.echo("O banco já tem clientes; os dados de demonstração não foram alterados.")
    if existe_admin():
        return
    # Senha aleatória, mostrada uma única vez. Nunca uma senha fixa no código.
    senha = secrets.token_urlsafe(12)
    criar_admin("Administrador", "admin@techfix.local", senha, conferir_senha=False)
    click.echo("\nAdministrador criado (anote, a senha não será mostrada de novo):")
    click.echo("  E-mail: admin@techfix.local")
    click.echo(f"  Senha:  {senha}")
    click.echo("Troque a senha em 'Minha senha' depois de entrar.")


@click.command("criar-admin")
@click.option("--nome", prompt="Nome")
@click.option("--email", prompt="E-mail")
@click.password_option("--senha", prompt="Senha (mín. 10 caracteres, letras e números)")
def criar_admin_command(nome, email, senha):
    """Cria um administrador escolhendo e-mail e senha."""
    try:
        criar_admin(nome, email, senha)
    except ValueError as erro:
        raise click.ClickException(str(erro))
    click.echo("Administrador criado.")


def admin_do_ambiente():
    """No servidor, cria o administrador a partir de ADMIN_EMAIL e ADMIN_PASSWORD."""
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    senha = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not senha:
        return
    if get_db().execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone():
        return
    if erro_senha(senha):
        raise RuntimeError(f"ADMIN_PASSWORD fraca: {erro_senha(senha)}")
    criar_admin("Administrador", email, senha)


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(seed_command)
    app.cli.add_command(criar_admin_command)
    with app.app_context():
        init_db()
        admin_do_ambiente()
        if os.environ.get("SEED_DEMO") == "1":
            popular()
