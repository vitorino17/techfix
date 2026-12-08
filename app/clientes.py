from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from .auth import admin_obrigatorio, login_obrigatorio
from .db import get_db

bp = Blueprint("clientes", __name__, url_prefix="/clientes")


@bp.route("/")
@login_obrigatorio
def listar():
    busca = request.args.get("q", "").strip()
    clientes = get_db().execute(
        "SELECT * FROM clientes WHERE nome LIKE ? OR telefone LIKE ? ORDER BY nome",
        (f"%{busca}%", f"%{busca}%"),
    ).fetchall()
    return render_template("clientes.html", clientes=clientes, busca=busca)


@bp.route("/novo", methods=("GET", "POST"))
@bp.route("/<int:id>/editar", methods=("GET", "POST"))
@login_obrigatorio
def formulario(id=None):
    db = get_db()
    cliente = None
    if id is not None:
        cliente = db.execute("SELECT * FROM clientes WHERE id = ?", (id,)).fetchone()
        if cliente is None:
            abort(404)

    if request.method == "POST":
        limites = (("nome", 120), ("telefone", 40), ("email", 190))
        dados = [request.form.get(c, "").strip()[:n] for c, n in limites]
        if not dados[0] or not dados[1]:
            flash("Nome e telefone são obrigatórios.", "erro")
        else:
            if cliente:
                db.execute(
                    "UPDATE clientes SET nome = ?, telefone = ?, email = ? WHERE id = ?",
                    (*dados, id),
                )
            else:
                db.execute(
                    "INSERT INTO clientes (nome, telefone, email) VALUES (?, ?, ?)", dados
                )
            db.commit()
            flash("Cliente salvo.", "ok")
            return redirect(url_for("clientes.listar"))

    valores = request.form if request.method == "POST" else (dict(cliente) if cliente else {})
    return render_template("cliente_form.html", valores=valores, editando=bool(cliente))


@bp.route("/<int:id>/excluir", methods=("POST",))
@admin_obrigatorio
def excluir(id):
    db = get_db()
    if db.execute("SELECT id FROM ordens WHERE cliente_id = ? LIMIT 1", (id,)).fetchone():
        flash("Não dá para excluir: o cliente tem ordens de serviço.", "erro")
    else:
        db.execute("DELETE FROM clientes WHERE id = ?", (id,))
        db.commit()
        flash("Cliente excluído.", "ok")
    return redirect(url_for("clientes.listar"))
