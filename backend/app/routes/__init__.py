from . import admin, auth, catalogo, orcamentos, pagamentos, reservas, web


def registrar(app):
    for modulo in (auth, catalogo, reservas, pagamentos, orcamentos, admin, web):
        app.register_blueprint(modulo.bp)
