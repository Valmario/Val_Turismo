"""Catálogo de destinos: leitura pública (só publicados) e administração (cadastrar, editar, publicar, excluir)."""
import json
import sqlite3

from ..db import conexao, transacao
from ..destinos_data import CATEGORIAS
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador
from .catalogo_service import _sem_acento, _slug

NORDESTE = ('AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE')
UFS = {  # sigla: (estado, região do Brasil)
    'AC': ('Acre', 'norte'), 'AL': ('Alagoas', 'nordeste'), 'AP': ('Amapá', 'norte'), 'AM': ('Amazonas', 'norte'),
    'BA': ('Bahia', 'nordeste'), 'CE': ('Ceará', 'nordeste'), 'DF': ('Distrito Federal', 'centro-oeste'),
    'ES': ('Espírito Santo', 'sudeste'), 'GO': ('Goiás', 'centro-oeste'), 'MA': ('Maranhão', 'nordeste'),
    'MT': ('Mato Grosso', 'centro-oeste'), 'MS': ('Mato Grosso do Sul', 'centro-oeste'), 'MG': ('Minas Gerais', 'sudeste'),
    'PA': ('Pará', 'norte'), 'PB': ('Paraíba', 'nordeste'), 'PR': ('Paraná', 'sul'), 'PE': ('Pernambuco', 'nordeste'),
    'PI': ('Piauí', 'nordeste'), 'RJ': ('Rio de Janeiro', 'sudeste'), 'RN': ('Rio Grande do Norte', 'nordeste'),
    'RS': ('Rio Grande do Sul', 'sul'), 'RO': ('Rondônia', 'norte'), 'RR': ('Roraima', 'norte'),
    'SC': ('Santa Catarina', 'sul'), 'SP': ('São Paulo', 'sudeste'), 'SE': ('Sergipe', 'nordeste'), 'TO': ('Tocantins', 'norte')}
LISTAS = ('categorias', 'pontos', 'atracoes', 'passeios')
CAMPOS = ('nome', 'pais', 'uf', 'estado', 'cidade', 'regiao', 'descricao', 'categorias', 'pontos', 'atracoes', 'melhor_epoca',
          'passeios', 'latitude', 'longitude', 'fotos', 'publicado')


def _regiao_pacotes(pais, uf):
    """Agrupamento já usado nos filtros de pacotes: Ceará, Nordeste, resto do Brasil ou exterior."""
    return 'exterior' if pais != 'Brasil' else 'ceara' if uf == 'CE' else 'nordeste' if uf in NORDESTE else 'brasil'


def _destino(linha):
    d = dict(linha)
    for k in LISTAS:
        d[k] = json.loads(d[k])
    d['publicado'] = bool(d['publicado'])
    d['regiao_geo'] = UFS[d['uf']][1] if d['pais'] == 'Brasil' and d['uf'] in UFS else 'internacional'
    d['capa'] = f"images/destinos/{d['slug']}/capa.jpg" if d['fotos'] else None
    d['galeria'] = [f"images/destinos/{d['slug']}/{n}.jpg" for n in range(1, d['fotos'] + 1)]
    return d


SELECT = '''SELECT d.*, (SELECT COUNT(*) FROM pacotes p WHERE p.destino_id = d.id AND p.ativo = 1) AS n_pacotes,
                   (SELECT MIN(p.preco_centavos) / 100 FROM pacotes p WHERE p.destino_id = d.id AND p.ativo = 1) AS preco_a_partir
            FROM destinos d'''


def listar(q=None, regiao=None, pais=None, estado=None, categoria=None, com_rascunhos=False):
    linhas = conexao().execute(SELECT + ('' if com_rascunhos else ' WHERE d.publicado = 1') + ' ORDER BY d.id').fetchall()
    termo = _sem_acento(q) if q else None
    saida = []
    for d in map(_destino, linhas):
        if regiao and d['regiao_geo'] != regiao or pais and d['pais'] != pais or estado and d['estado'] != estado:
            continue
        if categoria and categoria not in d['categorias']:
            continue
        if termo and termo not in _sem_acento(f"{d['nome']} {d['cidade']} {d['estado']} {d['pais']} {' '.join(d['pontos'])}"):
            continue
        saida.append(d)
    return saida


def obter(slug, com_rascunhos=False):
    linha = conexao().execute(SELECT + ' WHERE d.slug = ?' + ('' if com_rascunhos else ' AND d.publicado = 1'), (slug,)).fetchone()
    if not linha:
        raise NaoEncontrado('Destino não encontrado.')
    d = _destino(linha)
    d['pacotes'] = [dict(r) | {'preco': r['preco_centavos'] // 100} for r in conexao().execute(
        'SELECT slug, nome, dias, noites, transporte, preco_centavos FROM pacotes WHERE destino_id = ? AND ativo = 1 ORDER BY id', (d['id'],))]
    return d


# ---- administração (somente admin) ----
def _lista(v, campo, maximo=10, escolhas=None, minimo=1):
    bruto = v.dados.get(campo)
    itens = bruto.splitlines() if isinstance(bruto, str) else bruto  # a tela envia um item por linha
    if not isinstance(itens, list) or not all(isinstance(i, str) for i in itens):
        v.erro(campo, 'Envie uma lista de textos.')
        return None
    itens = [i.strip() for i in itens if i.strip()]
    if not minimo <= len(itens) <= maximo or any(not 2 <= len(i) <= 80 for i in itens):
        v.erro(campo, f'Informe de {minimo} a {maximo} itens, com 2 a 80 caracteres cada.')
    elif escolhas and not set(itens) <= set(escolhas):
        v.erro(campo, 'Categoria inválida. Opções: ' + ', '.join(escolhas) + '.')
    else:
        return itens
    return None


def _coordenada(v, campo, limite):
    n = v.dados.get(campo)
    if isinstance(n, bool) or not isinstance(n, (int, float)) or not -limite <= n <= limite:
        v.erro(campo, f'Informe um número entre -{limite} e {limite}.')
        return None
    return float(n)


def _validar(dados):
    v = Validador(dados)
    c = {'nome': v.texto('nome', 2, 60), 'pais': v.texto('pais', 2, 60), 'cidade': v.texto('cidade', 2, 60),
         'descricao': v.texto('descricao', 20, 500), 'melhor_epoca': v.texto('melhor_epoca', 5, 200)}
    for k in LISTAS:
        c[k] = _lista(v, k, 7 if k == 'categorias' else 10, tuple(CATEGORIAS) if k == 'categorias' else None)
    c['latitude'], c['longitude'] = _coordenada(v, 'latitude', 90), _coordenada(v, 'longitude', 180)
    c['fotos'] = v.inteiro('fotos', 0, 12)
    c['publicado'] = 1 if v.escolha('publicado', (True, False)) else 0
    if c['pais'] == 'Brasil':
        c['uf'] = v.escolha('uf', tuple(UFS))
        c['estado'] = UFS[c['uf']][0] if c['uf'] else None
    else:  # fora do Brasil não há sigla; o estado/província é livre e opcional
        c['uf'], c['estado'] = None, (v.texto('estado', 2, 60, obrigatorio=False) or '')
    c['regiao'] = _regiao_pacotes(c['pais'], c['uf'])
    v.concluir()
    return c


def _valores(c):
    return [json.dumps(c[k], ensure_ascii=False) if k in LISTAS else c[k] for k in CAMPOS]


def criar(dados):
    c = _validar({'publicado': False, 'fotos': 0, **(dados if isinstance(dados, dict) else {})})  # novo destino nasce como rascunho
    slug = _slug(c['nome'])
    if not slug:
        raise ErroValidacao('Há campos inválidos.', {'nome': 'Use letras no nome.'})
    with transacao() as con:
        try:
            con.execute(f"INSERT INTO destinos (slug, {', '.join(CAMPOS)}) VALUES (?, {', '.join('?' * len(CAMPOS))})", (slug, *_valores(c)))
        except sqlite3.IntegrityError:
            raise Conflito('Já existe um destino com este nome.', {'nome': 'Nome já usado.'})
    return obter(slug, com_rascunhos=True)


def atualizar(slug, dados):
    """Edição parcial: mistura o enviado com o que já existe e valida tudo de novo. O endereço (slug) não muda."""
    atual = obter(slug, com_rascunhos=True)
    enviado = {k: v for k, v in (dados if isinstance(dados, dict) else {}).items() if k in CAMPOS}
    c = _validar({**{k: atual[k] for k in CAMPOS}, **enviado})
    with transacao() as con:  # os nomes das colunas vêm só de CAMPOS, nunca do cliente
        con.execute(f"UPDATE destinos SET {', '.join(k + ' = ?' for k in CAMPOS)} WHERE slug = ?", (*_valores(c), slug))
    return obter(slug, com_rascunhos=True)


def excluir(slug):
    obter(slug, com_rascunhos=True)
    try:
        with transacao() as con:
            con.execute('DELETE FROM destinos WHERE slug = ?', (slug,))
    except sqlite3.IntegrityError:
        raise Conflito('Há pacotes ou pedidos ligados a este destino. Despublique em vez de excluir.')
