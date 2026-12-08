import os

import pytest

from app import create_app
from werkzeug.security import generate_password_hash

from app.db import Banco, criar_admin, get_db, popular
from app.utils import erro_senha, moeda, para_centavos

ADMIN = {"email": "admin@example.com", "senha": "SenhaAdmin123"}
TECNICO = {"email": "tecnico@example.com", "senha": "SenhaTecnico123"}


@pytest.fixture
def app(tmp_path):
    # Por padrão usa SQLite. Para testar no MySQL, defina TEST_DATABASE_URL
    # apontando para um banco descartável cujo nome termine em "_test".
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        assert url.split("?")[0].endswith("_test"), "Os testes apagam as tabelas!"
        banco = Banco({"DATABASE_URL": url})
        tabelas = ("tentativas_login", "itens_ordem", "ordens", "produtos", "clientes", "usuarios")
        for tabela in tabelas:
            banco.execute(f"DROP TABLE IF EXISTS {tabela}")
        banco.commit()
        banco.close()
    app = create_app(
        {"TESTING": True, "DATABASE": str(tmp_path / "teste.sqlite"), "DATABASE_URL": url}
    )
    with app.app_context():
        popular()
        criar_admin("Admin Teste", ADMIN["email"], ADMIN["senha"])
        db = get_db()
        db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?, ?, ?, 'tecnico')",
            ("Técnico Teste", TECNICO["email"], generate_password_hash(TECNICO["senha"])),
        )
        db.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def post(client, url, **dados):
    with client.session_transaction() as sessao:
        sessao["csrf_token"] = "teste"
    return client.post(url, data={"csrf_token": "teste", **dados}, follow_redirects=True)


def entrar(client, quem=ADMIN):
    return post(client, "/login", email=quem["email"], senha=quem["senha"])


def valor(app, sql):
    with app.app_context():
        return list(dict(get_db().execute(sql).fetchone()).values())[0]


def test_exige_login(client):
    for url in ("/", "/clientes/", "/produtos/", "/ordens/", "/ordens/1", "/usuarios", "/senha"):
        assert "/login" in client.get(url).headers["Location"]


def test_nao_existe_usuario_demo_nem_cadastro_publico(app, client):
    assert valor(app, "SELECT COUNT(*) FROM usuarios WHERE email = 'demo@techfix.com'") == 0
    assert client.get("/registro").status_code == 404


def test_admin_cria_usuario_que_consegue_entrar(client):
    entrar(client)
    post(client, "/usuarios", nome="Novo", email="novo@example.com", senha="SenhaNova123", papel="tecnico")
    post(client, "/logout")
    resposta = post(client, "/login", email="novo@example.com", senha="SenhaNova123")
    assert "Olá, Novo" in resposta.get_data(as_text=True)


def test_tecnico_nao_gerencia_usuarios_nem_exclui(app, client):
    entrar(client, TECNICO)
    assert client.get("/usuarios").status_code == 403
    assert post(client, "/usuarios", nome="X", email="x@example.com", senha="SenhaNova123",
                papel="admin").status_code == 403
    assert post(client, "/clientes/3/excluir").status_code == 403
    assert valor(app, "SELECT COUNT(*) FROM usuarios") == 2


def test_senha_errada(client):
    resposta = post(client, "/login", email=ADMIN["email"], senha="errada")
    assert "incorretos" in resposta.get_data(as_text=True)


def test_bloqueia_apos_muitas_tentativas(client):
    for _ in range(5):
        post(client, "/login", email=ADMIN["email"], senha="errada")
    resposta = entrar(client)
    assert resposta.status_code == 429
    assert "Muitas tentativas" in resposta.get_data(as_text=True)


def test_trocar_senha_encerra_outras_sessoes(app):
    outra, esta = app.test_client(), app.test_client()
    entrar(outra)
    entrar(esta)
    post(esta, "/senha", atual=ADMIN["senha"], nova="OutraSenha456", confirmacao="OutraSenha456")
    assert esta.get("/").status_code == 200
    assert "/login" in outra.get("/").headers["Location"]
    assert "Olá" in entrar(esta, {"email": ADMIN["email"], "senha": "OutraSenha456"}).get_data(as_text=True)


def test_cabecalhos_de_seguranca(client):
    cabecalhos = client.get("/login").headers
    assert "frame-ancestors 'none'" in cabecalhos["Content-Security-Policy"]
    assert cabecalhos["X-Frame-Options"] == "DENY"
    assert cabecalhos["X-Content-Type-Options"] == "nosniff"


def test_regras_de_senha():
    assert erro_senha("curta1")
    assert erro_senha("somenteletras")
    assert erro_senha("1234567890")
    assert erro_senha("a1" * 70)
    assert erro_senha("SenhaBoa123") is None


def test_post_sem_csrf_e_recusado(client):
    assert client.post("/login", data={}).status_code == 400


def test_todas_as_telas_abrem(client):
    entrar(client)
    for url in (
        "/", "/clientes/", "/clientes/novo", "/clientes/1/editar", "/produtos/",
        "/produtos/novo", "/produtos/1/editar", "/ordens/", "/ordens/nova",
        "/ordens/1", "/ordens/?status=Aberta", "/ordens/1/imprimir", "/usuarios", "/senha",
    ):
        assert client.get(url).status_code == 200, url


def test_cadastros(app, client):
    entrar(client)
    post(client, "/clientes/novo", nome="Dani", telefone="123", email="")
    post(client, "/produtos/novo", nome="HD", preco="1.234,50", estoque="3", estoque_minimo="1")
    post(client, "/ordens/nova", cliente_id="4", equipamento="PC", defeito="Não liga", mao_de_obra="50")
    assert valor(app, "SELECT preco FROM produtos WHERE nome = 'HD'") == 123450
    assert valor(app, "SELECT mao_de_obra FROM ordens WHERE cliente_id = 4") == 5000


def test_estoque_baixa_e_volta(app, client):
    entrar(client)
    estoque = "SELECT estoque FROM produtos WHERE id = 2"
    post(client, "/ordens/3/pecas", produto_id="2", quantidade="2")
    assert valor(app, estoque) == 5
    post(client, "/ordens/3/pecas", produto_id="2", quantidade="99")
    assert valor(app, estoque) == 5
    post(client, "/ordens/3/status", status="Cancelada")
    assert valor(app, estoque) == 7


def test_ordem_entregue_nao_aceita_peca(client):
    entrar(client)
    assert post(client, "/ordens/2/pecas", produto_id="2", quantidade="1").status_code == 400


def test_nao_exclui_cliente_com_ordem(app, client):
    entrar(client)
    post(client, "/clientes/1/excluir")
    assert valor(app, "SELECT COUNT(*) FROM clientes") == 3


def test_nao_exclui_produto_usado(app, client):
    entrar(client)
    post(client, "/produtos/1/excluir")
    assert valor(app, "SELECT COUNT(*) FROM produtos") == 4


def test_dinheiro():
    assert para_centavos("1.234,56") == 123456
    assert para_centavos("1.500") == 150000
    assert para_centavos("19.90") == 1990
    assert moeda(123456) == "R$ 1.234,56"
    for ruim in ("abc", "-5", "NaN", "1,234", "99999999"):
        with pytest.raises(ValueError):
            para_centavos(ruim)


def test_remove_login_demo_antigo(app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash) VALUES (?, ?, ?)",
            ("Demo", "demo@techfix.com", generate_password_hash("demo1234")),
        )
        db.commit()
        from app.db import migrar

        migrar(db)
    assert valor(app, "SELECT COUNT(*) FROM usuarios WHERE email = 'demo@techfix.com'") == 0

