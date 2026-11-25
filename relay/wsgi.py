"""Einstieg für gunicorn (Betrieb): gunicorn -c gunicorn.conf.py wsgi:app"""
from server import app, startup

startup()
