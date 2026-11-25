from . import admin, auth, catalogo, cliente, orcamentos, pagamentos, reservas, web


def registrar(app):
    for modulo in (auth, catalogo, cliente, reservas, pagamentos, orcamentos, admin, web):
        app.register_blueprint(modulo.bp)
