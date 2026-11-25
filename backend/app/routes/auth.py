from flask import Blueprint, jsonify

from ..db import conexao
from ..security import corpo_json, exigir_usuario
from ..services import auth_service

bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@bp.post('/cadastro')
def cadastro():
    auth_service.cadastrar(corpo_json())
    return jsonify({'mensagem': 'Conta criada. Agora é só entrar.'}), 201


@bp.post('/login')
def login():
    uid = auth_service.entrar(corpo_json(), conexao())
    return jsonify(_usuario(uid))


@bp.post('/logout')
def logout():
    auth_service.sair()
    return jsonify({'mensagem': 'Você saiu da conta.'})


@bp.get('/eu')
def eu():
    return jsonify(exigir_usuario())


def _usuario(uid):
    return dict(conexao().execute('SELECT id, nome, email, papel FROM usuarios WHERE id = ?', (uid,)).fetchone())


@bp.post('/recuperar')
def recuperar():
    return jsonify(auth_service.recuperar_senha(corpo_json()))


@bp.post('/redefinir')
def redefinir():
    auth_service.redefinir_senha(corpo_json())
    return jsonify({'mensagem': 'Senha redefinida. Agora é só entrar.'})
