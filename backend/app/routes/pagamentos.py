from flask import Blueprint, jsonify

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import pagamento_service as ps

bp = Blueprint('pagamentos', __name__, url_prefix='/api')


@bp.post('/reservas/<int:rid>/pagamentos')
def pagar(rid):
    return jsonify(ps.pagar(exigir_usuario(), rid, corpo_json())), 201


@bp.get('/reservas/<int:rid>/pagamentos')
def listar(rid):
    return jsonify(ps.listar_da_reserva(exigir_usuario(), rid))


@bp.patch('/pagamentos/<int:pid>')
@papel_requerido('atendente', 'admin')
def resolver(pid):
    return jsonify(ps.resolver_boleto(exigir_usuario(), pid, (corpo_json() or {}).get('status')))
