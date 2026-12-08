from flask import Blueprint, render_template

from .auth import login_obrigatorio
from .db import get_db
from .ordens import SQL_ORDENS, STATUS

bp = Blueprint("painel", __name__)


@bp.route("/")
@login_obrigatorio
def inicio():
    db = get_db()
    contagem = {
        linha["status"]: linha["quantidade"]
        for linha in db.execute(
            "SELECT status, COUNT(*) AS quantidade FROM ordens GROUP BY status"
        ).fetchall()
    }
    entregues = f"FROM ({SQL_ORDENS}) AS t WHERE status = 'Entregue'"
    faturamento = db.execute(f"SELECT COALESCE(SUM(total), 0) AS soma {entregues}").fetchone()["soma"]
    meses = db.execute(
        f"SELECT SUBSTR(criado_em, 1, 7) AS mes, SUM(total) AS soma {entregues}"
        " GROUP BY mes ORDER BY mes DESC LIMIT 6"
    ).fetchall()
    return render_template(
        "painel.html",
        por_status={s: contagem.get(s, 0) for s in STATUS},
        maior_status=max(contagem.values(), default=0) or 1,
        faturamento=faturamento,
        # "2026-12" vira "12/2026", do mês mais antigo para o mais novo
        por_mes=[(f"{m['mes'][5:]}/{m['mes'][:4]}", int(m["soma"])) for m in reversed(list(meses))],
        maior_mes=max((int(m["soma"]) for m in meses), default=0) or 1,
        total_clientes=db.execute("SELECT COUNT(*) AS n FROM clientes").fetchone()["n"],
        estoque_baixo=db.execute(
            "SELECT * FROM produtos WHERE estoque <= estoque_minimo ORDER BY estoque"
        ).fetchall(),
        recentes=db.execute(SQL_ORDENS + " ORDER BY o.id DESC LIMIT 5").fetchall(),
    )
