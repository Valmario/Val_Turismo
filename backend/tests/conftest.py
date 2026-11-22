import pytest

from backend.app import create_app
from backend.app.services import auth_service

SENHAS = {'admin': ('admin@valturismo.example', 'Admin@2026demo'),
          'atendente': ('atendente@valturismo.example', 'Atende@2026demo'),
          'cliente': ('cliente@valturismo.example', 'Cliente@2026demo'),
          'davi': ('davi@valturismo.example', 'Cliente@2026demo')}


@pytest.fixture()
def app(tmp_path):
    auth_service._falhas.clear()
    return create_app({'DATABASE': str(tmp_path / 'teste.db'), 'TESTING': True})


@pytest.fixture()
def anonimo(app):
    return app.test_client()


@pytest.fixture()
def como(app):
    """como('admin') devolve um cliente HTTP já autenticado com o usuário de demonstração."""
    def entrar(quem):
        c = app.test_client()
        email, senha = SENHAS[quem]
        assert c.post('/api/auth/login', json={'email': email, 'senha': senha}).status_code == 200
        return c
    return entrar


def primeira_saida(c, slug='jericoacoara'):
    return c.get(f'/api/pacotes/{slug}/saidas').json[0]
