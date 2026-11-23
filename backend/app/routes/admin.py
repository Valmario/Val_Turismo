from flask import Blueprint, jsonify

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import auth_service, catalogo_service as cat, destino_service as dest

bp = Blueprint('admin', __name__, url_prefix='/api/admin')


@bp.post('/pacotes')
@papel_requerido('admin')
def criar_pacote():
    return jsonify(cat.criar_pacote(corpo_json())), 201


@bp.patch('/pacotes/<slug>')
@papel_requerido('admin')
def atualizar_pacote(slug):
    return jsonify(cat.atualizar_pacote(slug, corpo_json()))


@bp.post('/saidas')
@papel_requerido('admin')
def criar_saida():
    return jsonify(cat.criar_saida(corpo_json())), 201


@bp.patch('/usuarios/<int:uid>/papel')
@papel_requerido('admin')
def papel(uid):
    auth_service.alterar_papel(exigir_usuario(), uid, (corpo_json() or {}).get('papel'))
    return jsonify({'mensagem': 'Papel atualizado.'})


@bp.get('/destinos')
@papel_requerido('admin')
def listar_destinos():
    return jsonify(dest.listar(com_rascunhos=True))


@bp.post('/destinos')
@papel_requerido('admin')
def criar_destino():
    return jsonify(dest.criar(corpo_json())), 201


@bp.patch('/destinos/<slug>')
@papel_requerido('admin')
def atualizar_destino(slug):
    return jsonify(dest.atualizar(slug, corpo_json()))


@bp.delete('/destinos/<slug>')
@papel_requerido('admin')
def excluir_destino(slug):
    dest.excluir(slug)
    return jsonify({'mensagem': 'Destino excluído.'})
