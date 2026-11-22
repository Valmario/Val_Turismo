from flask import Blueprint, jsonify, request

from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import reserva_service as rs
from ..db import conexao

bp = Blueprint('reservas', __name__, url_prefix='/api')


@bp.post('/reservas')
def criar():
    return jsonify(rs.criar(exigir_usuario(), corpo_json())), 201


@bp.get('/reservas')
def listar():
    return jsonify(rs.listar(exigir_usuario(), request.args.get('status')))


@bp.get('/reservas/<int:rid>')
def obter(rid):
    return jsonify(rs.obter(exigir_usuario(), rid))


@bp.post('/reservas/<int:rid>/cancelar')
def cancelar(rid):
    return jsonify(rs.alterar_status(exigir_usuario(), rid, 'cancelada'))


@bp.patch('/reservas/<int:rid>/status')
@papel_requerido('atendente', 'admin')
def status(rid):
    return jsonify(rs.alterar_status(exigir_usuario(), rid, (corpo_json() or {}).get('status')))


@bp.get('/clientes')
@papel_requerido('atendente', 'admin')
def clientes():
    linhas = conexao().execute('''SELECT c.id, u.nome, u.email, c.telefone, c.cidade,
                                         (SELECT COUNT(*) FROM reservas r WHERE r.cliente_id = c.id) AS reservas
                                  FROM clientes c JOIN usuarios u ON u.id = c.usuario_id ORDER BY c.id''')
    return jsonify([dict(r) for r in linhas])
