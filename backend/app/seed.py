"""Dados FICTÍCIOS de demonstração. As senhas abaixo são públicas de propósito e servem só para estudo."""
import json
from datetime import timedelta

from werkzeug.security import generate_password_hash

from .destinos_data import DESTINOS
from .pacotes_data import CONDICOES_PADRAO, EXTRAS, NAO_INCLUI_PADRAO, casal
from .seed_data import PACOTES, PERFIL_DO_PLANO, PLANOS, perfil_do_pacote
from .validators import hoje

USUARIOS_DEMO = [  # (nome, e-mail, senha, papel, telefone, cidade)
    ('Ana Admin', 'admin@valturismo.example', 'Admin@2026demo', 'admin', '85900000001', 'Fortaleza'),
    ('Beto Atendente', 'atendente@valturismo.example', 'Atende@2026demo', 'atendente', '85900000002', 'Fortaleza'),
    ('Carla Cliente', 'cliente@valturismo.example', 'Cliente@2026demo', 'cliente', '85900000003', 'Eusébio'),
    ('Davi Demo', 'davi@valturismo.example', 'Cliente@2026demo', 'cliente', '85900000004', 'Aquiraz'),
]


def completar_destinos(con):
    """Preenche os campos do catálogo (descrição, pontos, coordenadas...) dos destinos demonstrativos que ainda estão vazios."""
    from .services.destino_service import UFS
    for slug, d in DESTINOS.items():
        con.execute('''UPDATE destinos SET pais = 'Brasil', estado = ?, cidade = ?, descricao = ?, categorias = ?, pontos = ?, atracoes = ?,
                       melhor_epoca = ?, passeios = ?, latitude = ?, longitude = ?, fotos = ? WHERE slug = ? AND length(descricao) = 0''',
                    (UFS[d['uf']][0], d['cidade'], d['descricao'], json.dumps(d['cats']), json.dumps(d['pontos'], ensure_ascii=False),
                     json.dumps(d['atracoes'], ensure_ascii=False), d['epoca'], json.dumps(d['passeios'], ensure_ascii=False), d['lat'], d['lon'], d['fotos'], slug))


def completar_pacotes(con):
    """Preenche hospedagem, alimentação, passeios, valor para casal e condições dos pacotes demonstrativos que ainda não têm."""
    for p in PACOTES:
        categorias, hospedagem, alimentacao, passeios = EXTRAS[p['slug']]
        con.execute('''UPDATE pacotes SET categorias = ?, hospedagem = ?, alimentacao = ?, passeios = ?, nao_inclui = ?, condicoes = ?,
                       preco_casal_centavos = ? WHERE slug = ? AND length(hospedagem) = 0''',
                    (json.dumps(categorias), hospedagem, alimentacao, json.dumps(passeios, ensure_ascii=False),
                     json.dumps(NAO_INCLUI_PADRAO, ensure_ascii=False), CONDICOES_PADRAO, casal(p['preco']) * 100, p['slug']))


def completar_servicos(con):
    """Voos, hotéis e veículos demonstrativos; só entram se a tabela está vazia."""
    from . import servicos_data as sd
    if not con.execute('SELECT 1 FROM voos').fetchone():
        con.executemany('INSERT INTO voos (companhia, numero, origem, destino, partida, chegada, escalas, escalas_info, bagagem, preco_centavos) VALUES (?,?,?,?,?,?,?,?,?,?)', sd.voos())
    if not con.execute('SELECT 1 FROM hoteis').fetchone():
        from .services.catalogo_service import _slug
        for dest, nome, *resto in sd.hoteis():
            con.execute('INSERT INTO hoteis (destino_id, slug, nome, localizacao, categoria, comodidades, quartos, avaliacoes) VALUES ((SELECT id FROM destinos WHERE slug = ?),?,?,?,?,?,?,?)',
                        (dest, _slug(nome), nome, *resto))
    if not con.execute('SELECT 1 FROM veiculos').fetchone():
        con.executemany('INSERT INTO veiculos (categoria, modelo, cidade, locais, passageiros, malas, cambio, diaria_centavos, condicoes) VALUES (?,?,?,?,?,?,?,?,?)', sd.veiculos())


def popular(con):
    for p in PACOTES:
        con.execute('INSERT OR IGNORE INTO destinos (slug, nome, uf, regiao) VALUES (?,?,?,?)', (p['slug'], p['destino'], p['uf'], p['regiao']))
    completar_destinos(con)
    for n, p in enumerate(PACOTES):
        did = con.execute('SELECT id FROM destinos WHERE slug = ?', (p['slug'],)).fetchone()['id']
        pid = con.execute('INSERT INTO pacotes (destino_id, slug, nome, descricao, dias, noites, transporte, perfil, preco_centavos) VALUES (?,?,?,?,?,?,?,?,?)',
                          (did, p['slug'], p['nome'], p['descricao'], p['dias'], p['noites'], p['transporte'], perfil_do_pacote(p['slug']), p['preco'] * 100)).lastrowid
        primeira = hoje() + timedelta(days=7)
        primeira += timedelta(days=(4 - primeira.weekday()) % 7)  # próxima sexta-feira
        vagas = 8 + n % 5
        for k in range(6):  # 6 saídas, uma sexta a cada 14 dias (igual ao front-end)
            con.execute('INSERT INTO saidas (pacote_id, data, vagas_total, vagas_disponiveis) VALUES (?,?,?,?)',
                        (pid, (primeira + timedelta(days=14 * k)).isoformat(), vagas, vagas))
    completar_pacotes(con)
    completar_servicos(con)
    for pl in PLANOS:
        con.execute('INSERT INTO planos (nome, lema, perfil) VALUES (?,?,?)', (pl['nome'], pl['lema'], PERFIL_DO_PLANO[pl['nome']]))
    for nome, email, senha, papel, tel, cidade in USUARIOS_DEMO:
        uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, papel) VALUES (?,?,?,?)', (nome, email, generate_password_hash(senha), papel)).lastrowid
        if papel == 'cliente':
            con.execute('INSERT INTO clientes (usuario_id, telefone, cidade) VALUES (?,?,?)', (uid, tel, cidade))
    con.commit()
    _reservas_demo(con)


def _reservas_demo(con):
    from .services import pagamento_service, reserva_service
    cliente = dict(con.execute("SELECT id, nome, email, papel FROM usuarios WHERE email = 'cliente@valturismo.example'").fetchone())
    saida = con.execute("SELECT s.id FROM saidas s JOIN pacotes p ON p.id = s.pacote_id WHERE p.slug = 'jericoacoara' ORDER BY s.data LIMIT 1").fetchone()['id']
    r1 = reserva_service.criar(cliente, {'pessoas': 2, 'itens': [{'pacote': 'jericoacoara', 'saida_id': saida}]})
    pagamento_service.pagar(cliente, r1['id'], {'metodo': 'pix'})  # confirmada
    reserva_service.criar(cliente, {'pessoas': 3, 'plano': 'Xodó', 'itens': [{'pacote': 'salvador'}, {'pacote': 'gramado'}]})  # pendente, combo
