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


def completar_roteiros(con):
    """Programação demonstrativa de cada pacote (a tela "Meu roteiro"), montada com os pontos e passeios do destino. Só entra se a tabela está vazia."""
    if con.execute('SELECT 1 FROM roteiro_itens').fetchone():
        return
    sede = 'Av. Beira Mar, 1500, Meireles, Fortaleza - CE (endereço fictício)'
    for p in con.execute('''SELECT p.id, p.dias, p.hospedagem, p.condicoes, p.passeios, p.nao_inclui, d.cidade, d.uf, d.pontos, d.melhor_epoca, d.nome AS destino
                             FROM pacotes p JOIN destinos d ON d.id = p.destino_id''').fetchall():
        pontos, passeios, nao = json.loads(p['pontos']) or [p['destino']], json.loads(p['passeios']) or ['Passeio pela região'], json.loads(p['nao_inclui'])
        onde = f"{p['cidade']} - {p['uf'] or ''}".rstrip(' -')
        end = lambda nome: f'{nome}, {onde} (endereço demonstrativo)'
        itens = []  # (dia, horario, tipo, titulo, local, endereco, descricao)
        if p['dias'] == 1:
            itens += [(1, '06:00', 'traslado', 'Saída de Fortaleza', 'Sede da Val Turismos', sede, 'Apresente-se 30 minutos antes.'),
                      (1, '09:30', 'passeio', passeios[0], p['cidade'], end(passeios[0]), 'Passeio incluso no pacote.'),
                      (1, '15:00', 'ponto', pontos[0], p['cidade'], end(pontos[0]), 'Visita com tempo livre para fotos.'),
                      (1, '19:00', 'traslado', 'Retorno a Fortaleza', p['cidade'], end('Ponto de embarque'), 'Chegada prevista à noite.')]
        else:
            itens += [(1, '06:00', 'traslado', 'Saída de Fortaleza', 'Sede da Val Turismos', sede, 'Apresente-se 30 minutos antes.'),
                      (1, '12:00', 'atividade', 'Chegada e check-in', p['hospedagem'] or 'Hospedagem do pacote', end('Hospedagem'), 'Entrega dos quartos e orientações do guia.'),
                      (1, '16:00', 'ponto', pontos[0], p['cidade'], end(pontos[0]), 'Primeiro passeio, com tempo livre para fotos.')]
            for dia in range(2, p['dias']):
                n = dia - 2
                itens += [(dia, '08:00', 'refeicao', 'Café da manhã', 'Hospedagem', end('Hospedagem'), ''),
                          (dia, '09:30', 'passeio', passeios[n % len(passeios)], p['cidade'], end(passeios[n % len(passeios)]), 'Passeio incluso no pacote.'),
                          (dia, '15:00', 'ponto', pontos[(n + 1) % len(pontos)], p['cidade'], end(pontos[(n + 1) % len(pontos)]), 'Visita guiada.'),
                          (dia, '19:30', 'atividade', 'Jantar livre e tempo livre', p['cidade'], '', 'Jantar por conta do cliente.')]
            itens += [(p['dias'], '08:00', 'refeicao', 'Café da manhã', 'Hospedagem', end('Hospedagem'), ''),
                      (p['dias'], '10:00', 'atividade', 'Check-out', 'Hospedagem', end('Hospedagem'), 'Quartos liberados até as 10h.'),
                      (p['dias'], '11:00', 'traslado', 'Retorno a Fortaleza', p['cidade'], end('Ponto de embarque'), 'Chegada prevista no fim da tarde.')]
        itens += [(0, '', 'info', 'Documentos', '', '', 'Leve documento oficial com foto. Menores de 18 anos precisam de autorização e documento.'),
                  (0, '', 'info', 'Ponto de encontro', '', sede, 'Apresente-se 30 minutos antes do horário de saída.'),
                  (0, '', 'info', 'Melhor época', '', '', p['melhor_epoca']),
                  (0, '', 'info', 'O que levar', '', '', 'Roupas confortáveis para o clima, calçado fechado para trilhas, protetor solar, repelente e uma garrafa de água.'),
                  (0, '', 'info', 'Condições do pacote', '', '', p['condicoes']),
                  (0, '', 'info', 'Plantão da agência', '', '', 'Telefone demonstrativo (85) 3000-0000, de segunda a sexta, das 8h às 18h.')]
        if nao:
            itens.append((0, '', 'info', 'Serviços não inclusos', '', '', ', '.join(nao)))
        con.executemany('INSERT INTO roteiro_itens (pacote_id, dia, horario, tipo, titulo, local, endereco, descricao) VALUES (?,?,?,?,?,?,?,?)',
                        [(p['id'], *i) for i in itens if i[6] or i[3]])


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
    completar_roteiros(con)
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
    con.execute("INSERT INTO documentos (reserva_id, titulo, conteudo) VALUES (?,?,?)",
                (r1['id'], 'Orientações de embarque (demonstração)', 'Documento fictício do projeto de estudo.\nApresente-se no ponto de encontro 30 minutos antes da saída, com documento oficial com foto.'))
    cid = con.execute('SELECT id FROM clientes WHERE usuario_id = ?', (cliente['id'],)).fetchone()['id']
    con.execute("INSERT INTO solicitacoes (cliente_id, reserva_id, assunto, mensagem, status, resposta) VALUES (?,?,?,?,?,?)",
                (cid, r1['id'], 'duvida', 'Posso levar uma mala extra nesta viagem?', 'resolvida', 'Olá! Sim, uma mala extra pequena cabe no bagageiro (resposta demonstrativa).'))
    con.execute("INSERT INTO orcamentos (servico, pessoas, nome, telefone, mensagem, status, cliente_id) VALUES ('roteiro', 2, ?, ?, 'Roteiro de 4 dias para o casal (pedido demonstrativo).', 'em_contato', ?)",
                ('Carla Cliente', '85900000003', cid))
    reserva_service.criar(cliente, {'pessoas': 3, 'plano': 'Xodó', 'itens': [{'pacote': 'salvador'}, {'pacote': 'gramado'}]})  # pendente, combo
