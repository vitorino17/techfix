from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from .auth import login_obrigatorio
from .db import get_db
from .utils import para_centavos, para_inteiro

bp = Blueprint("ordens", __name__, url_prefix="/ordens")

STATUS = ("Aberta", "Em andamento", "Pronta", "Entregue", "Cancelada")
ENCERRADAS = ("Entregue", "Cancelada")

SQL_ORDENS = """
    SELECT o.*, c.nome AS cliente,
           o.mao_de_obra + COALESCE(
               (SELECT SUM(quantidade * preco_unitario) FROM itens_ordem
                WHERE ordem_id = o.id), 0) AS total
    FROM ordens o JOIN clientes c ON c.id = o.cliente_id
"""


def buscar_ordem(id):
    ordem = get_db().execute(SQL_ORDENS + " WHERE o.id = ?", (id,)).fetchone()
    if ordem is None:
        abort(404)
    return ordem


@bp.route("/")
@login_obrigatorio
def listar():
    status = request.args.get("status", "")
    sql, parametros = SQL_ORDENS, ()
    if status in STATUS:
        sql, parametros = sql + " WHERE o.status = ?", (status,)
    ordens = get_db().execute(sql + " ORDER BY o.id DESC", parametros).fetchall()
    return render_template("ordens.html", ordens=ordens, status=status, opcoes=STATUS)


@bp.route("/nova", methods=("GET", "POST"))
@login_obrigatorio
def nova():
    db = get_db()
    clientes = db.execute("SELECT id, nome FROM clientes ORDER BY nome").fetchall()
    if request.method == "POST":
        cliente_id = request.form.get("cliente_id", "")
        equipamento = request.form.get("equipamento", "").strip()[:120]
        defeito = request.form.get("defeito", "").strip()[:1000]
        try:
            if cliente_id not in [str(c["id"]) for c in clientes]:
                raise ValueError("Escolha um cliente.")
            if not equipamento or not defeito:
                raise ValueError("Informe o equipamento e o defeito.")
            mao_de_obra = para_centavos(request.form.get("mao_de_obra"))
        except ValueError as erro:
            flash(str(erro), "erro")
        else:
            cursor = db.execute(
                "INSERT INTO ordens (cliente_id, equipamento, defeito, mao_de_obra)"
                " VALUES (?, ?, ?, ?)",
                (cliente_id, equipamento, defeito, mao_de_obra),
            )
            db.commit()
            flash("Ordem de serviço aberta.", "ok")
            return redirect(url_for("ordens.detalhe", id=cursor.lastrowid))
    return render_template("ordem_form.html", clientes=clientes, valores=request.form)


@bp.route("/<int:id>")
@login_obrigatorio
def detalhe(id):
    db = get_db()
    ordem = buscar_ordem(id)
    itens = db.execute(
        "SELECT i.*, p.nome FROM itens_ordem i JOIN produtos p ON p.id = i.produto_id"
        " WHERE i.ordem_id = ?",
        (id,),
    ).fetchall()
    produtos = db.execute("SELECT * FROM produtos WHERE estoque > 0 ORDER BY nome").fetchall()
    return render_template(
        "ordem.html",
        ordem=ordem,
        itens=itens,
        produtos=produtos,
        opcoes=STATUS,
        encerrada=ordem["status"] in ENCERRADAS,
    )


@bp.route("/<int:id>/imprimir")
@login_obrigatorio
def imprimir(id):
    ordem = buscar_ordem(id)
    itens = get_db().execute(
        "SELECT i.*, p.nome FROM itens_ordem i JOIN produtos p ON p.id = i.produto_id"
        " WHERE i.ordem_id = ?",
        (id,),
    ).fetchall()
    return render_template("imprimir.html", ordem=ordem, itens=itens)


@bp.route("/<int:id>/status", methods=("POST",))
@login_obrigatorio
def mudar_status(id):
    db = get_db()
    ordem = buscar_ordem(id)
    novo = request.form.get("status")
    if novo not in STATUS:
        abort(400)
    if ordem["status"] == "Cancelada":
        flash("Ordem cancelada não pode ser reaberta.", "erro")
    else:
        if novo == "Cancelada":
            # Devolve as peças ao estoque
            for item in db.execute("SELECT * FROM itens_ordem WHERE ordem_id = ?", (id,)).fetchall():
                db.execute(
                    "UPDATE produtos SET estoque = estoque + ? WHERE id = ?",
                    (item["quantidade"], item["produto_id"]),
                )
            db.execute("DELETE FROM itens_ordem WHERE ordem_id = ?", (id,))
        db.execute("UPDATE ordens SET status = ? WHERE id = ?", (novo, id))
        db.commit()
        flash("Status atualizado.", "ok")
    return redirect(url_for("ordens.detalhe", id=id))


@bp.route("/<int:id>/pecas", methods=("POST",))
@login_obrigatorio
def adicionar_peca(id):
    db = get_db()
    if buscar_ordem(id)["status"] in ENCERRADAS:
        abort(400)
    produto = db.execute(
        "SELECT * FROM produtos WHERE id = ?", (request.form.get("produto_id"),)
    ).fetchone()
    try:
        if produto is None:
            raise ValueError("Escolha uma peça.")
        quantidade = para_inteiro(request.form.get("quantidade"), minimo=1)
        baixa = db.execute(
            "UPDATE produtos SET estoque = estoque - ? WHERE id = ? AND estoque >= ?",
            (quantidade, produto["id"], quantidade),
        )
        if baixa.rowcount == 0:
            raise ValueError("Estoque insuficiente.")
    except ValueError as erro:
        flash(str(erro), "erro")
    else:
        db.execute(
            "INSERT INTO itens_ordem (ordem_id, produto_id, quantidade, preco_unitario)"
            " VALUES (?, ?, ?, ?)",
            (id, produto["id"], quantidade, produto["preco"]),
        )
        db.commit()
        flash("Peça adicionada.", "ok")
    return redirect(url_for("ordens.detalhe", id=id))


@bp.route("/<int:id>/pecas/<int:item_id>/remover", methods=("POST",))
@login_obrigatorio
def remover_peca(id, item_id):
    db = get_db()
    if buscar_ordem(id)["status"] in ENCERRADAS:
        abort(400)
    item = db.execute(
        "SELECT * FROM itens_ordem WHERE id = ? AND ordem_id = ?", (item_id, id)
    ).fetchone()
    if item is None:
        abort(404)
    db.execute("DELETE FROM itens_ordem WHERE id = ?", (item_id,))
    db.execute(
        "UPDATE produtos SET estoque = estoque + ? WHERE id = ?",
        (item["quantidade"], item["produto_id"]),
    )
    db.commit()
    flash("Peça devolvida ao estoque.", "ok")
    return redirect(url_for("ordens.detalhe", id=id))
