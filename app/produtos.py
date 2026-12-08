from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from .auth import admin_obrigatorio, login_obrigatorio
from .db import get_db
from .utils import moeda, para_centavos, para_inteiro

bp = Blueprint("produtos", __name__, url_prefix="/produtos")


@bp.route("/")
@login_obrigatorio
def listar():
    busca = request.args.get("q", "").strip()
    produtos = get_db().execute(
        "SELECT * FROM produtos WHERE nome LIKE ? ORDER BY nome", (f"%{busca}%",)
    ).fetchall()
    return render_template("produtos.html", produtos=produtos, busca=busca)


@bp.route("/novo", methods=("GET", "POST"))
@bp.route("/<int:id>/editar", methods=("GET", "POST"))
@login_obrigatorio
def formulario(id=None):
    db = get_db()
    produto = None
    if id is not None:
        produto = db.execute("SELECT * FROM produtos WHERE id = ?", (id,)).fetchone()
        if produto is None:
            abort(404)

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()[:120]
        try:
            if not nome:
                raise ValueError("O nome é obrigatório.")
            dados = (
                nome,
                para_centavos(request.form.get("preco")),
                para_inteiro(request.form.get("estoque")),
                para_inteiro(request.form.get("estoque_minimo")),
            )
        except ValueError as erro:
            flash(str(erro), "erro")
        else:
            if produto:
                db.execute(
                    "UPDATE produtos SET nome = ?, preco = ?, estoque = ?, estoque_minimo = ?"
                    " WHERE id = ?",
                    (*dados, id),
                )
            else:
                db.execute(
                    "INSERT INTO produtos (nome, preco, estoque, estoque_minimo)"
                    " VALUES (?, ?, ?, ?)",
                    dados,
                )
            db.commit()
            flash("Produto salvo.", "ok")
            return redirect(url_for("produtos.listar"))

    if request.method == "POST":
        valores = request.form
    elif produto:
        valores = dict(produto, preco=moeda(produto["preco"]).replace("R$ ", ""))
    else:
        valores = {"estoque": 0, "estoque_minimo": 2}
    return render_template("produto_form.html", valores=valores, editando=bool(produto))


@bp.route("/<int:id>/excluir", methods=("POST",))
@admin_obrigatorio
def excluir(id):
    db = get_db()
    if db.execute("SELECT id FROM itens_ordem WHERE produto_id = ? LIMIT 1", (id,)).fetchone():
        flash("Não dá para excluir: o produto foi usado em uma ordem.", "erro")
    else:
        db.execute("DELETE FROM produtos WHERE id = ?", (id,))
        db.commit()
        flash("Produto excluído.", "ok")
    return redirect(url_for("produtos.listar"))
