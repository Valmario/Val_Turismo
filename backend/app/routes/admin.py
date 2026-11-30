from flask import Blueprint, abort, jsonify, request

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import auth_service, destino_service as dest, pacote_service as pac, servico_service as srv

bp = Blueprint('admin', __name__, url_prefix='/api/admin')


@bp.get('/pacotes')
@papel_requerido('admin')
def listar_pacotes():
    return jsonify(pac.listar())


@bp.post('/pacotes')
@papel_requerido('admin')
def criar_pacote():
    return jsonify(pac.criar(corpo_json())), 201


@bp.patch('/pacotes/<slug>')
@papel_requerido('admin')
def atualizar_pacote(slug):
    return jsonify(pac.atualizar(slug, corpo_json()))


@bp.delete('/pacotes/<slug>')
@papel_requerido('admin')
def excluir_pacote(slug):
    pac.excluir(slug)
    return jsonify({'mensagem': 'Pacote excluído.'})


@bp.post('/saidas')
@papel_requerido('admin')
def criar_saida():
    return jsonify(pac.criar_saida(corpo_json())), 201


@bp.patch('/saidas/<int:sid>')
@papel_requerido('admin')
def atualizar_saida(sid):
    return jsonify(pac.atualizar_saida(sid, corpo_json()))


@bp.delete('/saidas/<int:sid>')
@papel_requerido('admin')
def excluir_saida(sid):
    pac.excluir_saida(sid)
    return jsonify({'mensagem': 'Saída excluída.'})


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


def _tipo(tipo):
    if tipo not in srv.CAMPOS:
        abort(404)
    return tipo


@bp.get('/servicos/<tipo>')
@papel_requerido('admin')
def listar_servicos(tipo):
    return jsonify(srv.listar(_tipo(tipo), pacote=request.args.get('pacote')))


@bp.post('/servicos/<tipo>')
@papel_requerido('admin')
def criar_servico(tipo):
    return jsonify(srv.criar(_tipo(tipo), corpo_json())), 201


@bp.patch('/servicos/<tipo>/<int:sid>')
@papel_requerido('admin')
def atualizar_servico(tipo, sid):
    return jsonify(srv.atualizar(_tipo(tipo), sid, corpo_json()))


@bp.delete('/servicos/<tipo>/<int:sid>')
@papel_requerido('admin')
def excluir_servico(tipo, sid):
    srv.excluir(_tipo(tipo), sid)
    return jsonify({'mensagem': 'Registro excluído.'})
