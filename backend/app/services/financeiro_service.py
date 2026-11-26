"""Financeiro DEMONSTRATIVO: contas a receber e a pagar, descontos, reembolsos, comissões, parcelamentos, indicadores e fluxo de caixa.

Três conceitos que não se misturam:
- faturamento = o que foi vendido (competência), pago ou não;
- recebimento = o dinheiro que de fato entrou (data do pagamento);
- lucro = receita líquida (vendas + receitas extras − descontos − reembolsos) menos as despesas.
Nada aqui fala com gateway: o "pagamento" é só um registro com data e forma.
"""
import secrets
from datetime import date, timedelta

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador, data_iso, hoje

TIPOS = ('receber', 'pagar', 'desconto')
CATEGORIAS = {'receber': ('venda', 'receita_extra'), 'desconto': ('desconto',),
              'pagar': ('fornecedor', 'comissao', 'reembolso', 'operacional', 'marketing', 'imposto', 'salario', 'outro')}
ROTULO = {'venda': 'Venda', 'receita_extra': 'Receita extra', 'desconto': 'Desconto', 'fornecedor': 'Fornecedor', 'comissao': 'Comissão', 'reembolso': 'Reembolso',
          'operacional': 'Operacional', 'marketing': 'Marketing', 'imposto': 'Impostos', 'salario': 'Salários', 'outro': 'Outros'}
FORMAS = ('pix', 'cartao', 'boleto', 'dinheiro', 'transferencia')
DIAS_VENCIMENTO = 7   # vencimento da venda gerada por uma reserva
COMISSAO = 5          # % padrão de comissão (demonstração)


def reais(c):
    return f'R$ {c / 100:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


# ---------------------------------------------------------------- integração com reservas e pagamentos
def sincronizar_reserva(con, rid):
    """A reserva gera a venda a receber; o pagamento aprovado quita; o cancelamento cancela o que está aberto e registra o reembolso do que já entrou."""
    r = con.execute('SELECT * FROM reservas WHERE id = ?', (rid,)).fetchone()
    if not r:
        return
    vendas = con.execute("SELECT * FROM lancamentos WHERE reserva_id = ? AND categoria = 'venda' ORDER BY id", (rid,)).fetchall()
    if not vendas:
        item = con.execute('SELECT pacote_id FROM reserva_itens WHERE reserva_id = ? ORDER BY id LIMIT 1', (rid,)).fetchone()
        dia = r['criado_em'][:10]
        con.execute('''INSERT INTO lancamentos (tipo, categoria, descricao, valor_centavos, competencia, vencimento, cliente_id, pacote_id, reserva_id)
                       VALUES ('receber', 'venda', ?, ?, ?, ?, ?, ?, ?)''',
                    (f'Venda da reserva #{rid}', r['valor_total_centavos'], dia, (date.fromisoformat(dia) + timedelta(days=DIAS_VENCIMENTO)).isoformat(), r['cliente_id'], item['pacote_id'] if item else None, rid))
        vendas = con.execute("SELECT * FROM lancamentos WHERE reserva_id = ? AND categoria = 'venda'", (rid,)).fetchall()
    if r['status'] == 'cancelada':
        entrou = sum(v['valor_centavos'] for v in vendas if v['status'] == 'pago')
        con.execute("UPDATE lancamentos SET status = 'cancelado' WHERE reserva_id = ? AND status = 'aberto' AND categoria IN ('venda', 'comissao')", (rid,))
        if entrou and not con.execute("SELECT 1 FROM lancamentos WHERE reserva_id = ? AND categoria = 'reembolso'", (rid,)).fetchone():
            con.execute('''INSERT INTO lancamentos (tipo, categoria, descricao, valor_centavos, competencia, vencimento, cliente_id, pacote_id, reserva_id, forma)
                           VALUES ('pagar', 'reembolso', ?, ?, ?, ?, ?, ?, ?, 'pix')''',
                        (f'Reembolso da reserva #{rid} cancelada', entrou, hoje().isoformat(), (hoje() + timedelta(days=5)).isoformat(), r['cliente_id'], vendas[0]['pacote_id'], rid))
        return
    if len(vendas) == 1:  # venda parcelada é baixada à mão, parcela por parcela
        v = vendas[0]
        pg = con.execute("SELECT COALESCE(SUM(valor_centavos), 0) s, MAX(date(criado_em)) d FROM pagamentos WHERE reserva_id = ? AND status = 'aprovado'", (rid,)).fetchone()
        forma = con.execute("SELECT metodo FROM pagamentos WHERE reserva_id = ? AND status = 'aprovado' ORDER BY id DESC LIMIT 1", (rid,)).fetchone()
        if pg['s'] >= v['valor_centavos'] and v['status'] == 'aberto':
            con.execute("UPDATE lancamentos SET status = 'pago', pago_em = ?, forma = ? WHERE id = ?", (pg['d'], forma['metodo'], v['id']))
        elif pg['s'] < v['valor_centavos'] and v['status'] == 'pago':
            con.execute("UPDATE lancamentos SET status = 'aberto', pago_em = NULL WHERE id = ?", (v['id'],))


def ao_excluir_reserva(con, rid):
    con.execute("DELETE FROM lancamentos WHERE reserva_id = ? AND categoria != 'reembolso'", (rid,))
    con.execute('UPDATE lancamentos SET reserva_id = NULL WHERE reserva_id = ?', (rid,))


def sincronizar_tudo(con):
    for r in con.execute('SELECT id FROM reservas ORDER BY id').fetchall():
        sincronizar_reserva(con, r['id'])


# ---------------------------------------------------------------- consulta
def _filtros(f):
    """f: de, ate (competência), cliente_id, pacote_id, responsavel_id, q. Devolve (SQL, args) sobre a tabela `l`."""
    f = f or {}
    where, args = [], []
    for campo in ('de', 'ate'):
        if f.get(campo):
            if data_iso(f[campo]) is None:
                raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
            where.append(f"l.competencia {'>=' if campo == 'de' else '<='} ?"); args.append(f[campo])
    for campo in ('cliente_id', 'pacote_id', 'responsavel_id'):
        if f.get(campo) not in (None, ''):
            if not str(f[campo]).isdigit():
                raise ErroValidacao('Filtro inválido.', {campo: 'Use o número do registro.'})
            where.append(f'l.{campo} = ?'); args.append(int(f[campo]))
    if f.get('q'):
        where.append('(l.descricao LIKE ? OR u.nome LIKE ?)'); args += [f"%{f['q'].strip()[:60]}%"] * 2
    return (' WHERE ' + ' AND '.join(where) if where else ''), args


_SELECT = '''SELECT l.*, u.nome AS cliente, pk.nome AS pacote, r.nome AS responsavel, fo.nome AS fornecedor
             FROM lancamentos l LEFT JOIN clientes c ON c.id = l.cliente_id LEFT JOIN usuarios u ON u.id = c.usuario_id LEFT JOIN pacotes pk ON pk.id = l.pacote_id
             LEFT JOIN usuarios r ON r.id = l.responsavel_id LEFT JOIN fornecedores fo ON fo.id = l.fornecedor_id'''


def situacao(l):
    """pago, cancelado, vencido (aberto e passou do vencimento) ou pendente."""
    if l['status'] != 'aberto':
        return l['status']
    return 'vencido' if l['vencimento'] < hoje().isoformat() else 'pendente'


def _saida(l):
    d = dict(l)
    d.update(valor=d['valor_centavos'] / 100, situacao=situacao(d), categoria_rotulo=ROTULO[d['categoria']])
    return d


def listar(f=None, tipo=None, categorias=None, status=None):
    if tipo not in (None, '') + TIPOS:
        raise ErroValidacao('Tipo inválido.', {'tipo': 'Use ' + ', '.join(TIPOS) + '.'})
    if status not in (None, '', 'pago', 'pendente', 'vencido', 'cancelado'):
        raise ErroValidacao('Status inválido.', {'status': 'Use pago, pendente, vencido ou cancelado.'})
    where, args = _filtros(f)
    extra = []
    if tipo:
        extra.append('l.tipo = ?'); args.append(tipo)
    if categorias:
        extra.append(f"l.categoria IN ({','.join('?' * len(categorias))})"); args += list(categorias)
    if extra:
        where += (' AND ' if where else ' WHERE ') + ' AND '.join(extra)
    linhas = [_saida(r) for r in conexao().execute(_SELECT + where + ' ORDER BY l.vencimento DESC, l.id DESC LIMIT 1000', args)]
    return [l for l in linhas if not status or l['situacao'] == status]


def obter(lid):
    r = conexao().execute(_SELECT + ' WHERE l.id = ?', (lid,)).fetchone()
    if not r:
        raise NaoEncontrado('Lançamento não encontrado.')
    return _saida(r)


# ---------------------------------------------------------------- indicadores, fluxo de caixa e gráficos
def _mes(d):
    return d[:7]


def _meses(fim=None, antes=5, depois=0):
    base = (fim or hoje()).replace(day=1)
    saida = []
    for n in range(-antes, depois + 1):
        y, m = divmod(base.year * 12 + base.month - 1 + n, 12)
        saida.append(f'{y}-{m + 1:02d}')
    return saida


def indicadores(f=None):
    L = [l for l in listar(f) if l['situacao'] != 'cancelado']
    soma = lambda it: sum(l['valor_centavos'] for l in it)
    vendas, extras = [l for l in L if l['categoria'] == 'venda'], [l for l in L if l['categoria'] == 'receita_extra']
    descontos, reembolsos = [l for l in L if l['tipo'] == 'desconto'], [l for l in L if l['categoria'] == 'reembolso']
    despesas = [l for l in L if l['tipo'] == 'pagar' and l['categoria'] != 'reembolso']
    receber = [l for l in L if l['tipo'] == 'receber']
    pagar = [l for l in L if l['tipo'] == 'pagar']
    bruto = soma(vendas)
    liquida = bruto + soma(extras) - soma(descontos) - soma(reembolsos)
    ind = {'faturamento_bruto': bruto, 'receitas_extras': soma(extras), 'descontos': soma(descontos), 'reembolsos': soma(reembolsos), 'receita_liquida': liquida,
           'despesas': soma(despesas), 'comissoes': soma([l for l in L if l['categoria'] == 'comissao']), 'lucro_estimado': liquida - soma(despesas),
           'recebido': soma([l for l in receber if l['situacao'] == 'pago']), 'pendente': soma([l for l in receber if l['situacao'] == 'pendente']),
           'vencido': soma([l for l in receber if l['situacao'] == 'vencido']), 'pago': soma([l for l in pagar if l['situacao'] == 'pago']),
           'a_pagar_pendente': soma([l for l in pagar if l['situacao'] == 'pendente']), 'a_pagar_vencido': soma([l for l in pagar if l['situacao'] == 'vencido'])}
    ind['saldo_de_caixa'] = ind['recebido'] - ind['pago']
    ind['margem'] = round(100 * ind['lucro_estimado'] / liquida, 1) if liquida else 0.0
    return {k: (v if k == 'margem' else v / 100) for k, v in ind.items()}


def graficos(f=None):
    """Séries mensais (por competência) e quebras por categoria, responsável e pacote."""
    L = [l for l in listar(f) if l['situacao'] != 'cancelado']
    meses = _meses()
    mensal = {m: {'faturamento': 0, 'receita_liquida': 0, 'despesas': 0} for m in meses}
    for l in L:
        m = mensal.get(_mes(l['competencia']))
        if not m:
            continue
        v = l['valor_centavos']
        if l['categoria'] == 'venda':
            m['faturamento'] += v; m['receita_liquida'] += v
        elif l['categoria'] == 'receita_extra':
            m['receita_liquida'] += v
        elif l['tipo'] == 'desconto' or l['categoria'] == 'reembolso':
            m['receita_liquida'] -= v
        else:
            m['despesas'] += v
    por = lambda it, chave: sorted(({'nome': k or '—', 'valor': sum(l['valor_centavos'] for l in it if (l[chave] or '') == (k or '')) / 100} for k in {l[chave] for l in it}), key=lambda x: -x['valor'])
    receitas = [l for l in L if l['tipo'] == 'receber']
    despesas = [l for l in L if l['tipo'] == 'pagar' and l['categoria'] != 'reembolso']
    return {'meses': meses, 'mensal': {k: [mensal[m][k] / 100 for m in meses] for k in ('faturamento', 'receita_liquida', 'despesas')} | {'lucro': [(mensal[m]['receita_liquida'] - mensal[m]['despesas']) / 100 for m in meses]},
            'receitas_por_categoria': [{**x, 'nome': ROTULO.get(x['nome'], x['nome'])} for x in por(receitas, 'categoria')],
            'despesas_por_categoria': [{**x, 'nome': ROTULO.get(x['nome'], x['nome'])} for x in por(despesas, 'categoria')],
            'comissoes_por_responsavel': por([l for l in L if l['categoria'] == 'comissao'], 'responsavel'),
            'faturamento_por_pacote': por([l for l in L if l['categoria'] == 'venda'], 'pacote')[:6]}


def fluxo(f=None, antes=5, depois=2):
    """Entradas e saídas realizadas (data do pagamento) e previstas (vencimento do que está aberto), com saldo acumulado."""
    L = [l for l in listar(dict(f or {}, de=None, ate=None)) if l['tipo'] != 'desconto' and l['situacao'] != 'cancelado']
    meses = _meses(antes=antes, depois=depois)
    linhas = {m: {'mes': m, 'entradas': 0, 'saidas': 0, 'entradas_previstas': 0, 'saidas_previstas': 0} for m in meses}
    for l in L:
        entra = l['tipo'] == 'receber'
        if l['situacao'] == 'pago':
            alvo, chave = linhas.get(_mes(l['pago_em'])), 'entradas' if entra else 'saidas'
        else:
            alvo, chave = linhas.get(_mes(max(l['vencimento'], hoje().isoformat()[:8] + '01') if l['situacao'] == 'vencido' else l['vencimento'])), 'entradas_previstas' if entra else 'saidas_previstas'
        if alvo:
            alvo[chave] += l['valor_centavos']
    # saldo inicial = tudo o que entrou e saiu antes da janela
    inicial = sum((l['valor_centavos'] if l['tipo'] == 'receber' else -l['valor_centavos']) for l in L if l['situacao'] == 'pago' and _mes(l['pago_em']) < meses[0])
    saldo, saida = inicial, []
    for m in meses:
        r = linhas[m]
        saldo += r['entradas'] - r['saidas'] + (r['entradas_previstas'] - r['saidas_previstas'] if m >= _mes(hoje().isoformat()) else 0)
        saida.append({k: (v / 100 if k != 'mes' else v) for k, v in r.items()} | {'saldo': saldo / 100, 'projetado': m > _mes(hoje().isoformat())})
    return {'saldo_inicial': inicial / 100, 'meses': saida}


# ---------------------------------------------------------------- escrita
def _validar(dados, existente=None):
    v = Validador(dados)
    tipo = existente['tipo'] if existente else v.escolha('tipo', TIPOS)
    categoria = v.escolha('categoria', CATEGORIAS.get(tipo, ()))
    descricao = v.texto('descricao', 3, 120)
    valor = dados.get('valor')
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not 0 < valor <= 10_000_000:
        v.erro('valor', 'Informe um valor em reais entre 0,01 e 10.000.000.')
    comp, venc = data_iso(dados.get('competencia')), data_iso(dados.get('vencimento'))
    if not comp:
        v.erro('competencia', 'Use AAAA-MM-DD.')
    if not venc:
        v.erro('vencimento', 'Use AAAA-MM-DD.')
    ids = {}
    for campo in ('cliente_id', 'pacote_id', 'responsavel_id', 'fornecedor_id', 'reserva_id'):
        x = dados.get(campo)
        if x in (None, ''):
            ids[campo] = None
        elif isinstance(x, bool) or not isinstance(x, int):
            v.erro(campo, 'Use o número do registro.')
        else:
            ids[campo] = x
    v.concluir()
    con = conexao()
    for campo, tabela in (('cliente_id', 'clientes'), ('pacote_id', 'pacotes'), ('responsavel_id', 'usuarios'), ('fornecedor_id', 'fornecedores'), ('reserva_id', 'reservas')):
        if ids[campo] is not None and not con.execute(f'SELECT 1 FROM {tabela} WHERE id = ?', (ids[campo],)).fetchone():
            raise ErroValidacao('Registro inexistente.', {campo: 'Não encontrado.'})
    if ids['responsavel_id'] and con.execute("SELECT papel FROM usuarios WHERE id = ?", (ids['responsavel_id'],)).fetchone()['papel'] == 'cliente':
        raise ErroValidacao('Responsável inválido.', {'responsavel_id': 'O responsável precisa ser da equipe.'})
    return {'tipo': tipo, 'categoria': categoria, 'descricao': descricao, 'valor_centavos': round(valor * 100), 'competencia': dados['competencia'], 'vencimento': dados['vencimento'], **ids}


def criar(dados):
    c = _validar(dados)
    with transacao() as con:
        pago = c['tipo'] == 'desconto'  # desconto é concedido na hora e não movimenta caixa
        lid = con.execute('''INSERT INTO lancamentos (tipo, categoria, descricao, valor_centavos, competencia, vencimento, status, pago_em, cliente_id, pacote_id, reserva_id, responsavel_id, fornecedor_id)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                          (c['tipo'], c['categoria'], c['descricao'], c['valor_centavos'], c['competencia'], c['vencimento'], 'pago' if pago else 'aberto', c['competencia'] if pago else None,
                           c['cliente_id'], c['pacote_id'], c['reserva_id'], c['responsavel_id'], c['fornecedor_id'])).lastrowid
    return obter(lid)


def atualizar(lid, dados):
    atual = obter(lid)
    if atual['situacao'] in ('pago', 'cancelado') and atual['tipo'] != 'desconto':
        raise Conflito('Lançamento pago ou cancelado não pode ser editado. Estorne o pagamento primeiro.')
    if atual['parcelas'] > 1:
        raise Conflito('Parcela de um parcelamento não pode ser editada; cancele e lance de novo.')
    c = _validar({**{k: atual[k] for k in ('categoria', 'descricao', 'competencia', 'vencimento', 'cliente_id', 'pacote_id', 'reserva_id', 'responsavel_id', 'fornecedor_id')}, 'valor': atual['valor'], **dados}, existente=atual)
    sets = ', '.join(f'{k} = ?' for k in c if k != 'tipo')
    with transacao() as con:
        con.execute(f'UPDATE lancamentos SET {sets} WHERE id = ?', (*[v for k, v in c.items() if k != 'tipo'], lid))
    return obter(lid)


def baixar(lid, dados):
    """Marca como pago (recebido ou pago): informa a data e a forma. Só registro: nada é cobrado de ninguém."""
    atual = obter(lid)
    if atual['tipo'] == 'desconto':
        raise Conflito('Desconto não tem pagamento.')
    if atual['situacao'] in ('pago', 'cancelado'):
        raise Conflito('Este lançamento já está %s.' % atual['situacao'])
    v = Validador(dados)
    forma = v.escolha('forma', FORMAS)
    dia = data_iso(dados.get('pago_em') or hoje().isoformat())
    if not dia or dia > hoje():
        v.erro('pago_em', 'Use uma data de hoje ou anterior (AAAA-MM-DD).')
    v.concluir()
    with transacao() as con:
        con.execute("UPDATE lancamentos SET status = 'pago', pago_em = ?, forma = ? WHERE id = ?", (dia.isoformat(), forma, lid))
    return obter(lid)


def estornar(lid):
    atual = obter(lid)
    if atual['situacao'] != 'pago' or atual['tipo'] == 'desconto':
        raise Conflito('Só um lançamento pago pode ser estornado.')
    with transacao() as con:
        con.execute("UPDATE lancamentos SET status = 'aberto', pago_em = NULL, forma = NULL WHERE id = ?", (lid,))
    return obter(lid)


def cancelar(lid):
    atual = obter(lid)
    if atual['situacao'] in ('pago', 'cancelado'):
        raise Conflito('Só um lançamento em aberto pode ser cancelado (estorne o pago antes).')
    with transacao() as con:
        con.execute("UPDATE lancamentos SET status = 'cancelado' WHERE id = ?", (lid,))
    return obter(lid)


def excluir(lid):
    atual = obter(lid)
    if atual['situacao'] == 'pago' and atual['tipo'] != 'desconto':
        raise Conflito('Lançamento pago não pode ser excluído. Estorne antes.')
    with transacao() as con:
        con.execute('DELETE FROM lancamentos WHERE id = ?', (lid,))


def parcelar(lid, dados):
    """Divide um lançamento em aberto em 2 a 12 parcelas mensais; a última absorve os centavos que sobram."""
    atual = obter(lid)
    v = Validador(dados)
    n = v.inteiro('parcelas', 2, 12)
    primeiro = data_iso(dados.get('primeiro_vencimento'))
    if not primeiro:
        v.erro('primeiro_vencimento', 'Use AAAA-MM-DD.')
    v.concluir()
    if atual['tipo'] == 'desconto' or atual['situacao'] not in ('pendente', 'vencido'):
        raise Conflito('Só um lançamento em aberto pode ser parcelado.')
    if atual['parcelas'] > 1:
        raise Conflito('Este lançamento já está parcelado.')
    base = atual['valor_centavos'] // n
    grupo = 'PAR-' + secrets.token_hex(3).upper()
    with transacao() as con:
        for i in range(n):
            y, m = divmod(primeiro.year * 12 + primeiro.month - 1 + i, 12)
            venc = date(y, m + 1, min(primeiro.day, 28)).isoformat()
            valor = base + (atual['valor_centavos'] - base * n if i == n - 1 else 0)
            con.execute('''INSERT INTO lancamentos (tipo, categoria, descricao, valor_centavos, competencia, vencimento, cliente_id, pacote_id, reserva_id, responsavel_id, fornecedor_id, grupo, parcela, parcelas)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (atual['tipo'], atual['categoria'], f"{atual['descricao']} ({i + 1}/{n})", valor, atual['competencia'], venc, atual['cliente_id'], atual['pacote_id'], atual['reserva_id'],
                         atual['responsavel_id'], atual['fornecedor_id'], grupo, i + 1, n))
        con.execute('DELETE FROM lancamentos WHERE id = ?', (lid,))
    return parcelamentos(grupo=grupo)[0]


def parcelamentos(f=None, grupo=None):
    L = [l for l in listar(f) if l['grupo'] and (not grupo or l['grupo'] == grupo)]
    por = {}
    for l in L:
        por.setdefault(l['grupo'], []).append(l)
    saida = []
    for g, ps in por.items():
        ps.sort(key=lambda x: x['parcela'])
        abertas = [p for p in ps if p['situacao'] in ('pendente', 'vencido')]
        saida.append({'grupo': g, 'tipo': ps[0]['tipo'], 'descricao': ps[0]['descricao'].rsplit(' (', 1)[0], 'cliente': ps[0]['cliente'], 'pacote': ps[0]['pacote'], 'parcelas': ps[0]['parcelas'],
                      'pagas': sum(p['situacao'] == 'pago' for p in ps), 'vencidas': sum(p['situacao'] == 'vencido' for p in ps), 'total': sum(p['valor'] for p in ps),
                      'pago': sum(p['valor'] for p in ps if p['situacao'] == 'pago'), 'em_aberto': sum(p['valor'] for p in abertas), 'proximo_vencimento': min((p['vencimento'] for p in abertas), default=None),
                      'itens': ps})
    return sorted(saida, key=lambda x: (x['proximo_vencimento'] is None, x['proximo_vencimento'] or ''))


def opcoes():
    """Listas para os filtros e formulários do painel."""
    con = conexao()
    return {'clientes': [dict(r) for r in con.execute('SELECT c.id, u.nome FROM clientes c JOIN usuarios u ON u.id = c.usuario_id ORDER BY u.nome')],
            'pacotes': [dict(r) for r in con.execute('SELECT id, nome FROM pacotes ORDER BY nome')],
            'responsaveis': [dict(r) for r in con.execute("SELECT id, nome FROM usuarios WHERE papel != 'cliente' AND ativo = 1 ORDER BY nome")],
            'fornecedores': [dict(r) for r in con.execute('SELECT id, nome FROM fornecedores ORDER BY nome')],
            'categorias': {t: [(c, ROTULO[c]) for c in cs] for t, cs in CATEGORIAS.items()}}


# ---------------------------------------------------------------- relatórios (a mesma tabela alimenta a tela, o Excel e o PDF)
RELATORIOS = {'resumo': 'Resumo financeiro (DRE simplificada)', 'receber': 'Contas a receber', 'pagar': 'Contas a pagar', 'descontos_reembolsos': 'Descontos e reembolsos',
              'comissoes': 'Comissões', 'parcelamentos': 'Parcelamentos', 'fluxo': 'Fluxo de caixa'}
_SIT = {'pago': 'Pago', 'pendente': 'Pendente', 'vencido': 'Vencido', 'cancelado': 'Cancelado'}


def relatorio(nome, f=None):
    if nome not in RELATORIOS:
        raise ErroValidacao('Relatório inválido.', {'relatorio': 'Use ' + ', '.join(RELATORIOS) + '.'})
    lanc = lambda L: [[l['id'], l['competencia'], l['vencimento'], l['pago_em'] or '', l['descricao'], l['categoria_rotulo'], l['cliente'] or '', l['pacote'] or '', l['responsavel'] or '', _SIT[l['situacao']], l['valor']] for l in L]
    cols = ['Nº', 'Competência', 'Vencimento', 'Pago em', 'Descrição', 'Categoria', 'Cliente', 'Pacote', 'Responsável', 'Situação', 'Valor (R$)']
    r = {'nome': nome, 'titulo': RELATORIOS[nome], 'colunas': cols, 'moeda': [10]}
    if nome == 'resumo':
        i = indicadores(f)
        linhas = [('Faturamento bruto (vendas)', i['faturamento_bruto']), ('(+) Outras receitas', i['receitas_extras']), ('(−) Descontos', -i['descontos']), ('(−) Reembolsos', -i['reembolsos']),
                  ('= Receita líquida', i['receita_liquida']), ('(−) Despesas (inclui comissões)', -i['despesas']), ('= Lucro estimado', i['lucro_estimado']), ('Margem sobre a receita líquida', f"{i['margem']:.1f}%".replace('.', ',')),
                  ('Recebido (dinheiro que entrou)', i['recebido']), ('Pendente a receber', i['pendente']), ('Vencido a receber', i['vencido']), ('Pago (dinheiro que saiu)', i['pago']),
                  ('A pagar pendente', i['a_pagar_pendente']), ('A pagar vencido', i['a_pagar_vencido']), ('Saldo de caixa (recebido − pago)', i['saldo_de_caixa'])]
        r.update(colunas=['Indicador', 'Valor (R$)'], linhas=[list(x) for x in linhas], moeda=[1])
    elif nome in ('receber', 'pagar'):
        L = listar(f, tipo=nome, categorias=[c for c in CATEGORIAS[nome] if c != 'reembolso'])
        r['linhas'] = lanc(L); r['total'] = sum(l['valor'] for l in L if l['situacao'] != 'cancelado')
    elif nome == 'descontos_reembolsos':
        L = [l for l in listar(f) if l['categoria'] in ('desconto', 'reembolso')]
        r['linhas'] = lanc(L); r['total'] = sum(l['valor'] for l in L if l['situacao'] != 'cancelado')
    elif nome == 'comissoes':
        L = listar(f, categorias=['comissao'])
        r['linhas'] = lanc(L); r['total'] = sum(l['valor'] for l in L if l['situacao'] != 'cancelado')
    elif nome == 'parcelamentos':
        P = parcelamentos(f)
        r.update(colunas=['Código', 'Descrição', 'Cliente', 'Tipo', 'Parcelas', 'Pagas', 'Vencidas', 'Total (R$)', 'Pago (R$)', 'Em aberto (R$)', 'Próximo vencimento'], moeda=[7, 8, 9],
                 linhas=[[p['grupo'], p['descricao'], p['cliente'] or '', 'A receber' if p['tipo'] == 'receber' else 'A pagar', p['parcelas'], p['pagas'], p['vencidas'], p['total'], p['pago'], p['em_aberto'], p['proximo_vencimento'] or '—'] for p in P])
    else:
        F = fluxo(f)
        r.update(colunas=['Mês', 'Entradas (R$)', 'Saídas (R$)', 'Entradas previstas (R$)', 'Saídas previstas (R$)', 'Saldo acumulado (R$)'], moeda=[1, 2, 3, 4, 5],
                 linhas=[[m['mes'] + (' (projeção)' if m['projetado'] else ''), m['entradas'], m['saidas'], m['entradas_previstas'], m['saidas_previstas'], m['saldo']] for m in F['meses']])
    r['filtros'] = {k: v for k, v in (f or {}).items() if v}
    return r
