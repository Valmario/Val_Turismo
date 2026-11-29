from . import admin, avaliacoes, indicacoes, auth, catalogo, cliente, mapa, orcamentos, pagamentos, painel, planejador, reservas, web


def registrar(app):
    for modulo in (auth, avaliacoes, indicacoes, catalogo, cliente, mapa, reservas, pagamentos, orcamentos, painel, planejador, admin, web):
        app.register_blueprint(modulo.bp)
