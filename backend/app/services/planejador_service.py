"""Planejador Inteligente de Viagens (DEMONSTRATIVO). Não usa IA externa: um motor de regras monta o plano a partir dos destinos, hotéis e pacotes cadastrados.
Determinístico: a mesma entrada sempre gera o mesmo plano. Valores em reais (inteiros)."""
import json
import math
import re

from .. import planejador_data as P
from ..db import conexao, transacao
from ..errors import Conflito, ErroValidacao, NaoEncontrado
from ..validators import Validador
from . import orcamento_service
from .cliente_service import _cliente

MAX_ROTEIROS = 20
orcamento_service.LIMITES.setdefault('planejar', 30)


def _km(a, b):
    (la1, lo1), (la2, lo2) = a, b
    p = math.pi / 180
    h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def _meses(epoca):
    """Meses (1-12) citados em textos como 'De julho a janeiro, ...'. Sem meses no texto = ano todo."""
    txt = epoca.lower()
    if 'ano todo' in txt or 'o ano inteiro' in txt:
        return set(range(1, 13))
    achados = {}
    for i, m in enumerate(P.MESES, 1):
        for x in re.finditer(m, txt):
            achados[x.start()] = i
    ordem = [achados[k] for k in sorted(achados)]
    meses = set()
    if len(ordem) == 1:
        meses.add(ordem[0])
    for a, b in zip(ordem[::2], ordem[1::2]):
        n = a
        while True:
            meses.add(n)
            if n == b:
                break
            n = n % 12 + 1
    return meses or set(range(1, 13))


def validar(d):
    v = Validador(d)
    v.escolha('origem', list(P.ORIGENS))
    dest = d.get('destino') if isinstance(d.get('destino'), str) else ''
    if d.get('destino') not in (None, '') and not isinstance(d.get('destino'), str):
        v.erro('destino', 'Destino inválido.')
    v.inteiro('orcamento', 300, 200000)
    v.inteiro('viajantes', 1, 10)
    v.inteiro('dias', 2, 15)
    v.escolha('tipo_viagem', list(P.TIPOS_VIAGEM))
    per = d.get('periodo')
    if not isinstance(per, str) or not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', per):
        v.erro('periodo', 'Informe o mês da viagem (AAAA-MM).')
    cri = d.get('criancas', 0)
    if isinstance(cri, bool) or not isinstance(cri, int) or not 0 <= cri <= 9:
        v.erro('criancas', 'Número de crianças inválido.')
    elif isinstance(d.get('viajantes'), int) and cri >= d['viajantes']:
        v.erro('criancas', 'Precisa haver ao menos um adulto.')
    prefs = d.get('preferencias', [])
    if not isinstance(prefs, list) or any(p not in P.PREFERENCIAS for p in prefs) or len(set(prefs)) != len(prefs):
        v.erro('preferencias', 'Preferências inválidas.')
    if dest and not conexao().execute('SELECT 1 FROM destinos WHERE slug = ? AND publicado = 1 AND EXISTS (SELECT 1 FROM hoteis h WHERE h.destino_id = destinos.id)', (dest,)).fetchone():
        v.erro('destino', 'Destino não encontrado.')
    v.concluir()
    return {'origem': d['origem'], 'destino': dest, 'orcamento': d['orcamento'], 'viajantes': d['viajantes'], 'criancas': cri, 'dias': d['dias'],
            'periodo': per, 'tipo_viagem': d['tipo_viagem'], 'preferencias': sorted(prefs)}


def _destinos():
    con = conexao()
    out = []
    for r in con.execute('SELECT * FROM destinos WHERE publicado = 1 AND latitude IS NOT NULL AND EXISTS (SELECT 1 FROM hoteis h WHERE h.destino_id = destinos.id) ORDER BY id'):
        d = dict(r)
        for k in ('categorias', 'pontos', 'atracoes', 'passeios'):
            d[k] = json.loads(d[k])
        d['hoteis'] = [dict(h) | {'quartos': json.loads(h['quartos'])} for h in con.execute('SELECT * FROM hoteis WHERE destino_id = ? AND ativo = 1', (d['id'],))]
        p = con.execute('SELECT slug, nome, preco_centavos FROM pacotes WHERE destino_id = ? AND ativo = 1 ORDER BY preco_centavos LIMIT 1', (d['id'],)).fetchone()
        d['pacote'] = {'slug': p['slug'], 'nome': p['nome'], 'preco': p['preco_centavos'] // 100} if p else None
        d['fotos_lista'] = [f"images/destinos/{d['slug']}/{'capa' if n == 0 else n}.jpg" for n in range(0, d['fotos'] + 1)] if d['fotos'] else []
        out.append(d)
    return out


def _combina(texto, palavras):
    t = texto.lower()
    return sum(1 for p in palavras if p in t)


def _pontuar_item(nome, e):
    pals = set()
    for p in e['preferencias']:
        pals |= set(P.PREFERENCIAS[p][1])
    return 2 * _combina(nome, pals) + _combina(nome, P.PALAVRAS_TIPO.get(e['tipo_viagem'], ()))


def _transporte(km, e, mes_fator):
    if km < P.KM_LOCAL:
        return {'meio': 'Local (você já está na cidade)', 'ida_volta': 0, 'km': round(km)}
    pess = e['viajantes'] - e['criancas'] + e['criancas'] * P.FATOR_CRIANCA
    terrestre = km <= P.KM_TERRESTRE_MAX and (km < 400 or 'economia' in e['preferencias'])
    unit = (60 + .28 * km) if terrestre else (250 + .55 * km)
    return {'meio': 'Ônibus/translado terrestre' if terrestre else 'Avião (voo comercial)', 'ida_volta': round(unit * 2 * pess * (mes_fator if not terrestre else 1)), 'km': round(km)}


def _hospedagem(d, e, noites, orc, fator):
    if noites == 0:
        return {'hotel': None, 'total': 0, 'noites': 0}
    adultos_equiv = e['viajantes']
    opcoes = []
    for h in d['hoteis']:
        quartos = sorted(h['quartos'], key=lambda q: q['diaria'] / q['capacidade'])
        if not quartos:
            continue
        q = quartos[0]
        n = math.ceil(adultos_equiv / q['capacidade'])
        opcoes.append((h['categoria'], h, q, n, round(n * q['diaria'] * noites * fator)))
    if not opcoes:
        n = math.ceil(adultos_equiv / 2)
        return {'hotel': None, 'quarto': 'Hospedagem padrão (estimativa)', 'quartos': n, 'total': round(n * 280 * noites * fator), 'noites': noites, 'estimado': True}
    teto = orc * P.PARTE_HOSPEDAGEM
    cabem = [o for o in opcoes if o[4] <= teto]
    cat, h, q, n, total = max(cabem, key=lambda o: (o[0] * (1.5 if 'conforto' in e['preferencias'] else 1), o[4])) if cabem else min(opcoes, key=lambda o: o[4])
    if 'economia' in e['preferencias'] and cabem:
        cat, h, q, n, total = min(cabem, key=lambda o: o[4])
    return {'hotel': {'nome': h['nome'], 'slug': h['slug'], 'categoria': h['categoria'], 'localizacao': h['localizacao']}, 'quarto': q['tipo'], 'quartos': n, 'diaria': q['diaria'], 'total': total, 'noites': noites,
            'alternativas': [{'nome': o[1]['nome'], 'categoria': o[0], 'total': o[4]} for o in sorted(opcoes, key=lambda o: o[4]) if o[1] is not h][:2]}


def _atividades(d, e):
    vistos, itens = set(), []
    for tipo, lista in (('passeio', d['passeios']), ('atracao', d['atracoes']), ('ponto', d['pontos'])):
        for nome in lista:
            if nome.lower() in vistos:
                continue
            vistos.add(nome.lower())
            itens.append({'nome': nome, 'tipo': tipo, 'nota': _pontuar_item(nome, e)})
    return sorted(itens, key=lambda i: (-i['nota'], {'passeio': 0, 'atracao': 1, 'ponto': 2}[i['tipo']]))


def _roteiro(d, e, atividades, vizinho):
    cafe, pratos, dica = P.GASTRONOMIA.get(d['slug'], P.GASTRONOMIA_PADRAO)
    dias, fila = [], list(atividades)
    gastro = 'gastronomia' in e['preferencias']

    def pegar(n=1, so=None):
        out = []
        for i in list(fila):
            if len(out) == n:
                break
            if so is None or i['tipo'] in so:
                fila.remove(i); out.append(i)
        return out

    def refeicao(k, quando):
        p = pratos[k % min(3, len(pratos))]
        return {'periodo': quando, 'tipo': 'refeicao', 'titulo': p[0], 'detalhe': f'{p[1]} · {p[2]} por pessoa'}

    def item(i, periodo):
        pago = i['tipo'] == 'passeio'
        return {'periodo': periodo, 'tipo': i['tipo'], 'titulo': i['nome'], 'detalhe': {'passeio': 'Passeio sugerido', 'atracao': 'Atração turística', 'ponto': 'Ponto de interesse'}[i['tipo']] + (' (valor à parte)' if pago else ''),
                'mapa': f"https://www.openstreetmap.org/search?query={i['nome']}%20{d['cidade']}".replace(' ', '%20')}
    for n in range(1, e['dias'] + 1):
        itens = []
        if n == 1:
            itens += [{'periodo': 'Manhã/tarde', 'tipo': 'logistica', 'titulo': f"Chegada em {d['nome']} e check-in", 'detalhe': 'Deslocamento, instalação na hospedagem e descanso.'}]
            itens += [item(i, 'Fim da tarde') for i in pegar(1, ('atracao', 'ponto'))] + [refeicao(0, 'Noite')]
        elif n == e['dias']:
            itens += [{'periodo': 'Manhã', 'tipo': 'refeicao', 'titulo': cafe, 'detalhe': 'Café da manhã'}]
            itens += [item(i, 'Meio da manhã') for i in pegar(1, ('atracao', 'ponto'))]
            itens += [{'periodo': 'Tarde', 'tipo': 'logistica', 'titulo': 'Check-out e retorno', 'detalhe': 'Deixe uma folga antes do horário do transporte.'}]
        else:
            ativ = pegar(2) if fila else []
            if not ativ:
                if vizinho and n % 2 == 0:
                    itens += [{'periodo': 'Dia todo', 'tipo': 'passeio', 'titulo': f"Bate-volta opcional: {vizinho['nome']}", 'detalhe': f"A cerca de {vizinho['km']} km. Um destino próximo que também faz parte do catálogo."}]
                else:
                    itens += [{'periodo': 'Dia todo', 'tipo': 'livre', 'titulo': 'Dia livre', 'detalhe': 'Descanso, compras ou repetir o que mais gostou.'}]
                itens += [refeicao(n, 'Almoço')]
            else:
                itens += [item(ativ[0], 'Manhã'), refeicao(n, 'Almoço')]
                if len(ativ) > 1:
                    itens += [item(ativ[1], 'Tarde')]
                if gastro or e['tipo_viagem'] == 'romantica' or n % 2:
                    itens += [refeicao(n + 1, 'Noite')]
        dias.append({'dia': n, 'itens': itens})
    return dias, dica


def _custos(d, e, km, mes, atividades, roteiro):
    ca, ba = e['criancas'], e['viajantes'] - e['criancas']
    pess = ba + ca * P.FATOR_CRIANCA
    noites = 0 if km < P.KM_LOCAL else e['dias'] - 1
    fator = P.FATOR_ALTA if mes in P.ALTA else P.FATOR_BAIXA if mes in P.BAIXA else 1
    regiao = {'ceara': 1.0, 'nordeste': 1.0, 'brasil': 1.15, 'exterior': 2.5}.get(d['regiao'], 1.0)
    tr = _transporte(km, e, 1.15 if mes in P.ALTA else 1)
    hosp = _hospedagem(d, e, noites, e['orcamento'], fator)
    ali_dia = 110 * regiao * (1.25 if 'gastronomia' in e['preferencias'] else .8 if 'economia' in e['preferencias'] else 1)
    ali = round(ali_dia * e['dias'] * pess)
    pas = sum(1 for dia in roteiro for i in dia['itens'] if i['tipo'] == 'passeio' and not i['titulo'].startswith('Bate-volta'))
    atr = sum(1 for dia in roteiro for i in dia['itens'] if i['tipo'] == 'atracao')
    passeios = round((pas * 120 * regiao + atr * P.ATRACAO) * pess)
    base = tr['ida_volta'] + hosp['total'] + ali + passeios
    outros = round(base * .1)
    total = base + outros
    sit = 'cabe' if total <= e['orcamento'] else 'apertado' if total <= e['orcamento'] * 1.1 else 'acima'
    linhas = [('Transporte', tr['ida_volta']), ('Hospedagem', hosp['total']), ('Alimentação', ali), ('Passeios e atrações', passeios), ('Outros (10%)', outros)]
    return {'linhas': [{'item': k, 'valor': v} for k, v in linhas], 'total': total, 'por_pessoa': round(total / e['viajantes']), 'situacao': sit, 'diferenca': e['orcamento'] - total,
            'transporte': tr, 'hospedagem': hosp, 'temporada': 'alta' if mes in P.ALTA else 'baixa' if mes in P.BAIXA else 'média'}


def _dicas(c, e):
    if c['situacao'] == 'cabe':
        return [f"O plano cabe no orçamento e sobram R$ {c['diferenca']:,}.".replace(',', '.')]
    d = [f"O plano passa do orçamento em R$ {-c['diferenca']:,}.".replace(',', '.')]
    d += ['Reduza um dia ou escolha outro mês (temporada baixa deixa a hospedagem cerca de 10% mais barata).', 'Marque a preferência "Viajar com economia" para priorizar ônibus em trechos curtos e hospedagem mais em conta.']
    return d


def _montar(d, e, origem_xy, mes, todos):
    km = _km(origem_xy, (d['latitude'], d['longitude']))
    ativ = _atividades(d, e)
    vizinho = None
    for o in todos:
        if o['slug'] != d['slug']:
            k = _km((d['latitude'], d['longitude']), (o['latitude'], o['longitude']))
            if k <= 250 and (not vizinho or k < vizinho['km']):
                vizinho = {'nome': o['nome'], 'slug': o['slug'], 'km': round(k)}
    roteiro, dica = _roteiro(d, e, ativ, vizinho)
    c = _custos(d, e, km, mes, ativ, roteiro)
    # pontuação explicável (0-100)
    cats = P.TIPOS_VIAGEM[e['tipo_viagem']][1]
    tipo_ok = bool(cats & set(d['categorias']))
    s_tipo = 35 if tipo_ok else 8
    pref = sum(1 for p in e['preferencias'] if p not in ('economia', 'conforto') and any(_combina(i['nome'], P.PREFERENCIAS[p][1]) for i in ativ))
    npref = sum(1 for p in e['preferencias'] if p not in ('economia', 'conforto'))
    s_pref = round(20 * pref / npref) if npref else 12
    s_orc = 30 if c['situacao'] == 'cabe' else 15 if c['situacao'] == 'apertado' else max(0, round(30 * e['orcamento'] / c['total'] * .5))
    ep = _meses(d['melhor_epoca'])
    s_ep = 15 if mes in ep else 4
    motivos = []
    if tipo_ok: motivos.append(f"Combina com o tipo de viagem «{P.TIPOS_VIAGEM[e['tipo_viagem']][0]}».")
    if pref: motivos.append(f'Tem atrações ligadas a {pref} das suas preferências.')
    motivos.append({'cabe': 'O custo estimado cabe no orçamento.', 'apertado': 'O custo estimado fica um pouco acima do orçamento.', 'acima': 'O custo estimado fica acima do orçamento.'}[c['situacao']])
    motivos.append('O mês escolhido está na melhor época.' if mes in ep else 'O mês escolhido não é a melhor época do destino.')
    return {'slug': d['slug'], 'nome': d['nome'], 'cidade': d['cidade'], 'uf': d['uf'], 'descricao': d['descricao'], 'lat': d['latitude'], 'lon': d['longitude'], 'distancia_km': round(km),
            'melhor_epoca': d['melhor_epoca'], 'fotos': d['fotos_lista'], 'pacote': d['pacote'], 'categorias': d['categorias'],
            'pontuacao': {'total': s_tipo + s_pref + s_orc + s_ep, 'tipo': s_tipo, 'preferencias': s_pref, 'orcamento': s_orc, 'epoca': s_ep}, 'motivos': motivos,
            'atracoes': [i['nome'] for i in ativ if i['tipo'] in ('atracao', 'ponto')], 'passeios': [i['nome'] for i in ativ if i['tipo'] == 'passeio'],
            'alimentacao': {'cafe': P.GASTRONOMIA.get(d['slug'], P.GASTRONOMIA_PADRAO)[0], 'pratos': [{'prato': p[0], 'lugar': p[1], 'faixa': p[2]} for p in P.GASTRONOMIA.get(d['slug'], P.GASTRONOMIA_PADRAO)[1]], 'dica': dica},
            'roteiro': roteiro, 'custos': c, 'dicas': _dicas(c, e)}


def gerar(dados, limitar=True):
    if limitar:
        orcamento_service._limitar('planejar')
    e = validar(dados)
    mes = int(e['periodo'][5:])
    xy = P.ORIGENS[e['origem']]
    todos = _destinos()
    planos = [_montar(d, e, xy, mes, todos) for d in todos]
    planos.sort(key=lambda p: (-p['pontuacao']['total'], p['distancia_km'], p['slug']))
    escolhido = next((p for p in planos if p['slug'] == e['destino']), planos[0])
    outras = [{k: p[k] for k in ('slug', 'nome', 'uf', 'lat', 'lon', 'pontuacao', 'motivos', 'distancia_km')} | {'capa': p['fotos'][0] if p['fotos'] else None, 'total': p['custos']['total'], 'situacao': p['custos']['situacao']}
              for p in planos if p['slug'] != escolhido['slug']][:4]
    return {'demonstrativo': True, 'aviso': P.AVISO, 'entrada': e, 'origem': {'nome': e['origem'], 'lat': xy[0], 'lon': xy[1]}, 'escolhido_pelo_usuario': bool(e['destino']),
            'destino': escolhido, 'sugestoes': outras,
            'metodo': ['Cada destino cadastrado recebe uma nota de 0 a 100: tipo de viagem (até 35), preferências (até 20), orçamento (até 30) e época (até 15).',
                       'O custo soma transporte (distância em linha reta), hospedagem (hotéis cadastrados), alimentação, passeios e 10% de imprevistos.',
                       'Nenhum modelo de IA é consultado: são regras fixas, então a mesma entrada gera sempre o mesmo resultado.']}


def opcoes():
    return {'origens': list(P.ORIGENS), 'tipos': [{'id': k, 'nome': v[0]} for k, v in P.TIPOS_VIAGEM.items()], 'preferencias': [{'id': k, 'nome': v[0]} for k, v in P.PREFERENCIAS.items()],
            'destinos': [{'slug': r['slug'], 'nome': r['nome']} for r in conexao().execute('SELECT slug, nome FROM destinos WHERE publicado = 1 AND latitude IS NOT NULL AND EXISTS (SELECT 1 FROM hoteis h WHERE h.destino_id = destinos.id) ORDER BY nome')], 'aviso': P.AVISO}


# ---- roteiros salvos (só do cliente logado) ----
def _linha(r, completo=False):
    d = {'id': r['id'], 'titulo': r['titulo'], 'criado_em': r['criado_em'], 'entrada': json.loads(r['entrada'])}
    p = json.loads(r['plano'])
    d['destino'] = p['destino']['nome']
    d['total'] = p['destino']['custos']['total']
    if completo:
        d['plano'] = p
    return d


def salvar(usuario, dados):
    v = Validador(dados)
    v.texto('titulo', 3, 80, obrigatorio=False)
    v.concluir()
    entrada = dados.get('entrada')
    if not isinstance(entrada, dict):
        raise ErroValidacao('Informe os dados do planejamento.', {'entrada': 'Informe os dados do planejamento.'})
    plano = gerar(entrada, limitar=False)  # o plano é recalculado aqui: nunca se confia no que o navegador mandar
    titulo = (dados.get('titulo') or '').strip() or f"{plano['destino']['nome']} · {plano['entrada']['dias']} dias"
    con = conexao()
    cid = _cliente(con, usuario)
    with transacao():
        if con.execute('SELECT COUNT(*) FROM roteiros_salvos WHERE cliente_id = ?', (cid,)).fetchone()[0] >= MAX_ROTEIROS:
            raise Conflito(f'Você já tem {MAX_ROTEIROS} roteiros salvos. Exclua algum para salvar outro.')
        rid = con.execute("INSERT INTO roteiros_salvos (cliente_id, titulo, entrada, plano, criado_em) VALUES (?,?,?,?, datetime('now','localtime'))",
                          (cid, titulo, json.dumps(plano['entrada']), json.dumps(plano))).lastrowid
    return _linha(con.execute('SELECT * FROM roteiros_salvos WHERE id = ?', (rid,)).fetchone())


def listar(usuario):
    con = conexao()
    return [_linha(r) for r in con.execute('SELECT * FROM roteiros_salvos WHERE cliente_id = ? ORDER BY id DESC', (_cliente(con, usuario),))]


def _meu(con, usuario, rid):
    r = con.execute('SELECT * FROM roteiros_salvos WHERE id = ? AND cliente_id = ?', (rid, _cliente(con, usuario))).fetchone()
    if not r:
        raise NaoEncontrado('Roteiro não encontrado.')
    return r


def obter(usuario, rid):
    con = conexao()
    return _linha(_meu(con, usuario, rid), completo=True)


def renomear(usuario, rid, dados):
    v = Validador(dados)
    v.texto('titulo', 3, 80)
    v.concluir()
    con = conexao()
    _meu(con, usuario, rid)
    with transacao():
        con.execute('UPDATE roteiros_salvos SET titulo = ? WHERE id = ?', (dados['titulo'].strip(), rid))
    return _linha(_meu(con, usuario, rid))


def excluir(usuario, rid):
    con = conexao()
    _meu(con, usuario, rid)
    with transacao():
        con.execute('DELETE FROM roteiros_salvos WHERE id = ?', (rid,))
