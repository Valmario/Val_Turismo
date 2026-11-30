"""Painel administrativo: permissões por perfil, indicadores, relatórios, financeiro, clientes, usuários da equipe e configurações."""
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado, SemPermissao
from ..validators import Validador, data_iso, hoje
from . import auth_service, cliente_service, crm_service, financeiro_service, pagamento_service, reserva_service

# (id, rótulo, perfis que veem, perfis que alteram). O atendente consulta o cadastro e atende; o admin faz tudo.
SECOES = [
    ('dashboard', 'Dashboard', ('atendente', 'admin'), ()),
    ('clientes', 'Clientes', ('atendente', 'admin'), ('admin',)),
    ('destinos', 'Destinos', ('admin',), ('admin',)),
    ('pacotes', 'Pacotes', ('admin',), ('admin',)),
    ('servicos', 'Serviços', ('admin',), ('admin',)),
    ('reservas', 'Reservas', ('atendente', 'admin'), ('atendente', 'admin')),
    ('orcamentos', 'Orçamentos', ('atendente', 'admin'), ('atendente', 'admin')),
    ('financeiro', 'Financeiro', ('admin',), ('admin',)),
    ('promocoes', 'Marketing', ('admin',), ('admin',)),
    ('avaliacoes', 'Avaliações', ('atendente', 'admin'), ('atendente', 'admin')),
    ('indicacoes', 'Indicações', ('admin',), ('admin',)),
    ('fornecedores', 'Fornecedores', ('admin',), ('admin',)),
    ('atendimento', 'Atendimento', ('atendente', 'admin'), ('atendente', 'admin')),
    ('crm', 'CRM', ('atendente', 'admin'), ('atendente', 'admin')),
    ('relatorios', 'Relatórios', ('admin',), ()),
    ('usuarios', 'Usuários', ('admin',), ('admin',)),
    ('configuracoes', 'Configurações', ('admin',), ('admin',)),
]
SECAO = {s[0]: s for s in SECOES}
# Operações destrutivas ou de cadastro dentro de seções que o atendente também edita continuam só do admin.
SO_ADMIN = {'reservas': ('criar', 'excluir'), 'orcamentos': ('excluir',), 'atendimento': ('excluir',), 'crm': ('excluir',)}


def menu(usuario):
    p = usuario['papel']
    return [{'id': i, 'rotulo': r, 'editar': p in ed, 'so_admin': list(SO_ADMIN.get(i, ())) if p != 'admin' else []} for i, r, ver, ed in SECOES if p in ver]


def exigir(usuario, secao, nivel='ver'):
    if usuario['papel'] not in SECAO[secao][2 if nivel == 'ver' else 3]:
        raise SemPermissao('Seu perfil não tem permissão para esta área.')


# ---- dashboard ----
def _meses(n=12):
    h, m = hoje(), []
    ano, mes = h.year, h.month
    for _ in range(n):
        m.append(f'{ano:04d}-{mes:02d}')
        mes -= 1
        if mes == 0:
            ano, mes = ano - 1, 12
    return m[::-1]


def _serie(con, sql, meses):
    d = {r[0]: r[1] for r in con.execute(sql)}
    return [d.get(m, 0) for m in meses]


def dashboard():
    con = conexao()
    n = lambda sql: con.execute(sql).fetchone()[0]
    meses = _meses()
    por_status = {r[0]: r[1] for r in con.execute('SELECT status, COUNT(*) FROM reservas GROUP BY status')}
    fat = n("SELECT COALESCE(SUM(valor_centavos), 0) FROM pagamentos WHERE status = 'aprovado'")
    return {
        'aviso': 'Dados fictícios de demonstração. O faturamento é a soma de pagamentos simulados aprovados.',
        'indicadores': {
            'clientes': n("SELECT COUNT(*) FROM usuarios WHERE papel = 'cliente'"),
            'clientes_ativos': n("SELECT COUNT(*) FROM usuarios WHERE papel = 'cliente' AND ativo = 1"),
            'reservas': n('SELECT COUNT(*) FROM reservas'), 'reservas_por_status': por_status,
            'orcamentos_pendentes': n("SELECT COUNT(*) FROM orcamentos WHERE status IN ('novo', 'em_contato')"),
            'pacotes': n('SELECT COUNT(*) FROM pacotes'), 'pacotes_ativos': n('SELECT COUNT(*) FROM pacotes WHERE ativo = 1'),
            'faturamento': fat / 100, 'pagamentos_pendentes': n("SELECT COALESCE(SUM(valor_centavos), 0) FROM pagamentos WHERE status = 'pendente'") / 100,
            'solicitacoes_abertas': n("SELECT COUNT(*) FROM solicitacoes WHERE status != 'resolvida'"),
        },
        'meses': meses,
        'mensal': {
            'reservas': _serie(con, "SELECT strftime('%Y-%m', criado_em), COUNT(*) FROM reservas GROUP BY 1", meses),
            'faturamento': [v / 100 for v in _serie(con, "SELECT strftime('%Y-%m', criado_em), SUM(valor_centavos) FROM pagamentos WHERE status = 'aprovado' GROUP BY 1", meses)],
            'orcamentos': _serie(con, "SELECT strftime('%Y-%m', criado_em), COUNT(*) FROM orcamentos GROUP BY 1", meses),
            'clientes': _serie(con, "SELECT strftime('%Y-%m', criado_em), COUNT(*) FROM usuarios WHERE papel = 'cliente' GROUP BY 1", meses),
        },
        'destinos_procurados': [dict(r) for r in con.execute('''
            SELECT d.nome, d.slug,
                   (SELECT COUNT(*) FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id JOIN reservas r ON r.id = i.reserva_id
                    WHERE p.destino_id = d.id AND r.status != 'cancelada') AS reservas,
                   (SELECT COUNT(*) FROM orcamentos o WHERE o.destino_id = d.id) AS orcamentos
            FROM destinos d ORDER BY reservas + orcamentos DESC, d.nome LIMIT 6''')],
        'pacotes_vendidos': [dict(r) for r in con.execute('''
            SELECT p.nome, p.slug, COUNT(*) AS vendas, SUM(r.pessoas) AS viajantes, SUM(i.preco_unitario_centavos * r.pessoas) / 100.0 AS receita
            FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id JOIN reservas r ON r.id = i.reserva_id
            WHERE r.status != 'cancelada' GROUP BY p.id ORDER BY vendas DESC, receita DESC LIMIT 6''')],
    }


# ---- clientes ----
_CLIENTE = '''SELECT c.id, u.id AS usuario_id, u.nome, u.email, u.ativo, u.criado_em, c.telefone, c.cidade, c.endereco, c.data_nascimento, c.emergencia_nome, c.emergencia_telefone,
                     (SELECT COUNT(*) FROM reservas r WHERE r.cliente_id = c.id) AS reservas,
                     (SELECT COUNT(*) FROM orcamentos o WHERE o.cliente_id = c.id) AS orcamentos,
                     (SELECT COUNT(*) FROM solicitacoes s WHERE s.cliente_id = c.id) AS solicitacoes
              FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.papel = 'cliente' '''


def _cliente(row):
    d = dict(row)
    d['ativo'] = bool(d['ativo'])
    return d


def listar_clientes(q=None):
    sql, args = _CLIENTE, []
    if q:
        sql += 'AND (u.nome LIKE ? OR u.email LIKE ? OR c.telefone LIKE ? OR c.cidade LIKE ?) '
        args = [f'%{q.strip()[:60]}%'] * 4
    return [_cliente(r) for r in conexao().execute(sql + 'ORDER BY c.id DESC', args)]


def obter_cliente(cid):
    r = conexao().execute(_CLIENTE + 'AND c.id = ?', (cid,)).fetchone()
    if not r:
        raise NaoEncontrado('Cliente não encontrado.')
    return _cliente(r)


def criar_cliente(dados):
    uid = auth_service.cadastrar(dados)
    return obter_cliente(conexao().execute('SELECT id FROM clientes WHERE usuario_id = ?', (uid,)).fetchone()['id'])


def atualizar_cliente(cid, dados):
    atual = obter_cliente(cid)
    dados = dados if isinstance(dados, dict) else {}
    extra = {k: dados[k] for k in ('ativo', 'nova_senha') if k in dados}
    perfil = {k: v for k, v in dados.items() if k not in extra}
    v = Validador({'nova_senha': dados.get('nova_senha')})
    nova = v.senha('nova_senha') if dados.get('nova_senha') else None
    if 'ativo' in extra and not isinstance(extra['ativo'], bool):
        v.erro('ativo', 'Use true ou false.')
    v.concluir()
    if perfil:
        cliente_service.atualizar_perfil({'id': atual['usuario_id']}, perfil, exigir_senha=False)
    with transacao() as con:
        if 'ativo' in extra:
            con.execute('UPDATE usuarios SET ativo = ? WHERE id = ?', (int(extra['ativo']), atual['usuario_id']))
        if nova:
            con.execute('UPDATE usuarios SET senha_hash = ? WHERE id = ?', (generate_password_hash(nova), atual['usuario_id']))
    return obter_cliente(cid)


def excluir_cliente(cid):
    c = obter_cliente(cid)
    crm = conexao().execute('SELECT (SELECT COUNT(*) FROM crm_oportunidades WHERE cliente_id = ?) + (SELECT COUNT(*) FROM crm_contatos WHERE cliente_id = ?)', (cid, cid)).fetchone()[0]
    if c['reservas'] or c['orcamentos'] or c['solicitacoes'] or crm:
        raise Conflito('Este cliente tem reservas, pedidos, atendimentos ou histórico no CRM. Desative a conta em vez de excluir.')
    with transacao() as con:
        con.execute('DELETE FROM recuperacoes_senha WHERE usuario_id = ?', (c['usuario_id'],))
        con.execute('DELETE FROM usuarios WHERE id = ?', (c['usuario_id'],))  # clientes sai junto (ON DELETE CASCADE)


# ---- reservas, pedidos e atendimento (operações que só o admin faz) ----
def criar_reserva(admin, dados):
    cid = (dados or {}).get('cliente_id')
    linha = isinstance(cid, int) and conexao().execute('SELECT u.id, u.nome, u.email, u.papel FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE c.id = ?', (cid,)).fetchone()
    if not linha:
        raise ErroValidacao('Cliente inválido.', {'cliente_id': 'Escolha um cliente cadastrado.'})
    return reserva_service.criar(dict(linha), dados)  # mesmas regras de preço, vagas e antecedência da reserva feita pelo cliente


def excluir_reserva(rid):
    r = reserva_service.obter({'id': 0, 'papel': 'admin'}, rid)
    if r['status'] not in ('cancelada', 'pendente'):
        raise Conflito('Só reservas pendentes ou canceladas podem ser excluídas. Cancele a reserva primeiro.')
    if conexao().execute("SELECT 1 FROM pagamentos WHERE reserva_id = ? AND status = 'aprovado'", (rid,)).fetchone():
        raise Conflito('A reserva tem pagamento aprovado. Cancele (estorna o pagamento) antes de excluir.')
    with transacao() as con:
        if r['status'] == 'pendente':
            for i in r['itens']:  # devolve as vagas como no cancelamento
                if i['saida_id'] is not None:
                    con.execute('UPDATE saidas SET vagas_disponiveis = vagas_disponiveis + ? WHERE id = ?', (r['pessoas'], i['saida_id']))
        crm_service.ao_excluir_reserva(con, rid)
        financeiro_service.ao_excluir_reserva(con, rid)
        con.execute('UPDATE orcamentos SET reserva_id = NULL WHERE reserva_id = ?', (rid,))
        con.execute('UPDATE solicitacoes SET reserva_id = NULL WHERE reserva_id = ?', (rid,))
        con.execute('DELETE FROM documentos WHERE reserva_id = ?', (rid,))
        con.execute('DELETE FROM pagamentos WHERE reserva_id = ?', (rid,))
        con.execute('DELETE FROM reservas WHERE id = ?', (rid,))  # reserva_itens sai junto (ON DELETE CASCADE)


def excluir_registro(tabela, rid, nome):
    assert tabela in ('orcamentos', 'solicitacoes')  # nome vem do código, nunca da requisição
    with transacao() as con:
        if con.execute(f'DELETE FROM {tabela} WHERE id = ?', (rid,)).rowcount == 0:
            raise NaoEncontrado(f'{nome} não encontrado.')


# ---- financeiro ----
def financeiro(status=None, metodo=None, de=None, ate=None):
    for campo, valor in (('de', de), ('ate', ate)):
        if valor and data_iso(valor) is None:
            raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
    filtros, args = [], []
    for col, valor, opcoes in (('p.status', status, ('pendente', 'aprovado', 'recusado', 'estornado')), ('p.metodo', metodo, ('pix', 'cartao', 'boleto'))):
        if valor:
            if valor not in opcoes:
                raise ErroValidacao('Filtro inválido.', {col.split('.')[1]: 'Use ' + ', '.join(opcoes) + '.'})
            filtros.append(f'{col} = ?'); args.append(valor)
    if de:
        filtros.append('date(p.criado_em) >= ?'); args.append(de)
    if ate:
        filtros.append('date(p.criado_em) <= ?'); args.append(ate)
    onde = ' WHERE ' + ' AND '.join(filtros) if filtros else ''
    con = conexao()
    linhas = con.execute(f'''SELECT p.id, p.reserva_id, p.metodo, p.valor_centavos, p.status, p.codigo_transacao, p.cartao_final, p.criado_em, u.nome AS cliente
                             FROM pagamentos p JOIN reservas r ON r.id = p.reserva_id JOIN clientes c ON c.id = r.cliente_id JOIN usuarios u ON u.id = c.usuario_id
                             {onde} ORDER BY p.id DESC LIMIT 500''', args).fetchall()
    resumo = {s: {'quantidade': 0, 'valor': 0.0} for s in ('aprovado', 'pendente', 'recusado', 'estornado')}
    for r in con.execute(f'SELECT p.status, COUNT(*), SUM(p.valor_centavos) FROM pagamentos p{onde} GROUP BY p.status', args):
        resumo[r[0]] = {'quantidade': r[1], 'valor': r[2] / 100}
    return {'aviso': 'Pagamentos simulados: nenhum dinheiro real é movimentado.', 'resumo': resumo,
            'pagamentos': [{**dict(r), 'valor': r['valor_centavos'] / 100} for r in linhas]}


def alterar_pagamento(admin, pid, status):
    if status not in ('aprovado', 'recusado', 'estornado'):
        raise ErroValidacao('Status inválido.', {'status': 'Use aprovado, recusado ou estornado.'})
    if status == 'estornado':
        with transacao() as con:
            if con.execute("UPDATE pagamentos SET status = 'estornado' WHERE id = ? AND status = 'aprovado'", (pid,)).rowcount == 0:
                raise Conflito('Só pagamentos aprovados podem ser estornados.')
            financeiro_service.sincronizar_reserva(con, con.execute('SELECT reserva_id FROM pagamentos WHERE id = ?', (pid,)).fetchone()['reserva_id'])
        return pagamento_service.obter(admin, pid)
    return pagamento_service.resolver_boleto(admin, pid, status)


# ---- relatórios (a tela baixa o CSV a partir deste JSON) ----
def relatorio(tipo, de=None, ate=None):
    for campo, valor in (('de', de), ('ate', ate)):
        if valor and data_iso(valor) is None:
            raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
    periodo = lambda col: (' AND date(%s) >= ?' % col if de else '') + (' AND date(%s) <= ?' % col if ate else '')
    args = [x for x in (de, ate) if x]
    con = conexao()
    if tipo == 'vendas':
        sql = f'''SELECT r.id, r.criado_em, u.nome, r.status, r.pessoas, (SELECT group_concat(p.nome, ' + ') FROM reserva_itens i JOIN pacotes p ON p.id = i.pacote_id WHERE i.reserva_id = r.id),
                         r.valor_total_centavos / 100.0 FROM reservas r JOIN clientes c ON c.id = r.cliente_id JOIN usuarios u ON u.id = c.usuario_id
                  WHERE 1 = 1{periodo('r.criado_em')} ORDER BY r.id DESC'''
        r = ('Vendas (reservas)', ['Reserva', 'Data', 'Cliente', 'Status', 'Pessoas', 'Pacotes', 'Valor (R$)'], 6)
    elif tipo == 'financeiro':
        sql = f'''SELECT p.id, p.criado_em, p.reserva_id, u.nome, p.metodo, p.status, p.valor_centavos / 100.0
                  FROM pagamentos p JOIN reservas r ON r.id = p.reserva_id JOIN clientes c ON c.id = r.cliente_id JOIN usuarios u ON u.id = c.usuario_id
                  WHERE 1 = 1{periodo('p.criado_em')} ORDER BY p.id DESC'''
        r = ('Financeiro (pagamentos simulados)', ['Pagamento', 'Data', 'Reserva', 'Cliente', 'Forma', 'Status', 'Valor (R$)'], 6)
    elif tipo == 'clientes':
        sql = f'''SELECT c.id, u.criado_em, u.nome, u.email, c.telefone, c.cidade, CASE u.ativo WHEN 1 THEN 'Ativo' ELSE 'Desativado' END,
                         (SELECT COUNT(*) FROM reservas r WHERE r.cliente_id = c.id)
                  FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.papel = 'cliente'{periodo('u.criado_em')} ORDER BY c.id DESC'''
        r = ('Clientes', ['Código', 'Cadastro', 'Nome', 'E-mail', 'Telefone', 'Cidade', 'Situação', 'Reservas'], None)
    elif tipo == 'orcamentos':
        sql = f'''SELECT o.id, o.criado_em, o.nome, o.telefone, o.servico, COALESCE(d.nome, ''), o.status, COALESCE(o.valor_estimado_centavos, 0) / 100.0
                  FROM orcamentos o LEFT JOIN destinos d ON d.id = o.destino_id WHERE 1 = 1{periodo('o.criado_em')} ORDER BY o.id DESC'''
        r = ('Orçamentos', ['Pedido', 'Data', 'Nome', 'Telefone', 'Serviço', 'Destino', 'Status', 'Valor estimado (R$)'], 7)
    elif tipo == 'pacotes':
        sql = f'''SELECT p.nome, d.nome, COUNT(i.id), COALESCE(SUM(r.pessoas), 0), COALESCE(SUM(i.preco_unitario_centavos * r.pessoas), 0) / 100.0
                  FROM pacotes p JOIN destinos d ON d.id = p.destino_id
                  LEFT JOIN reserva_itens i ON i.pacote_id = p.id LEFT JOIN reservas r ON r.id = i.reserva_id AND r.status != 'cancelada'{periodo('r.criado_em')}
                  GROUP BY p.id ORDER BY 3 DESC, p.nome'''
        r = ('Desempenho dos pacotes', ['Pacote', 'Destino', 'Reservas', 'Viajantes', 'Receita (R$)'], 4)
    else:
        raise NaoEncontrado('Relatório inexistente.')
    titulo, colunas, soma = r
    linhas = [list(x) for x in con.execute(sql, args)]
    return {'titulo': titulo, 'colunas': colunas, 'linhas': linhas, 'total': round(sum(l[soma] for l in linhas), 2) if soma is not None else None,
            'aviso': 'Dados fictícios de demonstração.'}


# ---- equipe (usuários com acesso ao painel) ----
def listar_equipe():
    return [{**dict(r), 'ativo': bool(r['ativo'])} for r in conexao().execute("SELECT id, nome, email, papel, ativo, criado_em FROM usuarios WHERE papel != 'cliente' ORDER BY id")]


def _equipe(uid):
    r = conexao().execute("SELECT id, nome, email, papel, ativo, criado_em FROM usuarios WHERE id = ? AND papel != 'cliente'", (uid,)).fetchone()
    if not r:
        raise NaoEncontrado('Usuário da equipe não encontrado.')
    return {**dict(r), 'ativo': bool(r['ativo'])}


def criar_usuario(dados):
    v = Validador(dados)
    nome, email, senha, papel = v.texto('nome', 2, 100), v.email(), v.senha(), v.escolha('papel', ('atendente', 'admin'))
    v.concluir()
    try:
        with transacao() as con:
            uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?,?,?,?)', (nome, email, generate_password_hash(senha), papel)).lastrowid
    except sqlite3.IntegrityError:
        raise Conflito('Já existe uma conta com este e-mail.', {'email': 'E-mail já cadastrado.'})
    return _equipe(uid)


def atualizar_usuario(admin, uid, dados):
    atual = _equipe(uid)
    dados = dados if isinstance(dados, dict) else {}
    v = Validador({**atual, **dados})
    nome, email, papel = v.texto('nome', 2, 100), v.email(), v.escolha('papel', ('atendente', 'admin'))
    nova = v.senha('nova_senha') if dados.get('nova_senha') else None
    if not isinstance(v.dados.get('ativo'), bool):
        v.erro('ativo', 'Use true ou false.')
    v.concluir()
    if uid == admin['id'] and (papel != atual['papel'] or v.dados['ativo'] != atual['ativo']):
        raise SemPermissao('Você não pode mudar o seu próprio perfil nem desativar a própria conta.')
    try:
        with transacao() as con:
            con.execute('UPDATE usuarios SET nome = ?, email = ?, papel = ?, ativo = ? WHERE id = ?', (nome, email, papel, int(v.dados['ativo']), uid))
            if nova:
                con.execute('UPDATE usuarios SET senha_hash = ? WHERE id = ?', (generate_password_hash(nova), uid))
    except sqlite3.IntegrityError:
        raise Conflito('Já existe uma conta com este e-mail.', {'email': 'E-mail já cadastrado.'})
    return _equipe(uid)


def excluir_usuario(admin, uid):
    _equipe(uid)
    if uid == admin['id']:
        raise SemPermissao('Você não pode excluir a própria conta.')
    with transacao() as con:
        con.execute('DELETE FROM recuperacoes_senha WHERE usuario_id = ?', (uid,))
        con.execute('DELETE FROM usuarios WHERE id = ?', (uid,))


# ---- configurações da agência ----
CONFIG_PADRAO = {'agencia_nome': 'Val Turismos', 'telefone': '(85) 3000-0000', 'email': 'contato@valturismo.example',
                 'endereco': 'Av. Beira Mar, 1500, Meireles, Fortaleza - CE (endereço fictício)', 'horario': 'Seg a sex, 8h às 18h',
                 'aviso_painel': 'Projeto de estudo: todos os dados são fictícios.'}


def configuracoes():
    return {**CONFIG_PADRAO, **{r['chave']: r['valor'] for r in conexao().execute('SELECT chave, valor FROM configuracoes')}}


def salvar_configuracoes(dados):
    if not isinstance(dados, dict) or not dados:
        raise ErroValidacao('Nada para salvar.', {'corpo': 'Envie pelo menos uma configuração.'})
    v = Validador(dados)
    novos = {}
    for chave in dados:
        if chave not in CONFIG_PADRAO:
            v.erro(chave, 'Configuração desconhecida.')
        else:
            novos[chave] = v.texto(chave, 1, 160)
    v.concluir()
    with transacao() as con:
        for k, val in novos.items():
            con.execute('INSERT INTO configuracoes (chave, valor) VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor', (k, val))
    return configuracoes()
