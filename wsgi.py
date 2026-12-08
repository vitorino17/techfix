"""Ponto de entrada do servidor (Render): gunicorn wsgi:app"""
from app import create_app

app = create_app()
