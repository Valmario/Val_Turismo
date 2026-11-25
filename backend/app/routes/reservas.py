from flask import Blueprint, jsonify, request

from ..errors import ErroValidacao, NaoEncontrado
from ..security import corpo_json, exigir_usuario, papel_requerido
from ..services import cliente_service as cs, reserva_service as rs
from ..db import conexao, transacao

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
    linhas = conexao().execute('''SELECT c.id, u.id AS usuario_id, u.ativo, u.nome, u.email, c.telefone, c.cidade,
                                         (SELECT COUNT(*) FROM reservas r WHERE r.cliente_id = c.id) AS reservas
                                  FROM clientes c JOIN usuarios u ON u.id = c.usuario_id ORDER BY c.id''')
    return jsonify([dict(r) for r in linhas])


@bp.patch('/clientes/<int:uid>')
@papel_requerido('admin')
def ativar_cliente(uid):
    """O admin liga ou desliga o acesso de um cliente (a conta e o histórico ficam guardados)."""
    ativo = (corpo_json() or {}).get('ativo')
    if not isinstance(ativo, bool):
        raise ErroValidacao('Envie ativo como verdadeiro ou falso.', {'ativo': 'Use true ou false.'})
    with transacao() as con:
        if con.execute("UPDATE usuarios SET ativo = ? WHERE id = ? AND papel = 'cliente'", (int(ativo), uid)).rowcount == 0:
            raise NaoEncontrado('Cliente não encontrado.')
    return jsonify({'usuario_id': uid, 'ativo': ativo})


@bp.get('/solicitacoes')
@papel_requerido('atendente', 'admin')
def solicitacoes():
    return jsonify(cs.listar_solicitacoes(request.args.get('status')))


@bp.patch('/solicitacoes/<int:sid>')
@papel_requerido('atendente', 'admin')
def responder(sid):
    return jsonify(cs.responder_solicitacao(sid, corpo_json()))
