"""Administração dos serviços avulsos (voos, hotéis e veículos, todos demonstrativos): leitura e cadastro, edição e exclusão pelo admin."""
import json
import re
import sqlite3

from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador
from .catalogo_service import _sem_acento, _slug
from .destino_service import _lista

HORA = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')
CATEGORIAS_VEICULO = ('economico', 'compacto', 'sedan', 'suv', 'minivan', 'executivo')


def _hora(v, campo):
    s = v.dados.get(campo)
    if not isinstance(s, str) or not HORA.match(s):
        v.erro(campo, 'Use o formato HH:MM, por exemplo 06:40.')
        return None
    return s


def _t(minimo, maximo):
    def f(s):
        if not isinstance(s, str) or not minimo <= len(s.strip()) <= maximo:
            raise ValueError(f'texto de {minimo} a {maximo} caracteres')
        return s.strip()
    return f


def _i(minimo, maximo):
    def f(s):
        try:
            n = int(s)
        except (TypeError, ValueError):
            raise ValueError('número inteiro')
        if isinstance(s, bool) or not minimo <= n <= maximo:
            raise ValueError(f'número de {minimo} a {maximo}')
        return n
    return f


def _linhas(v, campo, spec, dica, minimo, maximo):
    """Lista de itens com vários campos. A tela envia um item por linha, com partes separadas por | (a API também aceita objetos)."""
    bruto = v.dados.get(campo)
    itens = [l for l in bruto.splitlines() if l.strip()] if isinstance(bruto, str) else bruto
    if not isinstance(itens, list) or not minimo <= len(itens) <= maximo:
        v.erro(campo, f'Informe de {minimo} a {maximo} itens. {dica}')
        return None
    saida = []
    for n, item in enumerate(itens, 1):
        if isinstance(item, str):
            partes = [p.strip() for p in item.split('|')]
            item = dict(zip([k for k, _ in spec], partes)) if len(partes) == len(spec) else None
        try:
            if not isinstance(item, dict):
                raise ValueError(dica)
            saida.append({k: f(item.get(k)) for k, f in spec})
        except ValueError as e:
            v.erro(campo, f'Item {n}: {e}. {dica}')
            return None
    return saida


def _ativo(v):
    return 1 if v.escolha('ativo', (True, False)) else 0


def _voo(d):
    v = Validador(d)
    c = {'companhia': v.texto('companhia', 3, 40), 'numero': v.texto('numero', 3, 10), 'origem': v.texto('origem', 2, 40), 'destino': v.texto('destino', 2, 40),
         'partida': _hora(v, 'partida'), 'chegada': _hora(v, 'chegada'), 'escalas': v.inteiro('escalas', 0, 2),
         'escalas_info': v.texto('escalas_info', 3, 120, obrigatorio=False) or '', 'bagagem': v.texto('bagagem', 3, 120, obrigatorio=False) or '',
         'preco_centavos': (v.inteiro('preco', 50, 20000) or 0) * 100 or None, 'ativo': _ativo(v)}
    if c['origem'] and c['destino'] and _sem_acento(c['origem']) == _sem_acento(c['destino']):
        v.erro('destino', 'Origem e destino precisam ser diferentes.')
    if c['escalas'] and not c['escalas_info']:
        v.erro('escalas_info', 'Descreva a escala.')
    v.concluir()
    return c


def _hotel(d):
    v = Validador(d)
    c = {'nome': v.texto('nome', 3, 80), 'localizacao': v.texto('localizacao', 5, 120), 'categoria': v.inteiro('categoria', 1, 5),
         'comodidades': json.dumps(_lista(v, 'comodidades', 12), ensure_ascii=False),
         'quartos': json.dumps(_linhas(v, 'quartos', (('tipo', _t(3, 40)), ('capacidade', _i(1, 8)), ('diaria', _i(50, 20000))),
                                       'Use: Tipo | pessoas | diária em R$', 1, 6), ensure_ascii=False),
         'avaliacoes': json.dumps(_linhas(v, 'avaliacoes', (('autor', _t(2, 40)), ('nota', _i(1, 10)), ('texto', _t(5, 160))),
                                          'Use: Autor | nota de 1 a 10 | comentário', 0, 6), ensure_ascii=False), 'ativo': _ativo(v)}
    dest = v.texto('destino_slug', 2, 60)
    v.concluir()
    c['destino_slug'] = dest
    return c


def _veiculo(d):
    v = Validador(d)
    c = {'categoria': v.escolha('categoria', CATEGORIAS_VEICULO), 'modelo': v.texto('modelo', 3, 60), 'cidade': v.texto('cidade', 2, 40),
         'locais': json.dumps(_lista(v, 'locais', 6), ensure_ascii=False), 'passageiros': v.inteiro('passageiros', 1, 9), 'malas': v.inteiro('malas', 0, 8),
         'cambio': v.escolha('cambio', ('manual', 'automatico')), 'diaria_centavos': (v.inteiro('diaria', 30, 3000) or 0) * 100 or None,
         'condicoes': v.texto('condicoes', 10, 400), 'ativo': _ativo(v)}
    v.concluir()
    return c


def _roteiro(d):
    v = Validador(d)
    c = {'dia': v.inteiro('dia', 0, 30), 'tipo': v.escolha('tipo', ('atividade', 'passeio', 'ponto', 'refeicao', 'traslado', 'info')),
         'titulo': v.texto('titulo', 2, 80), 'local': v.texto('local', 2, 80, obrigatorio=False) or '', 'endereco': v.texto('endereco', 3, 160, obrigatorio=False) or '',
         'descricao': v.texto('descricao', 2, 400, obrigatorio=False) or ''}
    hora = d.get('horario') or ''
    if hora and not HORA.match(str(hora)):
        v.erro('horario', 'Use o formato HH:MM, por exemplo 09:30, ou deixe em branco.')
    c['horario'] = hora
    pacote = v.texto('pacote_slug', 2, 80)
    v.concluir()
    c['pacote_slug'] = pacote
    return c


def _documento(d):
    v = Validador(d)
    c = {'reserva': v.inteiro('reserva', 1, 10**9), 'titulo': v.texto('titulo', 3, 80), 'conteudo': v.texto('conteudo', 5, 1000)}
    v.concluir()
    c['reserva_id'] = c.pop('reserva')
    return c


def _num(v, campo, minimo, maximo):
    x = v.dados.get(campo)
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not minimo <= x <= maximo:
        v.erro(campo, f'Informe um número entre {minimo} e {maximo}.')
        return None
    return float(x)


def _ponto(d):
    v = Validador(d)
    c = {'nome': v.texto('nome', 3, 80), 'categoria': v.escolha('categoria', ('praia', 'restaurante', 'parque', 'ponto_turistico', 'aeroporto', 'rodoviaria')),
         'regiao': v.escolha('regiao', ('ceara', 'nordeste', 'brasil', 'exterior')), 'latitude': _num(v, 'latitude', -90, 90), 'longitude': _num(v, 'longitude', -180, 180),
         'endereco': v.texto('endereco', 3, 160, obrigatorio=False) or '', 'descricao': v.texto('descricao', 3, 400, obrigatorio=False) or '', 'info': v.texto('info', 3, 400, obrigatorio=False) or ''}
    pub = d.get('publicado', True)
    if not isinstance(pub, bool):
        v.erro('publicado', 'Use sim ou não.')
    c['publicado'] = int(pub is True)
    c['destino_slug'] = d.get('destino_slug') or None
    v.concluir()
    return c


def _fornecedor(d):
    v = Validador(d)
    c = {'nome': v.texto('nome', 3, 80), 'categoria': v.escolha('categoria', ('aereo', 'hospedagem', 'veiculos', 'passeios', 'transporte', 'outro')),
         'contato': v.texto('contato', 2, 80), 'telefone': v.telefone(), 'email': v.email(), 'cidade': v.texto('cidade', 2, 60),
         'observacoes': v.texto('observacoes', 1, 300, obrigatorio=False) or '', 'ativo': _ativo(v)}
    v.concluir()
    return c


# campos que o cliente pode enviar, na ordem da tela
CAMPOS = {'voos': ('companhia', 'numero', 'origem', 'destino', 'partida', 'chegada', 'escalas', 'escalas_info', 'bagagem', 'preco', 'ativo'),
          'hoteis': ('nome', 'destino_slug', 'localizacao', 'categoria', 'comodidades', 'quartos', 'avaliacoes', 'ativo'),
          'veiculos': ('categoria', 'modelo', 'cidade', 'locais', 'passageiros', 'malas', 'cambio', 'diaria', 'condicoes', 'ativo'),
          'roteiro': ('pacote_slug', 'dia', 'horario', 'tipo', 'titulo', 'local', 'endereco', 'descricao'),
          'documentos': ('reserva', 'titulo', 'conteudo'),
          'fornecedores': ('nome', 'categoria', 'contato', 'telefone', 'email', 'cidade', 'observacoes', 'ativo'),
          'pontos': ('nome', 'categoria', 'destino_slug', 'regiao', 'latitude', 'longitude', 'endereco', 'descricao', 'info', 'publicado')}
VALIDAR = {'pontos': _ponto, 'voos': _voo, 'hoteis': _hotel, 'veiculos': _veiculo, 'roteiro': _roteiro, 'documentos': _documento, 'fornecedores': _fornecedor}
JSONS = {'voos': (), 'hoteis': ('comodidades', 'quartos', 'avaliacoes'), 'veiculos': ('locais',), 'roteiro': (), 'documentos': (), 'fornecedores': (), 'pontos': ()}
ORDEM = {'voos': 'origem, destino, partida', 'hoteis': 'h.destino_id, h.nome', 'veiculos': 'cidade, diaria_centavos', 'roteiro': 'i.pacote_id, i.dia, i.horario, i.id', 'documentos': 'o.id DESC', 'fornecedores': 'categoria, nome', 'pontos': 'p.categoria, p.nome'}
SELECT = {'voos': 'SELECT * FROM voos', 'veiculos': 'SELECT * FROM veiculos', 'fornecedores': 'SELECT * FROM fornecedores',
          'hoteis': 'SELECT h.*, d.slug AS destino_slug, d.nome AS destino, d.cidade, d.fotos FROM hoteis h JOIN destinos d ON d.id = h.destino_id',
          'roteiro': 'SELECT i.*, p.slug AS pacote_slug, p.nome AS pacote FROM roteiro_itens i JOIN pacotes p ON p.id = i.pacote_id',
          'documentos': 'SELECT o.*, o.reserva_id AS reserva FROM documentos o',
          'pontos': 'SELECT p.*, d.slug AS destino_slug, d.nome AS destino FROM pontos_mapa p LEFT JOIN destinos d ON d.id = p.destino_id'}
PREF = {'hoteis': 'h.', 'roteiro': 'i.', 'documentos': 'o.', 'pontos': 'p.'}
TABELA = {'roteiro': 'roteiro_itens', 'pontos': 'pontos_mapa'}


def _saida(tipo, linha):
    r = dict(linha)
    for k in JSONS[tipo]:
        r[k] = json.loads(r[k])
    for k in ('ativo', 'publicado'):
        if k in r:
            r[k] = bool(r[k])
    if 'preco_centavos' in r:
        r['preco'] = r.pop('preco_centavos') // 100
    if 'diaria_centavos' in r:
        r['diaria'] = r.pop('diaria_centavos') // 100
    if tipo == 'hoteis':
        notas = [a['nota'] for a in r['avaliacoes']]
        r['nota'] = round(sum(notas) / len(notas), 1) if notas else None
        r['galeria'] = [f"images/destinos/{r['destino_slug']}/{n}.jpg" for n in range(1, r.pop('fotos') + 1)]
        r['capa'] = r['galeria'][0] if r['galeria'] else None
    if tipo == 'voos':
        m = (int(r['chegada'][:2]) * 60 + int(r['chegada'][3:])) - (int(r['partida'][:2]) * 60 + int(r['partida'][3:]))
        r['duracao_min'] = m % 1440 or 1440
    return r


def listar(tipo, so_ativos=False, pacote=None):
    filtro, args = '', ()
    if so_ativos and tipo in ('voos', 'hoteis', 'veiculos'):
        filtro = f" WHERE {PREF.get(tipo, '')}ativo = 1"
    if pacote and tipo == 'roteiro':
        filtro, args = ' WHERE p.slug = ?', (pacote,)
    linhas = conexao().execute(SELECT[tipo] + filtro + f' ORDER BY {ORDEM[tipo]}', args).fetchall()
    return [_saida(tipo, l) for l in linhas]


def obter(tipo, sid):
    linha = conexao().execute(SELECT[tipo] + f" WHERE {PREF.get(tipo, '')}id = ?", (sid,)).fetchone()
    if not linha:
        raise NaoEncontrado('Registro não encontrado.')
    return _saida(tipo, linha)


def _destino_id(con, slug):
    d = con.execute('SELECT id FROM destinos WHERE slug = ?', (slug,)).fetchone()
    if not d:
        raise ErroValidacao('Destino inexistente.', {'destino_slug': 'Destino não encontrado.'})
    return d['id']


def _gravar(con, tipo, c, sid=None):
    c = dict(c)
    if tipo == 'hoteis':
        c['destino_id'] = _destino_id(con, c.pop('destino_slug'))
        if sid is None:
            c['slug'] = _slug(c['nome'])
            if not c['slug']:
                raise ErroValidacao('Há campos inválidos.', {'nome': 'Use letras no nome.'})
    if tipo == 'pontos':
        slug = c.pop('destino_slug')
        c['destino_id'] = _destino_id(con, slug) if slug else None
        if sid is None:
            c['slug'] = _slug(c['nome'])
            if not c['slug']:
                raise ErroValidacao('Há campos inválidos.', {'nome': 'Use letras no nome.'})
    if tipo == 'roteiro':
        p = con.execute('SELECT id FROM pacotes WHERE slug = ?', (c.pop('pacote_slug'),)).fetchone()
        if not p:
            raise ErroValidacao('Pacote inexistente.', {'pacote_slug': 'Pacote não encontrado.'})
        c['pacote_id'] = p['id']
    if tipo == 'documentos' and not con.execute('SELECT 1 FROM reservas WHERE id = ?', (c['reserva_id'],)).fetchone():
        raise ErroValidacao('Reserva inexistente.', {'reserva': 'Reserva não encontrada.'})
    cols = list(c)
    tipo = TABELA.get(tipo, tipo)
    if sid is None:
        return con.execute(f"INSERT INTO {tipo} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(c.values())).lastrowid
    con.execute(f"UPDATE {tipo} SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*c.values(), sid))  # nomes de coluna vêm só do validador
    return sid


def criar(tipo, dados):
    c = VALIDAR[tipo]({'ativo': True, 'avaliacoes': [], 'escalas': 0, **(dados if isinstance(dados, dict) else {})})
    try:
        with transacao() as con:
            sid = _gravar(con, tipo, c)
    except sqlite3.IntegrityError:
        raise Conflito('Já existe um registro com este nome ou código.', {'nome': 'Nome ou código já usado.'})
    return obter(tipo, sid)


def atualizar(tipo, sid, dados):
    """Edição parcial: mistura o enviado com o que já existe e valida tudo de novo."""
    atual = obter(tipo, sid)
    enviado = {k: v for k, v in (dados if isinstance(dados, dict) else {}).items() if k in CAMPOS[tipo]}
    if not enviado:
        raise ErroValidacao('Nada para atualizar.', {'corpo': 'Envie algum campo do registro.'})
    c = VALIDAR[tipo]({**{k: atual[k] for k in CAMPOS[tipo]}, **enviado})
    try:
        with transacao() as con:
            _gravar(con, tipo, c, sid)
    except sqlite3.IntegrityError:
        raise Conflito('Já existe um registro com este nome ou código.', {'nome': 'Nome ou código já usado.'})
    return obter(tipo, sid)


def excluir(tipo, sid):
    obter(tipo, sid)
    with transacao() as con:
        con.execute(f'DELETE FROM {TABELA.get(tipo, tipo)} WHERE id = ?', (sid,))
