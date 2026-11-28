from . import admin, auth, catalogo, cliente, orcamentos, pagamentos, painel, planejador, reservas, web


def registrar(app):
    for modulo in (auth, catalogo, cliente, reservas, pagamentos, orcamentos, painel, planejador, admin, web):
        app.register_blueprint(modulo.bp)
