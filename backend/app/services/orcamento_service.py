"""Pedidos de orçamento dos serviços (hospedagem e roteiro personalizado)."""
import time

from flask import request

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, MuitasTentativas, NaoEncontrado
from ..validators import Validador, data_iso, hoje

# shortcut: limite por IP em memória (zera ao reiniciar); em produção use um limitador de verdade (ex.: no proxy).
_envios = {}
MAX_PEDIDOS, JANELA = 5, 600


def _limitar():
    ip, agora = request.remote_addr or '?', time.time()
    recentes = [t for t in _envios.get(ip, []) if agora - t < JANELA]
    if len(recentes) >= MAX_PEDIDOS:
        raise MuitasTentativas('Muitos pedidos em pouco tempo. Tente de novo em alguns minutos.')
    _envios[ip] = recentes + [agora]


def criar(dados):
    v = Validador(dados)
    servico = v.escolha('servico', ('hospedagem', 'roteiro'))
    nome, telefone = v.texto('nome', 2, 100), v.telefone()
    pessoas = v.inteiro('pessoas', 1, 10)
    mensagem = v.texto('mensagem', 1, 500, obrigatorio=False)
    slug = v.texto('destino', 2, 80, obrigatorio=False)
    data = dados.get('data_desejada')
    if data is not None and (data_iso(data) is None or data_iso(data) < hoje()):
        v.erro('data_desejada', 'Use uma data futura no formato AAAA-MM-DD.')
    v.concluir()
    _limitar()
    with transacao() as con:
        destino_id = None
        if slug:
            d = con.execute('SELECT id FROM destinos WHERE slug = ?', (slug,)).fetchone()
            if not d:
                raise ErroValidacao('Destino inexistente.', {'destino': 'Destino não encontrado.'})
            destino_id = d['id']
        oid = con.execute('INSERT INTO orcamentos (servico, destino_id, pessoas, data_desejada, nome, telefone, mensagem) VALUES (?,?,?,?,?,?,?)',
                          (servico, destino_id, pessoas, data, nome, telefone, mensagem)).lastrowid
    return {'id': oid, 'status': 'novo'}


def listar(status=None):
    if status not in (None, 'novo', 'atendido'):
        raise ErroValidacao('Status inválido.', {'status': 'Use novo ou atendido.'})
    sql = ('SELECT o.id, o.servico, d.nome AS destino, o.pessoas, o.data_desejada, o.nome, o.telefone, o.mensagem, o.status, o.criado_em '
           'FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id')
    args = ()
    if status:
        sql, args = sql + ' WHERE o.status = ?', (status,)
    return [dict(r) for r in conexao().execute(sql + ' ORDER BY o.id DESC', args)]


def marcar_atendido(orcamento_id):
    with transacao() as con:
        atual = con.execute('SELECT status FROM orcamentos WHERE id = ?', (orcamento_id,)).fetchone()
        if not atual:
            raise NaoEncontrado('Pedido não encontrado.')
        if atual['status'] == 'atendido':
            raise Conflito('Este pedido já foi atendido.')
        con.execute("UPDATE orcamentos SET status = 'atendido' WHERE id = ?", (orcamento_id,))
    return {'id': orcamento_id, 'status': 'atendido'}
