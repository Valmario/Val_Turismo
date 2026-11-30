"""Propostas comerciais: orçamento personalizado com itens, desconto, validade, status, histórico e conversão em reserva.

Fases da venda: solicitação (pedido em `orcamentos`) → orçamento (proposta) → reserva (pendente) → contratação confirmada (reserva confirmada/concluída).
O valor da proposta é guardado em centavos e calculado aqui (itens × quantidade − desconto); o cliente nunca informa o total.
"""
import json

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador, data_iso, hoje
from . import crm_service, financeiro_service

STATUS = {'em_elaboracao': 'Em elaboração', 'enviado': 'Enviado', 'em_negociacao': 'Em negociação', 'aprovado': 'Aprovado', 'recusado': 'Recusado', 'expirado': 'Expirado'}
TRANSICOES = {'em_elaboracao': {'enviado', 'recusado'}, 'enviado': {'em_negociacao', 'aprovado', 'recusado'}, 'em_negociacao': {'enviado', 'aprovado', 'recusado'},
              'expirado': {'em_elaboracao'}}  # aprovado e recusado são finais; expirado só reabre com nova validade
EDITAVEIS = ('em_elaboracao', 'enviado', 'em_negociacao', 'expirado')
CATEGORIAS = ('pacote', 'transporte', 'hospedagem', 'passeio', 'outro')
PAGAMENTOS = ('pix', 'cartao', 'boleto')
FASES = ('solicitacao', 'orcamento', 'reserva', 'contratacao')
FASE_ROTULO = {'solicitacao': 'Solicitação', 'orcamento': 'Orçamento', 'reserva': 'Reserva', 'contratacao': 'Contratação confirmada'}


def reais(c):
    return f'R$ {c / 100:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def codigo(p):
    return f"PRO-{p['criado_em'][:4]}-{p['id']:04d}"


# ---------------------------------------------------------------- leitura
def _montar(con, linha):
    p = dict(linha)
    itens = [dict(i) for i in con.execute('SELECT id, categoria, descricao, quantidade, valor_unitario_centavos FROM proposta_itens WHERE proposta_id = ? ORDER BY id', (p['id'],))]
    for i in itens:
        i['valor_unitario'] = i['valor_unitario_centavos'] / 100
        i['subtotal'] = i['quantidade'] * i['valor_unitario_centavos'] / 100
    sub = sum(i['quantidade'] * i['valor_unitario_centavos'] for i in itens)
    p.update(itens=itens, passeios=json.loads(p['passeios']), formas_pagamento=json.loads(p['formas_pagamento']), codigo=codigo(p),
             passageiros=p['adultos'] + p['criancas'], subtotal=sub / 100, desconto=(sub - p['total_centavos']) / 100, total=p['total_centavos'] / 100,
             status_rotulo=STATUS[p['status']], fase=_fase(con, p))
    return p


def _fase(con, p):
    if p['reserva_id']:
        r = con.execute('SELECT status FROM reservas WHERE id = ?', (p['reserva_id'],)).fetchone()
        return 'contratacao' if r and r['status'] in ('confirmada', 'concluida') else 'reserva'
    return 'orcamento'


_BASE = '''SELECT p.*, u.nome AS cliente, d.nome AS destino, d.slug AS destino_slug, pk.nome AS pacote, pk.slug AS pacote_slug
           FROM propostas p JOIN clientes c ON c.id = p.cliente_id JOIN usuarios u ON u.id = c.usuario_id
           JOIN destinos d ON d.id = p.destino_id LEFT JOIN pacotes pk ON pk.id = p.pacote_id'''


def expirar():
    """Propostas abertas com a validade vencida passam a Expirado (no momento em que alguém olha a lista; não há agendador)."""
    # shortcut: expiração preguiçosa, feita ao consultar; com muito volume vale um job diário.
    vencidas = conexao().execute("SELECT id FROM propostas WHERE status IN ('em_elaboracao', 'enviado', 'em_negociacao') AND validade < ?", (hoje().isoformat(),)).fetchall()
    if vencidas:
        with transacao() as con:
            for p in vencidas:
                _mudar(con, p['id'], 'expirado', 'Sistema', 'Validade vencida.')


def listar(status=None, q=None):
    if status not in (None, '') + tuple(STATUS):
        raise ErroValidacao('Status inválido.', {'status': 'Use ' + ', '.join(STATUS) + '.'})
    expirar()
    sql, args = _BASE, []
    filtros = []
    if status:
        filtros.append('p.status = ?'); args.append(status)
    if q:
        like = f'%{q.strip()[:60]}%'
        filtros.append('(u.nome LIKE ? OR d.nome LIKE ? OR CAST(p.id AS TEXT) = ?)'); args += [like, like, q.strip().split('-')[-1].lstrip('0') or '0']
    if filtros:
        sql += ' WHERE ' + ' AND '.join(filtros)
    con = conexao()
    return [_montar(con, r) for r in con.execute(sql + ' ORDER BY p.id DESC', args)]


def obter(pid):
    expirar()
    con = conexao()
    linha = con.execute(_BASE + ' WHERE p.id = ?', (pid,)).fetchone()
    if not linha:
        raise NaoEncontrado('Proposta não encontrada.')
    p = _montar(con, linha)
    p['historico'] = [dict(h) for h in con.execute('SELECT autor, acao, detalhe, criado_em FROM proposta_historico WHERE proposta_id = ? ORDER BY id DESC', (pid,))]
    p['fases'] = fases(con, p)
    return p


def fases(con, p):
    """Linha do tempo Solicitação → Orçamento → Reserva → Contratação confirmada, com o que já aconteceu em cada uma."""
    sol = con.execute('SELECT id, criado_em FROM orcamentos WHERE id = ?', (p['orcamento_id'],)).fetchone() if p['orcamento_id'] else None
    res = con.execute('SELECT id, status, criado_em FROM reservas WHERE id = ?', (p['reserva_id'],)).fetchone() if p['reserva_id'] else None
    return fases_de(sol, p['status'], p['codigo'], res)


def fases_de(solicitacao, status_proposta, cod, reserva):
    contratada = bool(reserva and reserva['status'] in ('confirmada', 'concluida'))
    return [
        {'id': 'solicitacao', 'rotulo': FASE_ROTULO['solicitacao'], 'feito': solicitacao is not None, 'detalhe': f"Pedido #{solicitacao['id']}" if solicitacao else 'Sem pedido de origem'},
        {'id': 'orcamento', 'rotulo': FASE_ROTULO['orcamento'], 'feito': status_proposta is not None, 'detalhe': f"{cod} · {STATUS[status_proposta]}" if status_proposta else 'Ainda não elaborado'},
        {'id': 'reserva', 'rotulo': FASE_ROTULO['reserva'], 'feito': reserva is not None, 'detalhe': f"Reserva #{reserva['id']} ({reserva['status']})" if reserva else 'Ainda não reservado'},
        {'id': 'contratacao', 'rotulo': FASE_ROTULO['contratacao'], 'feito': contratada, 'detalhe': 'Pagamento aprovado' if contratada else 'Aguardando pagamento'}]


# ---------------------------------------------------------------- validação e cálculo
def _validar(dados, existente=None):
    if isinstance(dados, dict):
        dados = {'criancas': 0, 'desconto_percentual': 0, 'passeios': [], **dados}
    v = Validador(dados)
    c = {}
    c['cliente_id'] = dados.get('cliente_id') if existente is None else existente['cliente_id']
    if existente is None and (isinstance(c['cliente_id'], bool) or not isinstance(c['cliente_id'], int)):
        v.erro('cliente_id', 'Escolha um cliente cadastrado.')
    c['destino'] = v.texto('destino', 2, 80)
    c['pacote'] = v.texto('pacote', 2, 80, obrigatorio=False)
    c['adultos'] = v.inteiro('adultos', 1, 10)
    c['criancas'] = v.inteiro('criancas', 0, 9)
    if c['adultos'] and c['adultos'] + c['criancas'] > 10:
        v.erro('criancas', 'No máximo 10 passageiros por proposta.')
    ida, volta, validade = data_iso(dados.get('data_ida')), data_iso(dados.get('data_volta')), data_iso(dados.get('validade'))
    antiga = lambda campo: existente is not None and existente[campo] == dados.get(campo)  # editar sem mexer na data não reprova uma data que já passou
    if not ida or (ida < hoje() and not antiga('data_ida')):
        v.erro('data_ida', 'Use uma data de ida de hoje em diante (AAAA-MM-DD).')
    if not volta or (ida and volta < ida):
        v.erro('data_volta', 'A volta não pode ser antes da ida.')
    if not validade or (validade < hoje() and not antiga('validade')):
        v.erro('validade', 'A validade precisa ser de hoje em diante.')
    if ida and validade and validade > ida:
        v.erro('validade', 'A proposta precisa vencer até a data de ida.')
    c['data_ida'], c['data_volta'], c['validade'] = dados.get('data_ida'), dados.get('data_volta'), dados.get('validade')
    c['transporte'], c['hospedagem'] = v.texto('transporte', 1, 200, obrigatorio=False) or '', v.texto('hospedagem', 1, 200, obrigatorio=False) or ''
    c['condicoes'], c['desconto_motivo'] = v.texto('condicoes', 1, 1000, obrigatorio=False) or '', v.texto('desconto_motivo', 1, 200, obrigatorio=False) or ''
    c['desconto_percentual'] = v.inteiro('desconto_percentual', 0, 50)
    passeios = dados['passeios']
    if not isinstance(passeios, list) or len(passeios) > 12 or any(not isinstance(x, str) or not 2 <= len(x.strip()) <= 80 for x in passeios):
        v.erro('passeios', 'Envie até 12 passeios, de 2 a 80 caracteres cada.')
        passeios = []
    c['passeios'] = [x.strip() for x in passeios]
    formas = dados.get('formas_pagamento')
    if not isinstance(formas, list) or not formas or any(f not in PAGAMENTOS for f in formas):
        v.erro('formas_pagamento', 'Escolha ao menos uma forma: ' + ', '.join(PAGAMENTOS) + '.')
        formas = []
    c['formas_pagamento'] = sorted(set(formas), key=PAGAMENTOS.index)
    itens, bruto = [], dados.get('itens')
    if not isinstance(bruto, list) or not 1 <= len(bruto) <= 20:
        v.erro('itens', 'Envie de 1 a 20 itens de valor.')
        bruto = []
    for n, i in enumerate(bruto):
        iv = Validador(i if isinstance(i, dict) else {})
        cat, desc, qtd = iv.escolha('categoria', CATEGORIAS), iv.texto('descricao', 2, 120), iv.inteiro('quantidade', 1, 100)
        valor = (i if isinstance(i, dict) else {}).get('valor_unitario')
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not 0 <= valor <= 1_000_000:
            iv.erro('valor_unitario', 'Informe um valor em reais entre 0 e 1.000.000.')
        if iv.campos:
            v.erro(f'itens[{n}]', ' '.join(f'{k}: {m}' for k, m in iv.campos.items()))
            continue
        itens.append({'categoria': cat, 'descricao': desc, 'quantidade': qtd, 'valor': round(valor * 100)})
    c['itens'] = itens
    v.concluir()
    sub = sum(i['quantidade'] * i['valor'] for i in itens)
    c['total'] = sub - round(sub * c['desconto_percentual'] / 100)
    return c


def _resolver(con, c):
    """Cliente, destino e pacote existem? O pacote tem de ser do destino. Devolve os ids."""
    if not con.execute('SELECT 1 FROM clientes WHERE id = ?', (c['cliente_id'],)).fetchone():
        raise ErroValidacao('Cliente inválido.', {'cliente_id': 'Cliente não encontrado.'})
    d = con.execute('SELECT id FROM destinos WHERE slug = ?', (c['destino'],)).fetchone()
    if not d:
        raise ErroValidacao('Destino inexistente.', {'destino': 'Destino não encontrado.'})
    pacote = None
    if c['pacote']:
        pacote = con.execute('SELECT id FROM pacotes WHERE slug = ? AND destino_id = ?', (c['pacote'], d['id'])).fetchone()
        if not pacote:
            raise ErroValidacao('Pacote inválido.', {'pacote': 'O pacote precisa existir e ser do destino escolhido.'})
    return d['id'], pacote['id'] if pacote else None


def _resumo(con, p):
    """Texto de cada campo que vale registrar no histórico. A comparação entre dois resumos gera a linha "campo: antes → depois"."""
    return {'Cliente': p['cliente'], 'Destino': p['destino'], 'Pacote': p['pacote'] or '—', 'Adultos': str(p['adultos']), 'Crianças': str(p['criancas']),
            'Período': f"{p['data_ida']} a {p['data_volta']}", 'Transporte': p['transporte'] or '—', 'Hospedagem': p['hospedagem'] or '—', 'Passeios': ', '.join(p['passeios']) or '—',
            'Itens': '; '.join(f"{i['quantidade']}× {i['descricao']} ({reais(i['valor_unitario_centavos'])})" for i in p['itens']),
            'Desconto': f"{p['desconto_percentual']}%", 'Total': reais(p['total_centavos']), 'Pagamento': ', '.join(p['formas_pagamento']), 'Validade': p['validade'], 'Condições': p['condicoes'] or '—'}


def _foto(con, pid):
    return _resumo(con, _montar(con, con.execute(_BASE + ' WHERE p.id = ?', (pid,)).fetchone()))


def _log(con, pid, autor, acao, detalhe=''):
    con.execute('INSERT INTO proposta_historico (proposta_id, autor, acao, detalhe) VALUES (?,?,?,?)', (pid, autor, acao, detalhe))


def _gravar_itens(con, pid, itens):
    con.execute('DELETE FROM proposta_itens WHERE proposta_id = ?', (pid,))
    for i in itens:
        con.execute('INSERT INTO proposta_itens (proposta_id, categoria, descricao, quantidade, valor_unitario_centavos) VALUES (?,?,?,?,?)',
                    (pid, i['categoria'], i['descricao'], i['quantidade'], i['valor']))


# ---------------------------------------------------------------- escrita
def criar(usuario, dados):
    c = _validar(dados)
    solicitacao = dados.get('orcamento_id')
    with transacao() as con:
        destino_id, pacote_id = _resolver(con, c)
        if solicitacao is not None:
            if isinstance(solicitacao, bool) or not isinstance(solicitacao, int) or not con.execute('SELECT 1 FROM orcamentos WHERE id = ?', (solicitacao,)).fetchone():
                raise ErroValidacao('Pedido inexistente.', {'orcamento_id': 'Pedido de origem não encontrado.'})
        pid = con.execute('''INSERT INTO propostas (cliente_id, orcamento_id, destino_id, pacote_id, adultos, criancas, data_ida, data_volta, transporte, hospedagem, passeios,
                             desconto_percentual, desconto_motivo, total_centavos, formas_pagamento, validade, condicoes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                          (c['cliente_id'], solicitacao, destino_id, pacote_id, c['adultos'], c['criancas'], c['data_ida'], c['data_volta'], c['transporte'], c['hospedagem'],
                           json.dumps(c['passeios'], ensure_ascii=False), c['desconto_percentual'], c['desconto_motivo'], c['total'], json.dumps(c['formas_pagamento']), c['validade'], c['condicoes'])).lastrowid
        _gravar_itens(con, pid, c['itens'])
        _log(con, pid, usuario['nome'], 'criada', f'Total {reais(c["total"])}.')
        if solicitacao:  # elaborar a proposta é atender o pedido de origem
            con.execute("UPDATE orcamentos SET status = 'em_contato', atualizado_em = datetime('now') WHERE id = ? AND status = 'novo'", (solicitacao,))
            crm_service.registrar_orcamento(con, solicitacao)
        crm_service.registrar_proposta(con, pid)
    return obter(pid)


def atualizar(usuario, pid, dados):
    atual = obter(pid)
    if atual['status'] not in EDITAVEIS or atual['reserva_id']:
        raise Conflito('Proposta aprovada, recusada ou já convertida não pode mais ser editada.')
    c = _validar({**dados, 'cliente_id': atual['cliente_id']}, existente=atual)
    with transacao() as con:
        antes = _foto(con, pid)
        destino_id, pacote_id = _resolver(con, c)
        con.execute('''UPDATE propostas SET destino_id=?, pacote_id=?, adultos=?, criancas=?, data_ida=?, data_volta=?, transporte=?, hospedagem=?, passeios=?, desconto_percentual=?,
                       desconto_motivo=?, total_centavos=?, formas_pagamento=?, validade=?, condicoes=?, atualizado_em=datetime('now') WHERE id=?''',
                    (destino_id, pacote_id, c['adultos'], c['criancas'], c['data_ida'], c['data_volta'], c['transporte'], c['hospedagem'], json.dumps(c['passeios'], ensure_ascii=False),
                     c['desconto_percentual'], c['desconto_motivo'], c['total'], json.dumps(c['formas_pagamento']), c['validade'], c['condicoes'], pid))
        _gravar_itens(con, pid, c['itens'])
        depois = _foto(con, pid)
        mudou = [f'{k}: {antes[k]} → {depois[k]}' for k in depois if antes[k] != depois[k]]
        if mudou:
            _log(con, pid, usuario['nome'], 'editada', ' | '.join(mudou))
        crm_service.registrar_proposta(con, pid)
    return obter(pid)


def _mudar(con, pid, novo, autor, motivo=''):
    antigo = con.execute('SELECT status FROM propostas WHERE id = ?', (pid,)).fetchone()['status']
    con.execute("UPDATE propostas SET status = ?, atualizado_em = datetime('now') WHERE id = ?", (novo, pid))
    _log(con, pid, autor, 'status', f'{STATUS[antigo]} → {STATUS[novo]}.' + (f' {motivo}' if motivo else ''))
    crm_service.registrar_proposta(con, pid)


def alterar_status(usuario, pid, novo, motivo=None):
    if novo not in STATUS or novo == 'expirado':
        raise ErroValidacao('Status inválido.', {'status': 'Use ' + ', '.join(s for s in STATUS if s != 'expirado') + '. Expirado é automático.'})
    p = obter(pid)
    if novo not in TRANSICOES.get(p['status'], set()):
        raise Conflito(f"Não é possível ir de {STATUS[p['status']]} para {STATUS[novo]}.")
    if novo == 'enviado' and (not p['itens'] or p['total_centavos'] <= 0):
        raise ErroValidacao('Proposta sem valor.', {'itens': 'Para enviar, a proposta precisa de itens e total maior que zero.'})
    if p['status'] == 'expirado' and p['validade'] < hoje().isoformat():
        raise ErroValidacao('Validade vencida.', {'validade': 'Edite a proposta com uma nova validade antes de reabrir.'})
    if novo == 'recusado' and motivo is not None and (not isinstance(motivo, str) or len(motivo) > 300):
        raise ErroValidacao('Motivo inválido.', {'motivo': 'Use até 300 caracteres.'})
    with transacao() as con:
        _mudar(con, pid, novo, usuario['nome'], (motivo or '').strip() if novo == 'recusado' else '')
        if novo == 'enviado' and p['orcamento_id']:  # enviada ao cliente: o pedido de origem passa a "orçado"
            con.execute("UPDATE orcamentos SET status = 'orcado', atualizado_em = datetime('now') WHERE id = ? AND status IN ('novo', 'em_contato')", (p['orcamento_id'],))
            crm_service.registrar_orcamento(con, p['orcamento_id'])
        if novo == 'recusado' and p['orcamento_id']:
            con.execute("UPDATE orcamentos SET status = 'perdido', atualizado_em = datetime('now') WHERE id = ? AND status != 'fechado'", (p['orcamento_id'],))
            crm_service.registrar_orcamento(con, p['orcamento_id'])
    return obter(pid)


def converter(usuario, pid):
    """Proposta aprovada → reserva pendente do cliente, com o valor total negociado. Fica pronta para o pagamento."""
    p = obter(pid)
    if p['reserva_id']:
        raise Conflito('Esta proposta já virou a reserva #%d.' % p['reserva_id'])
    if p['status'] != 'aprovado':
        raise Conflito('Só uma proposta aprovada pode virar reserva.')
    if not p['pacote_slug']:
        raise ErroValidacao('A proposta precisa de um pacote.', {'pacote': 'Edite a proposta e escolha o pacote antes de converter.'})
    if p['total_centavos'] <= 0:
        raise ErroValidacao('Proposta sem valor.', {'itens': 'O total precisa ser maior que zero.'})
    if p['data_ida'] < hoje().isoformat():
        raise ErroValidacao('Data de ida já passou.', {'data_ida': 'Atualize o período da proposta.'})
    with transacao() as con:
        pacote = con.execute('SELECT id FROM pacotes WHERE id = (SELECT pacote_id FROM propostas WHERE id = ?)', (pid,)).fetchone()
        # a reserva guarda o total negociado; o preço por pessoa do item é a média (a reserva não tem desconto personalizado)
        rid = con.execute('INSERT INTO reservas (cliente_id, pessoas, valor_total_centavos) VALUES (?,?,?)', (p['cliente_id'], p['passageiros'], p['total_centavos'])).lastrowid
        con.execute('INSERT INTO reserva_itens (reserva_id, pacote_id, data_desejada, preco_unitario_centavos) VALUES (?,?,?,?)',
                    (rid, pacote['id'], p['data_ida'], max(1, p['total_centavos'] // p['passageiros'])))
        con.execute("UPDATE propostas SET reserva_id = ?, atualizado_em = datetime('now') WHERE id = ?", (rid, pid))
        _log(con, pid, usuario['nome'], 'convertida', f'Virou a reserva #{rid} ({reais(p["total_centavos"])}).')
        if p['orcamento_id']:
            con.execute("UPDATE orcamentos SET reserva_id = ?, status = 'fechado', atualizado_em = datetime('now') WHERE id = ?", (rid, p['orcamento_id']))
        crm_service.registrar_proposta(con, pid)
        financeiro_service.sincronizar_reserva(con, rid)
    return obter(pid)


def excluir(pid):
    p = obter(pid)
    if p['reserva_id']:
        raise Conflito('A proposta virou a reserva #%d e não pode ser excluída.' % p['reserva_id'])
    with transacao() as con:
        con.execute('DELETE FROM crm_oportunidades WHERE proposta_id = ? AND orcamento_id IS NULL AND reserva_id IS NULL', (pid,))
        con.execute('UPDATE crm_oportunidades SET proposta_id = NULL WHERE proposta_id = ?', (pid,))
        con.execute('DELETE FROM propostas WHERE id = ?', (pid,))  # itens e histórico saem junto (ON DELETE CASCADE)


def resumo():
    con = conexao()
    expirar()
    por = {s: {'quantidade': 0, 'valor': 0.0} for s in STATUS}
    for r in con.execute('SELECT status, COUNT(*) n, SUM(total_centavos) t FROM propostas GROUP BY status'):
        por[r['status']] = {'quantidade': r['n'], 'valor': (r['t'] or 0) / 100}
    decididas = por['aprovado']['quantidade'] + por['recusado']['quantidade'] + por['expirado']['quantidade']
    return {'por_status': por, 'total': sum(x['quantidade'] for x in por.values()), 'taxa_aprovacao': round(100 * por['aprovado']['quantidade'] / decididas, 1) if decididas else 0.0}
