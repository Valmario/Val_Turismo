from flask import Blueprint, jsonify

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import planejador_service as ps

bp = Blueprint('planejador', __name__, url_prefix='/api/planejador')


@bp.get('/opcoes')
def opcoes():
    return jsonify(ps.opcoes())


@bp.post('/gerar')
def gerar():
    return jsonify(ps.gerar(corpo_json()))


@bp.get('/roteiros')
@papel_requerido('cliente')
def listar():
    return jsonify(ps.listar(exigir_usuario()))


@bp.post('/roteiros')
@papel_requerido('cliente')
def salvar():
    return jsonify(ps.salvar(exigir_usuario(), corpo_json())), 201


@bp.get('/roteiros/<int:rid>')
@papel_requerido('cliente')
def obter(rid):
    return jsonify(ps.obter(exigir_usuario(), rid))


@bp.patch('/roteiros/<int:rid>')
@papel_requerido('cliente')
def renomear(rid):
    return jsonify(ps.renomear(exigir_usuario(), rid, corpo_json()))


@bp.delete('/roteiros/<int:rid>')
@papel_requerido('cliente')
def excluir(rid):
    corpo_json()
    ps.excluir(exigir_usuario(), rid)
    return jsonify({'ok': True})
