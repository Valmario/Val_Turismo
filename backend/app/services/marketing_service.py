"""Marketing e promoções (demonstrativo): campanhas, cupons usados no simulador e indicadores de visualização, solicitação e conversão.

Nada aqui depende de ferramenta externa: as métricas são eventos gravados no próprio banco. Os valores de dinheiro ficam em centavos no banco e em reais na API.
"""
import re
import sqlite3
from datetime import timedelta

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador, data_iso, hoje
from .catalogo_service import listar_pacotes

TIPOS = {'promocao': 'Promoção', 'cupom': 'Cupom de desconto', 'sazonal': 'Campanha sazonal', 'relampago': 'Oferta relâmpago', 'destaque': 'Pacote em destaque'}
CORES = ('azul', 'laranja', 'verde', 'roxo')
DESCONTOS = ('nenhum', 'percentual', 'fixo')
MAX_PERCENTUAL, MAX_RELAMPAGO_DIAS = 70, 7
BASE = '''SELECT c.*, p.slug AS pacote_slug, p.nome AS pacote, d.slug AS destino_slug, d.nome AS destino
          FROM campanhas c LEFT JOIN pacotes p ON p.id = c.pacote_id LEFT JOIN destinos d ON d.id = c.destino_id'''


def _situacao(c):
    if c['status'] != 'publicada':
        return c['status']
    h = hoje().isoformat()
    if c['fim'] < h:
        return 'expirada'
    if c['inicio'] > h:
        return 'agendada'
    return 'esgotada' if c['limite_uso'] and c['usos'] >= c['limite_uso'] else 'ativa'


def rotulo_desconto(c):
    if c['desconto_tipo'] == 'percentual':
        return f"{c['desconto_valor']}% de desconto"
    if c['desconto_tipo'] == 'fixo':
        return f"R$ {c['desconto_valor'] // 100:,}".replace(',', '.') + ' de desconto'
    return ''


def _saida(linha):
    c = dict(linha)
    c['situacao'] = _situacao(c)
    c['desconto'] = c['desconto_valor'] if c['desconto_tipo'] == 'percentual' else c['desconto_valor'] / 100 if c['desconto_tipo'] == 'fixo' else 0
    c['minimo'] = c.pop('minimo_centavos') / 100
    c['teto'] = c.pop('teto_centavos') / 100 if c['teto_centavos'] else None
    c['rotulo_desconto'] = rotulo_desconto(c)
    c['tipo_rotulo'] = TIPOS[c['tipo']]
    for k in ('banner', 'publica'):
        c[k] = bool(c[k])
    return c


def _contadores(con):
    r = {}
    for e in con.execute('SELECT campanha_id, tipo, COUNT(*) n FROM campanha_eventos GROUP BY campanha_id, tipo'):
        r.setdefault(e['campanha_id'], {})[e['tipo']] = e['n']
    return r


def listar(status=None, tipo=None, q=None):
    if status not in (None, '', 'rascunho', 'publicada', 'encerrada', 'ativa', 'agendada', 'esgotada', 'expirada'):
        raise ErroValidacao('Situação inválida.', {'status': 'Use rascunho, ativa, agendada, esgotada, expirada ou encerrada.'})
    if tipo not in (None, '') + tuple(TIPOS):
        raise ErroValidacao('Tipo inválido.', {'tipo': 'Use ' + ', '.join(TIPOS) + '.'})
    con = conexao()
    cont = _contadores(con)
    saida = []
    for linha in con.execute(BASE + ' ORDER BY c.id DESC'):
        c = _saida(linha)
        ev = cont.get(c['id'], {})
        c.update(visualizacoes=ev.get('visualizacao', 0), solicitacoes=ev.get('solicitacao', 0), conversoes=ev.get('conversao', 0))
        if tipo and c['tipo'] != tipo or status and status not in (c['situacao'], c['status']):
            continue
        if q and q.strip().lower() not in f"{c['titulo']} {c['codigo'] or ''} {c['destino'] or ''} {c['pacote'] or ''}".lower():
            continue
        saida.append(c)
    return saida


def obter(cid):
    linha = conexao().execute(BASE + ' WHERE c.id = ?', (cid,)).fetchone()
    if not linha:
        raise NaoEncontrado('Campanha não encontrada.')
    return _saida(linha)


def _numero(v, campo, minimo, maximo, obrigatorio=False):
    d = v.dados.get(campo)
    if d in (None, ''):
        if obrigatorio:
            v.erro(campo, 'Campo obrigatório.')
        return None
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not minimo <= d <= maximo:
        v.erro(campo, f'Informe um valor entre {minimo} e {maximo}.')
        return None
    return d


def _referencia(con, v, campo, tabela):
    slug = v.dados.get(campo)
    if not slug:
        return None
    linha = con.execute(f'SELECT id FROM {tabela} WHERE slug = ?', (slug,)).fetchone()  # nome da tabela vem do código, nunca do cliente
    if not linha:
        v.erro(campo, 'Não encontrado.')
    return linha['id'] if linha else None


def _validar(con, d, usos=0):
    v = Validador(d)
    tipo = v.escolha('tipo', tuple(TIPOS))
    titulo = v.texto('titulo', 3, 80)
    descricao = v.texto('descricao', 1, 300, obrigatorio=False) or ''
    codigo = (v.texto('codigo', 3, 20, obrigatorio=False) or '').upper() or None
    if codigo and not re.fullmatch(r'[A-Z0-9]{3,20}', codigo):
        v.erro('codigo', 'Use só letras e números, sem espaços.')
    if tipo == 'cupom' and not codigo:
        v.erro('codigo', 'Todo cupom precisa de um código.')
    dtipo = v.escolha('desconto_tipo', DESCONTOS)
    valor = 0
    if dtipo == 'percentual':
        valor = _numero(v, 'desconto', 1, MAX_PERCENTUAL, True)
        if valor is not None and valor != int(valor):
            v.erro('desconto', 'Use um percentual inteiro.')
        valor = int(valor) if valor is not None else 0
    elif dtipo == 'fixo':
        valor = round((_numero(v, 'desconto', 5, 5000, True) or 0) * 100)
    elif (codigo or tipo == 'cupom') and dtipo:
        v.erro('desconto_tipo', 'Um cupom precisa de desconto percentual ou em reais.')
    minimo = round((_numero(v, 'minimo', 0, 100000) or 0) * 100)
    teto = round(_numero(v, 'teto', 1, 100000) * 100) if dtipo == 'percentual' and _numero(v, 'teto', 1, 100000) else None
    ini, fim = data_iso(d.get('inicio')), data_iso(d.get('fim'))
    if not ini:
        v.erro('inicio', 'Use a data no formato AAAA-MM-DD.')
    if not fim or ini and fim < ini:
        v.erro('fim', 'O encerramento não pode ser antes do início.')
    elif tipo == 'relampago' and (fim - ini).days >= MAX_RELAMPAGO_DIAS:
        v.erro('fim', f'Ofertas relâmpago duram no máximo {MAX_RELAMPAGO_DIAS} dias.')
    limite = _numero(v, 'limite_uso', 1, 100000)
    if limite is not None and limite != int(limite):
        v.erro('limite_uso', 'Use um número inteiro.')
    elif limite is not None and limite < usos:
        v.erro('limite_uso', f'Esta campanha já teve {usos} usos; o limite não pode ser menor.')
    pacote_id, destino_id = _referencia(con, v, 'pacote_slug', 'pacotes'), _referencia(con, v, 'destino_slug', 'destinos')
    if pacote_id and destino_id:
        v.erro('destino_slug', 'Escolha um pacote OU um destino, não os dois.')
    if tipo == 'destaque' and not pacote_id:
        v.erro('pacote_slug', 'Um pacote em destaque precisa de um pacote.')
    flags = {}
    for k in ('banner', 'publica'):
        if not isinstance(d.get(k, k == 'publica'), bool):
            v.erro(k, 'Use verdadeiro ou falso.')
        flags[k] = int(bool(d.get(k, k == 'publica')))
    cor = v.escolha('banner_cor', CORES)
    v.concluir()
    return {'tipo': tipo, 'titulo': titulo, 'descricao': descricao, 'codigo': codigo, 'desconto_tipo': dtipo, 'desconto_valor': valor, 'minimo_centavos': minimo,
            'teto_centavos': teto, 'inicio': ini.isoformat(), 'fim': fim.isoformat(), 'limite_uso': int(limite) if limite else None, 'pacote_id': pacote_id,
            'destino_id': destino_id, 'banner_cor': cor, **flags}


def _gravar(c, cid=None):
    cols = list(c)
    try:
        with transacao() as con:
            if cid is None:
                return con.execute(f"INSERT INTO campanhas ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(c.values())).lastrowid
            con.execute(f"UPDATE campanhas SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*c.values(), cid))  # colunas vêm só do validador
            return cid
    except sqlite3.IntegrityError:
        raise Conflito('Já existe uma campanha com este título ou código.', {'titulo': 'Título ou código já usado.', 'codigo': 'Título ou código já usado.'})


def criar(dados):
    base = {'tipo': 'promocao', 'desconto_tipo': 'nenhum', 'banner_cor': 'azul', **(dados if isinstance(dados, dict) else {})}
    return obter(_gravar(_validar(conexao(), base)))


def _entrada(c):
    """A campanha no mesmo formato que a API recebe, para mesclar com a edição parcial."""
    return {'tipo': c['tipo'], 'titulo': c['titulo'], 'descricao': c['descricao'], 'codigo': c['codigo'], 'desconto_tipo': c['desconto_tipo'], 'desconto': c['desconto'],
            'minimo': c['minimo'], 'teto': c['teto'], 'inicio': c['inicio'], 'fim': c['fim'], 'limite_uso': c['limite_uso'], 'pacote_slug': c['pacote_slug'],
            'destino_slug': c['destino_slug'], 'banner': c['banner'], 'banner_cor': c['banner_cor'], 'publica': c['publica']}


def atualizar(cid, dados):
    atual = obter(cid)
    if atual['status'] == 'encerrada':
        raise Conflito('Campanha encerrada não pode ser editada.')
    enviado = {k: v for k, v in (dados if isinstance(dados, dict) else {}).items() if k in _entrada(atual)}
    if not enviado:
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie algum campo da campanha.'})
    _gravar(_validar(conexao(), {**_entrada(atual), **enviado}, atual['usos']), cid)
    return obter(cid)


def publicar(cid):
    c = obter(cid)
    if c['status'] != 'rascunho':
        raise Conflito('Só um rascunho pode ser publicado.')
    if c['fim'] < hoje().isoformat():
        raise ErroValidacao('A data de encerramento já passou.', {'fim': 'Ajuste o encerramento antes de publicar.'})
    with transacao() as con:
        con.execute("UPDATE campanhas SET status = 'publicada' WHERE id = ?", (cid,))
    return obter(cid)


def encerrar(cid):
    if obter(cid)['status'] != 'publicada':
        raise Conflito('Só uma campanha publicada pode ser encerrada.')
    with transacao() as con:
        con.execute("UPDATE campanhas SET status = 'encerrada' WHERE id = ?", (cid,))
    return obter(cid)


def excluir(cid):
    if obter(cid)['usos']:
        raise Conflito('Esta campanha já foi usada. Encerre-a em vez de excluir, para manter o histórico.')
    with transacao() as con:
        con.execute('DELETE FROM campanhas WHERE id = ?', (cid,))


# ---- área pública ----
def publicas(destino=None, tipo=None):
    """Campanhas publicadas, listadas e dentro do período, com o pacote já resolvido para os cards."""
    pacotes = {p['slug']: p for p in listar_pacotes()}
    saida = []
    for linha in conexao().execute(BASE + " WHERE c.status = 'publicada' AND c.publica = 1 AND c.inicio <= ? AND c.fim >= ? ORDER BY c.fim, c.id", (hoje().isoformat(),) * 2):
        c = _saida(linha)
        if tipo and c['tipo'] != tipo or destino and destino not in (c['destino_slug'], pacotes.get(c['pacote_slug'], {}).get('destino_slug')):
            continue
        p = pacotes.get(c['pacote_slug'])
        if c['pacote_slug'] and not p:
            continue  # pacote desativado: a campanha some do site
        saida.append({'id': c['id'], 'tipo': c['tipo'], 'tipo_rotulo': c['tipo_rotulo'], 'titulo': c['titulo'], 'descricao': c['descricao'], 'codigo': c['codigo'],
                      'rotulo_desconto': c['rotulo_desconto'], 'minimo': c['minimo'], 'teto': c['teto'], 'inicio': c['inicio'], 'fim': c['fim'], 'situacao': c['situacao'],
                      'restantes': c['limite_uso'] - c['usos'] if c['limite_uso'] else None, 'banner': c['banner'], 'banner_cor': c['banner_cor'],
                      'destino': {'slug': c['destino_slug'], 'nome': c['destino']} if c['destino_slug'] else None,
                      'pacote': {k: p[k] for k in ('slug', 'nome', 'capa', 'preco', 'destino', 'destino_slug', 'dias', 'noites')} if p else None})
    return saida


def registrar_visualizacoes(ids):
    if not isinstance(ids, list) or not ids or len(ids) > 20 or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
        raise ErroValidacao('Envie de 1 a 20 números de campanha.', {'ids': 'Lista inválida.'})
    from .orcamento_service import _limitar  # import tardio: orcamento_service também usa este módulo
    _limitar('vista')
    with transacao() as con:
        for cid in set(ids):  # só conta campanha publicada e listada: rascunho e cupom privado não aparecem no site
            con.execute("""INSERT INTO campanha_eventos (campanha_id, tipo) SELECT id, 'visualizacao' FROM campanhas
                           WHERE id = ? AND status = 'publicada' AND publica = 1""", (cid,))
    return {'ok': True}


# ---- cupom no simulador ----
def cupom(codigo):
    """Cupom válido hoje, ou erro explicando por quê não vale. Rascunho se comporta como código inexistente."""
    c = conexao().execute(BASE + ' WHERE c.codigo = ?', ((codigo or '').strip().upper(),)).fetchone()
    if not c or c['status'] == 'rascunho':
        raise ErroValidacao('Cupom inválido.', {'cupom': 'Cupom não encontrado. Confira o código.'})
    c = _saida(c)
    if c['desconto_tipo'] == 'nenhum':
        raise ErroValidacao('Cupom inválido.', {'cupom': 'Este código não dá desconto.'})
    motivo = {'encerrada': 'Esta campanha foi encerrada.', 'expirada': f"Este cupom expirou em {c['fim'][8:]}/{c['fim'][5:7]}.", 'esgotada': 'Este cupom esgotou.',
              'agendada': f"Este cupom vale a partir de {c['inicio'][8:]}/{c['inicio'][5:7]}."}.get(c['situacao'])
    if motivo:
        raise ErroValidacao('Cupom indisponível.', {'cupom': motivo})
    return c


def avaliar(c, total, pacote_slug, destino_slug):
    """Desconto do cupom `c` sobre um total em reais, para um pacote/destino. Devolve se vale, o desconto e o total final."""
    motivo = None
    if c['pacote_slug'] and pacote_slug != c['pacote_slug']:
        motivo = f"Cupom válido só para o pacote {c['pacote']}."
    elif c['destino_slug'] and destino_slug != c['destino_slug']:
        motivo = f"Cupom válido só para viagens a {c['destino']}."
    elif total < c['minimo']:
        motivo = f"Cupom válido para viagens a partir de R$ {c['minimo']:,.0f}.".replace(',', '.')
    if motivo:
        return {'aplicavel': False, 'desconto': 0, 'total_final': total, 'motivo': motivo}
    d = round(total * c['desconto'] / 100) if c['desconto_tipo'] == 'percentual' else round(c['desconto'])
    if c['desconto_tipo'] == 'percentual' and c['teto']:
        d = min(d, round(c['teto']))
    d = min(d, total)
    return {'aplicavel': True, 'desconto': d, 'total_final': total - d, 'motivo': None}


def reservar_uso(cid):
    """Consome um uso do cupom de forma atômica, respeitando o limite mesmo com pedidos simultâneos."""
    with transacao() as con:
        ok = con.execute("UPDATE campanhas SET usos = usos + 1 WHERE id = ? AND status = 'publicada' AND (limite_uso IS NULL OR usos < limite_uso)", (cid,)).rowcount
    if not ok:
        raise Conflito('Este cupom esgotou.', {'cupom': 'Este cupom esgotou.'})


def devolver_uso(cid):
    with transacao() as con:
        con.execute('UPDATE campanhas SET usos = MAX(usos - 1, 0) WHERE id = ?', (cid,))


def registrar_solicitacao(oid, c, desconto):
    with transacao() as con:
        con.execute('UPDATE orcamentos SET campanha_id = ?, cupom_codigo = ?, desconto_centavos = ? WHERE id = ?', (c['id'], c['codigo'], desconto * 100, oid))
        con.execute("INSERT OR IGNORE INTO campanha_eventos (campanha_id, tipo, orcamento_id) VALUES (?, 'solicitacao', ?)", (c['id'], oid))


def registrar_conversao(con, orcamento_id):
    """Chamado quando o pedido muda de status: um pedido com cupom que fecha conta uma conversão (uma só vez)."""
    con.execute("""INSERT OR IGNORE INTO campanha_eventos (campanha_id, tipo, orcamento_id)
                   SELECT campanha_id, 'conversao', id FROM orcamentos WHERE id = ? AND campanha_id IS NOT NULL AND status = 'fechado'""", (orcamento_id,))


# ---- indicadores ----
def _taxa(a, b):
    return round(100 * a / b, 1) if b else 0.0


def indicadores(de=None, ate=None):
    for campo, valor in (('de', de), ('ate', ate)):
        if valor and data_iso(valor) is None:
            raise ErroValidacao('Data inválida.', {campo: 'Use AAAA-MM-DD.'})
    con = conexao()
    filtro, args = '', []
    if de:
        filtro += ' AND date(quando) >= ?'; args.append(de)
    if ate:
        filtro += ' AND date(quando) <= ?'; args.append(ate)
    ev = {}
    for e in con.execute(f'SELECT campanha_id, tipo, COUNT(*) n FROM campanha_eventos WHERE 1 = 1{filtro} GROUP BY campanha_id, tipo', args):
        ev.setdefault(e['campanha_id'], {})[e['tipo']] = e['n']
    campanhas, tipos = [], {t: {'visualizacoes': 0, 'solicitacoes': 0, 'conversoes': 0} for t in TIPOS}
    for linha in con.execute(BASE + ' ORDER BY c.id'):
        c = _saida(linha)
        e = ev.get(c['id'], {})
        v, s, k = e.get('visualizacao', 0), e.get('solicitacao', 0), e.get('conversao', 0)
        for chave, n in (('visualizacoes', v), ('solicitacoes', s), ('conversoes', k)):
            tipos[c['tipo']][chave] += n
        campanhas.append({'id': c['id'], 'titulo': c['titulo'], 'tipo': c['tipo'], 'tipo_rotulo': c['tipo_rotulo'], 'situacao': c['situacao'], 'codigo': c['codigo'],
                          'visualizacoes': v, 'solicitacoes': s, 'conversoes': k, 'taxa_solicitacao': _taxa(s, v), 'taxa_conversao': _taxa(k, s), 'usos': c['usos'], 'limite_uso': c['limite_uso']})
    campanhas.sort(key=lambda c: (-c['visualizacoes'], c['id']))
    tv, ts, tk = (sum(c[k] for c in campanhas) for k in ('visualizacoes', 'solicitacoes', 'conversoes'))
    h = hoje()
    meses = []
    ano, mes = h.year, h.month
    for _ in range(6):
        meses.append(f'{ano:04d}-{mes:02d}')
        ano, mes = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    meses.reverse()
    serie = {t: {m: n for m, n in con.execute(f"SELECT strftime('%Y-%m', quando), COUNT(*) FROM campanha_eventos WHERE tipo = ?{filtro} GROUP BY 1", (t, *args))}
             for t in ('visualizacao', 'solicitacao', 'conversao')}
    return {'aviso': 'Indicadores demonstrativos: visualizações, solicitações e conversões da carga inicial são fictícias e se somam às geradas pelo uso real do site.',
            'resumo': {'campanhas_ativas': sum(c['situacao'] == 'ativa' for c in campanhas), 'campanhas': len(campanhas), 'visualizacoes': tv, 'solicitacoes': ts, 'conversoes': tk,
                       'taxa_solicitacao': _taxa(ts, tv), 'taxa_conversao': _taxa(tk, ts), 'cupons_usados': sum(c['usos'] for c in campanhas)},
            'por_campanha': campanhas, 'por_tipo': [{'tipo': t, 'rotulo': TIPOS[t], **n} for t, n in tipos.items()],
            'meses': meses, 'serie': {k: [s.get(m, 0) for m in meses] for k, s in serie.items()}}
