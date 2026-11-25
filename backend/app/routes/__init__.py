from . import admin, auth, catalogo, cliente, orcamentos, pagamentos, painel, reservas, web


def registrar(app):
    for modulo in (auth, catalogo, cliente, reservas, pagamentos, orcamentos, painel, admin, web):
        app.register_blueprint(modulo.bp)
