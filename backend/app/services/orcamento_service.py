"""Pedidos de orçamento dos serviços (hospedagem e roteiro personalizado): criação, consulta pelo cliente e fila da equipe."""
import re
import time

from flask import request

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, MuitasTentativas, NaoEncontrado
from ..validators import Validador, data_iso, hoje
from . import crm_service, marketing_service, reserva_service

STATUS = ('novo', 'em_contato', 'orcado', 'fechado', 'perdido')
JANELA = 600
LIMITES = {'criar': 5, 'consulta': 20, 'solicitar': 10, 'recuperar': 5, 'redefinir': 10, 'vista': 60}  # por IP, a cada 10 minutos
# shortcut: o IP vem de remote_addr; atrás de proxy reverso configure ProxyFix, senão todos parecem o mesmo IP.


def _limitar(rota):
    con, ip, agora = conexao(), request.remote_addr or '?', time.time()
    with transacao():
        con.execute('DELETE FROM limites_envio WHERE quando < ?', (agora - JANELA,))
        n = con.execute('SELECT COUNT(*) FROM limites_envio WHERE rota = ? AND ip = ?', (rota, ip)).fetchone()[0]
        if n >= LIMITES[rota]:
            raise MuitasTentativas('Muitas tentativas em pouco tempo. Tente de novo em alguns minutos.')
        con.execute('INSERT INTO limites_envio (rota, ip, quando) VALUES (?,?,?)', (rota, ip, agora))


def _cliente_logado(con):
    """Se quem pede está logado como cliente, o pedido já nasce ligado à conta (aparece em "Meus orçamentos")."""
    from ..security import usuario_atual
    u = usuario_atual()
    c = u and u['papel'] == 'cliente' and con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (u['id'],)).fetchone()
    return c['id'] if c else None


def criar(dados, limitar=True):
    v = Validador(dados)
    servico = v.escolha('servico', ('hospedagem', 'roteiro'))
    nome, telefone = v.texto('nome', 2, 100), v.telefone()
    pessoas = v.inteiro('pessoas', 1, 10)
    mensagem = v.texto('mensagem', 1, 500, obrigatorio=False)
    slug = v.texto('destino', 2, 80, obrigatorio=False)
    data = dados.get('data_desejada')
    if data is not None and (data_iso(data) is None or data_iso(data) < hoje()):
        v.erro('data_desejada', 'Use uma data futura no formato AAAA-MM-DD.')
    # campos específicos: só valem para o serviço certo; os do outro serviço são ignorados
    noites = quarto = viajantes = ritmo = None
    if servico == 'hospedagem':
        if dados.get('noites') is not None:
            noites = v.inteiro('noites', 1, 30)
        if dados.get('quarto') is not None:
            quarto = v.escolha('quarto', ('standard', 'superior', 'familia'))
    elif servico == 'roteiro':
        if dados.get('viajantes') is not None:
            viajantes = v.escolha('viajantes', ('casal', 'familia', 'grupo', 'sozinho'))
        if dados.get('ritmo') is not None:
            ritmo = v.escolha('ritmo', ('tranquilo', 'moderado', 'intenso'))
    v.concluir()
    if limitar:  # a equipe cadastrando pedidos pelo painel não entra no limite por IP
        _limitar('criar')
    with transacao() as con:
        destino_id = None
        if slug:
            d = con.execute('SELECT id FROM destinos WHERE slug = ?', (slug,)).fetchone()
            if not d:
                raise ErroValidacao('Destino inexistente.', {'destino': 'Destino não encontrado.'})
            destino_id = d['id']
        oid = con.execute('''INSERT INTO orcamentos (servico, destino_id, pessoas, data_desejada, noites, quarto, viajantes, ritmo, nome, telefone, mensagem, cliente_id)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
                          (servico, destino_id, pessoas, data, noites, quarto, viajantes, ritmo, nome, telefone, mensagem, _cliente_logado(con))).lastrowid
        crm_service.registrar_orcamento(con, oid)
    return {'id': oid, 'status': 'novo'}


def consultar(numero, telefone):
    """Acompanhamento pelo cliente, sem login: exige número E telefone, e só devolve dados do próprio pedido."""
    _limitar('consulta')
    digitos = re.sub(r'\D', '', telefone or '')
    linha = conexao().execute(
        '''SELECT o.id, o.servico, d.nome AS destino, o.status, o.resposta, o.valor_estimado_centavos, o.criado_em, o.atualizado_em
           FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id WHERE o.id = ? AND o.telefone = ?''',
        (numero if str(numero).isdigit() else -1, digitos)).fetchone()
    if not linha:
        raise NaoEncontrado('Não achamos um pedido com esse número e telefone.')
    r = _saida(linha)
    return r


_CAMPOS = ('o.id, o.servico, d.nome AS destino, o.pessoas, o.data_desejada, o.noites, o.quarto, o.viajantes, o.ritmo, o.nome, o.telefone, '
           'o.mensagem, o.status, o.resposta, o.valor_estimado_centavos, o.reserva_id, o.cliente_id, o.criado_em, o.atualizado_em')


def _saida(linha):
    r = dict(linha)
    c = r.pop('valor_estimado_centavos')
    r['valor_estimado'] = c / 100 if c else None
    return r


def listar(status=None, servico=None, q=None, de=None, ate=None):
    if status not in (None, '') + STATUS:
        raise ErroValidacao('Status inválido.', {'status': 'Use ' + ', '.join(STATUS) + '.'})
    if servico not in (None, '', 'hospedagem', 'roteiro'):
        raise ErroValidacao('Serviço inválido.', {'servico': 'Use hospedagem ou roteiro.'})
    for campo, valor in (('de', de), ('ate', ate)):
        if valor and data_iso(valor) is None:
            raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
    filtros, args = [], []
    if status:
        filtros.append('o.status = ?'); args.append(status)
    if servico:
        filtros.append('o.servico = ?'); args.append(servico)
    if q:
        like = f'%{q.strip()[:60]}%'
        filtros.append('(o.nome LIKE ? OR o.telefone LIKE ? OR d.nome LIKE ? OR CAST(o.id AS TEXT) = ?)')
        args += [like, like, like, q.strip()]
    if de:
        filtros.append('date(o.criado_em) >= ?'); args.append(de)
    if ate:
        filtros.append('date(o.criado_em) <= ?'); args.append(ate)
    sql = f'SELECT {_CAMPOS} FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id'
    if filtros:
        sql += ' WHERE ' + ' AND '.join(filtros)
    return [_saida(r) for r in conexao().execute(sql + ' ORDER BY o.id DESC', args)]


def obter(orcamento_id):
    linha = conexao().execute(f'SELECT {_CAMPOS} FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id WHERE o.id = ?', (orcamento_id,)).fetchone()
    if not linha:
        raise NaoEncontrado('Pedido não encontrado.')
    return _saida(linha)


def atualizar(orcamento_id, dados):
    """A equipe muda o status e/ou registra a resposta e o valor estimado."""
    v = Validador(dados)
    sets, args = [], []
    if 'status' in dados:
        sets.append('status = ?'); args.append(v.escolha('status', STATUS))
    if 'resposta' in dados:
        sets.append('resposta = ?'); args.append(v.texto('resposta', 1, 500, obrigatorio=False))
    if 'valor_estimado' in dados:
        valor = dados['valor_estimado']
        if valor is None or valor == '':
            sets.append('valor_estimado_centavos = NULL')
        elif isinstance(valor, bool) or not isinstance(valor, (int, float)) or not 0 < valor <= 1_000_000:
            v.erro('valor_estimado', 'Informe um valor em reais entre 0,01 e 1.000.000.')
        else:
            sets.append('valor_estimado_centavos = ?'); args.append(round(valor * 100))
    if not sets and not v.campos:
        v.erro('status', 'Envie status, resposta ou valor_estimado.')
    v.concluir()
    with transacao() as con:
        if con.execute('SELECT 1 FROM orcamentos WHERE id = ?', (orcamento_id,)).fetchone() is None:
            raise NaoEncontrado('Pedido não encontrado.')
        con.execute(f"UPDATE orcamentos SET {', '.join(sets)}, atualizado_em = datetime('now') WHERE id = ?", (*args, orcamento_id))
        crm_service.registrar_orcamento(con, orcamento_id)  # move a oportunidade ligada ao pedido
        marketing_service.registrar_conversao(con, orcamento_id)
    return obter(orcamento_id)


def gerar_reserva(orcamento_id, dados):
    """Transforma o pedido em reserva do pacote do destino, em nome de um cliente cadastrado (informado por e-mail)."""
    v = Validador(dados)
    email = v.email('cliente_email')
    v.concluir()
    o = obter(orcamento_id)
    con = conexao()
    if o['reserva_id']:
        raise Conflito('Este pedido já virou a reserva #%d.' % o['reserva_id'])
    pacote = con.execute('''SELECT p.slug FROM pacotes p JOIN destinos d ON d.id = p.destino_id JOIN orcamentos o ON o.destino_id = d.id
                            WHERE o.id = ? AND p.ativo = 1 LIMIT 1''', (orcamento_id,)).fetchone()
    if not pacote:
        raise ErroValidacao('O pedido precisa de um destino com pacote ativo.', {'destino': 'Sem destino/pacote para reservar.'})
    cliente = con.execute("SELECT u.id FROM usuarios u JOIN clientes c ON c.usuario_id = u.id WHERE u.email = ? AND u.ativo = 1", (email,)).fetchone()
    if not cliente:
        raise ErroValidacao('Cliente não encontrado.', {'cliente_email': 'Nenhum cliente cadastrado com esse e-mail.'})
    item = {'pacote': pacote['slug']}
    if dados.get('saida_id') is not None:
        item['saida_id'] = dados['saida_id']
    else:
        item['data_desejada'] = dados.get('data_desejada') or o['data_desejada']
    reserva = reserva_service.criar({'id': cliente['id'], 'papel': 'cliente'}, {'pessoas': o['pessoas'], 'itens': [item]})
    with transacao() as con:
        con.execute("UPDATE orcamentos SET reserva_id = ?, status = 'fechado', atualizado_em = datetime('now') WHERE id = ?", (reserva['id'], orcamento_id))
        crm_service.vincular_reserva(con, orcamento_id, reserva['id'])
        marketing_service.registrar_conversao(con, orcamento_id)
    return {'orcamento': obter(orcamento_id), 'reserva': reserva}


def resumo():
    con = conexao()
    total = con.execute('SELECT COUNT(*) FROM orcamentos').fetchone()[0]
    por_status = {s: 0 for s in STATUS} | {r['status']: r['n'] for r in con.execute('SELECT status, COUNT(*) n FROM orcamentos GROUP BY status')}
    por_servico = {r['servico']: r['n'] for r in con.execute('SELECT servico, COUNT(*) n FROM orcamentos GROUP BY servico')}
    por_dia = [dict(r) for r in con.execute(
        "SELECT date(criado_em) AS dia, COUNT(*) AS n FROM orcamentos WHERE date(criado_em) >= date('now', '-13 days') GROUP BY dia ORDER BY dia")]
    return {'total': total, 'por_status': por_status, 'por_servico': por_servico, 'por_dia': por_dia,
            'taxa_fechamento': round(100 * por_status['fechado'] / total, 1) if total else 0.0}
