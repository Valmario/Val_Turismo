from . import admin, auth, catalogo, pagamentos, reservas, web


def registrar(app):
    for modulo in (auth, catalogo, reservas, pagamentos, admin, web):
        app.register_blueprint(modulo.bp)
