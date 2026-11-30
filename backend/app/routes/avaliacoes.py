from flask import Blueprint, Response, jsonify, request

from ..security import corpo_json, papel_requerido, usuario_atual, exigir_usuario
from ..services import avaliacao_service as av
from ..services import orcamento_service as os_

bp = Blueprint('avaliacoes', __name__, url_prefix='/api')


@bp.get('/destinos/<slug>/avaliacoes')
def publicas(slug):
    return jsonify(av.publicas(slug))


@bp.get('/avaliacoes/fotos/<int:fid>')
def foto(fid):
    tipo, dados = av.foto(usuario_atual(), fid)
    return Response(dados, mimetype=tipo, headers={'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'private, max-age=300'})


@bp.get('/cliente/avaliacoes')
@papel_requerido('cliente')
def minhas():
    return jsonify(av.do_cliente(exigir_usuario()))


@bp.post('/cliente/avaliacoes')
@papel_requerido('cliente')
def criar():
    os_.LIMITES.setdefault('avaliar', 20)
    os_._limitar('avaliar')
    return jsonify(av.criar(exigir_usuario(), corpo_json())), 201


@bp.post('/cliente/avaliacoes/<int:aid>/fotos')
@papel_requerido('cliente')
def adicionar_foto(aid):
    request.max_content_length = av.MAX_BYTES + 1024  # a foto vai como corpo bruto; o limite global de 64 KB é só para JSON
    return jsonify(av.adicionar_foto(exigir_usuario(), aid, request.get_data())), 201


@bp.delete('/cliente/avaliacoes/<int:aid>')
@papel_requerido('cliente')
def excluir(aid):
    av.excluir(exigir_usuario(), aid)
    return jsonify({'ok': True})
