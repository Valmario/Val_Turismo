"""Sessão, usuário atual e controle de permissões (papéis: cliente < atendente < admin)."""
from functools import wraps

from flask import g, request, session

from .db import conexao
from .errors import AppError, NaoAutenticado, SemPermissao

PAPEIS_EQUIPE = ('atendente', 'admin')


def usuario_atual():
    if 'usuario' not in g:
        g.usuario = None
        uid = session.get('uid')
        if uid:
            linha = conexao().execute(
                'SELECT id, nome, email, papel FROM usuarios WHERE id = ? AND ativo = 1', (uid,)).fetchone()
            g.usuario = dict(linha) if linha else None
    return g.usuario


def exigir_usuario():
    u = usuario_atual()
    if not u:
        raise NaoAutenticado('Entre na sua conta para continuar.')
    return u


def e_equipe(usuario):
    return usuario['papel'] in PAPEIS_EQUIPE


def login_required(f):
    @wraps(f)
    def interno(*a, **kw):
        exigir_usuario()
        return f(*a, **kw)
    return interno


def papel_requerido(*papeis):
    def decorador(f):
        @wraps(f)
        def interno(*a, **kw):
            if exigir_usuario()['papel'] not in papeis:
                raise SemPermissao('Você não tem permissão para esta ação.')
            return f(*a, **kw)
        return interno
    return decorador


def exigir_json():
    """Defesa contra CSRF: um formulário de outro site não consegue enviar application/json sem pré-validação (CORS)."""
    if request.method in ('POST', 'PATCH', 'PUT', 'DELETE') and request.path.startswith('/api/'):
        # image/* também exige pré-validação CORS (um <form> não envia esse tipo), então vale como defesa contra CSRF; o envio de foto usa isso
        if not request.is_json and request.mimetype not in ('image/jpeg', 'image/png', 'image/webp'):
            raise AppError('Envie o corpo como application/json.')


def corpo_json():
    dados = request.get_json(silent=True)
    if dados is None:
        raise AppError('JSON inválido ou ausente.')
    return dados
