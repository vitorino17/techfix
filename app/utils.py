"""Funções de apoio. Valores em dinheiro são guardados em centavos (inteiros)."""
import os
import re
from datetime import datetime, timedelta
from decimal import Decimal

# Aceita 1234 | 1234,56 | 1.234,56 | 1234.56
_VALOR = re.compile(r"^(\d{1,3}(\.\d{3})+(,\d{1,2})?|\d+([.,]\d{1,2})?)$")


def para_centavos(texto):
    """Converte o texto digitado em centavos. Levanta ValueError se for inválido."""
    texto = (texto or "").replace("R$", "").strip()
    if not texto:
        return 0
    if len(texto) > 12 or not _VALOR.match(texto):
        raise ValueError("Valor inválido. Use o formato 1.234,56.")
    if "," in texto or re.match(r"^\d{1,3}(\.\d{3})+$", texto):
        texto = texto.replace(".", "").replace(",", ".")
    centavos = int(Decimal(texto) * 100)
    if centavos > 100_000_000:
        raise ValueError("O valor máximo é R$ 1.000.000,00.")
    return centavos


def para_inteiro(texto, minimo=0):
    texto = (texto or "").strip()
    if not re.match(r"^[0-9]{1,6}$", texto) or int(texto) < minimo:
        raise ValueError(f"Informe um número inteiro a partir de {minimo}.")
    return int(texto)


def moeda(centavos):
    inteiro, resto = divmod(int(centavos or 0), 100)
    return f"R$ {inteiro:,}".replace(",", ".") + f",{resto:02d}"


def data_br(texto):
    """Datas são salvas em UTC; exibe no horário de Brasília (UTC-3)."""
    if not texto:
        return ""
    if isinstance(texto, str):  # SQLite devolve texto; MySQL devolve datetime
        texto = datetime.strptime(texto, "%Y-%m-%d %H:%M:%S")
    data = texto - timedelta(hours=3)
    return data.strftime("%d/%m/%Y")


def erro_senha(senha):
    """Devolve o motivo se a senha for fraca, ou None se estiver boa."""
    if len(senha) < 10:
        return "A senha precisa ter pelo menos 10 caracteres."
    if len(senha) > 128:
        return "A senha pode ter no máximo 128 caracteres."
    if not re.search(r"[A-Za-z]", senha) or not re.search(r"[0-9]", senha):
        return "A senha precisa ter letras e números."
    return None


def ambiente(nome, padrao=""):
    """Lê uma variável de ambiente aceitando o nome com ou sem '_'.

    Ex.: ADMIN_EMAIL ou ADMINEMAIL. Alguns teclados de celular atrapalham o '_'.
    """
    for chave in (nome, nome.replace("_", "")):
        valor = os.environ.get(chave, "").strip()
        if valor:
            return valor
    return padrao
