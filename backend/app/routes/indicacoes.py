from flask import Blueprint, jsonify

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import indicacao_service as ind

bp = Blueprint('indicacoes', __name__, url_prefix='/api')


@bp.get('/indicacao/<codigo>')
def validar(codigo):
    return jsonify(ind.validar_codigo(codigo))


@bp.get('/cliente/indicacao')
@papel_requerido('cliente')
def minha():
    return jsonify(ind.minha(exigir_usuario()))
