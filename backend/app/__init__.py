"""Fábrica da aplicação: junta configuração, banco, erros, rotas e a regra de segurança de entrada."""
import logging

from flask import Flask

from . import db, errors, routes, security
from .config import Config


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(config or {})
    logging.basicConfig(level=logging.INFO)
    errors.registrar(app)
    app.before_request(security.exigir_json)
    db.iniciar(app)
    routes.registrar(app)
    return app
