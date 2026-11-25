"""Dados FICTÍCIOS de demonstração. As senhas abaixo são públicas de propósito e servem só para estudo."""
import json
import random
from datetime import datetime, time, timedelta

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
    completar_painel(con)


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


FORNECEDORES = [  # (nome, categoria, contato, telefone, e-mail, cidade, observações); todos fictícios
    ('Céu Azul Aéreo (fictício)', 'aereo', 'Marta Nunes', '85930000001', 'comercial@ceuazul.example', 'Fortaleza', 'Voos regionais; tarifa de grupo a partir de 10 pessoas.'),
    ('Rota Nordeste Linhas (fictícia)', 'aereo', 'Paulo Reis', '81930000002', 'grupos@rotanordeste.example', 'Recife', 'Bagagem extra negociada em alta temporada.'),
    ('Pousada Brisa do Mar (fictícia)', 'hospedagem', 'Lia Campos', '88930000003', 'reservas@brisadomar.example', 'Jijoca de Jericoacoara', 'Café da manhã incluso; 12 quartos.'),
    ('Hotel Serra Verde (fictício)', 'hospedagem', 'Otávio Prado', '54930000004', 'contato@serraverde.example', 'Gramado', 'Aquecimento central; aceita pets pequenos.'),
    ('Dunas Locadora (fictícia)', 'veiculos', 'Sônia Vidal', '85930000005', 'frota@dunaslocadora.example', 'Fortaleza', 'Retirada no aeroporto e na Beira Mar.'),
    ('Buggy & Cia (fictícia)', 'passeios', 'Nando Silva', '88930000006', 'passeios@buggyecia.example', 'Jijoca de Jericoacoara', 'Guia credenciado; saídas às 9h30 e 16h.'),
    ('Trans Litoral Turismo (fictícia)', 'transporte', 'Edna Moura', '85930000007', 'fretamento@translitoral.example', 'Fortaleza', 'Ônibus executivo 44 lugares e vans de 15.'),
    ('Seguro Viagem Demo (fictício)', 'outro', 'Caio Ramos', '11930000008', 'parcerias@segurodemo.example', 'São Paulo', 'Apólice demonstrativa; sem cobertura real.'),
]
PROMOCOES = [  # (título, código, desconto, início e fim em dias a partir de hoje, pacote ou None, descrição)
    ('Verão nos Lençóis', 'VERAO10', 10, -20, 40, 'lencois-maranhenses', 'Dez por cento em saídas de dezembro a fevereiro (demonstrativa).'),
    ('Semana do Nordeste', 'NORDESTE15', 15, -5, 25, None, 'Quinze por cento em pacotes do Nordeste (demonstrativa).'),
    ('Lua de mel em Gramado', 'GRAMADO20', 20, 10, 70, 'gramado', 'Casais com saída em julho (demonstrativa).'),
    ('Black Val', 'BLACKVAL', 25, -90, -60, None, 'Campanha encerrada, mantida para consulta.'),
    ('Família em viagem', 'FAMILIA10', 10, -30, 60, None, 'Mais 10% para grupos de 4 pessoas ou mais (demonstrativa).'),
]
NOMES_DEMO = ['Marina Costa', 'Rafael Lima', 'Júlia Souza', 'Pedro Alves', 'Camila Rocha', 'Lucas Prado', 'Helena Matos', 'Tiago Brandão']
CIDADES_DEMO = ['Fortaleza', 'Caucaia', 'Maracanaú', 'Eusébio', 'Aquiraz', 'Sobral', 'Juazeiro do Norte', 'Pacatuba']


def completar_painel(con):
    """Fornecedores, promoções e um ano de movimento FICTÍCIO (clientes, reservas, pagamentos, pedidos e atendimentos) para os gráficos do painel."""
    for f in FORNECEDORES:
        con.execute('INSERT OR IGNORE INTO fornecedores (nome, categoria, contato, telefone, email, cidade, observacoes) VALUES (?,?,?,?,?,?,?)', f)
    pacotes = {r['slug']: r['id'] for r in con.execute('SELECT slug, id FROM pacotes')}
    for titulo, codigo, desc, ini, fim, slug, texto in PROMOCOES:
        con.execute('INSERT OR IGNORE INTO promocoes (titulo, codigo, desconto_percentual, inicio, fim, pacote_id, descricao) VALUES (?,?,?,?,?,?,?)',
                    (titulo, codigo, desc, (hoje() + timedelta(days=ini)).isoformat(), (hoje() + timedelta(days=fim)).isoformat(), pacotes.get(slug), texto))
    if con.execute("SELECT COUNT(*) FROM usuarios WHERE email LIKE '%@demo.valturismo.example'").fetchone()[0]:
        return  # o movimento fictício só é criado uma vez
    rnd = random.Random(2026)
    quando = lambda dias: datetime.combine(hoje() - timedelta(days=dias), time(rnd.randint(8, 19), rnd.randint(0, 59))).strftime('%Y-%m-%d %H:%M:%S')
    senha = generate_password_hash('Cliente@2026demo')
    clientes = []
    for n, nome in enumerate(NOMES_DEMO):
        email = nome.lower().replace(' ', '.').replace('ú', 'u').replace('é', 'e').replace('ã', 'a') + '@demo.valturismo.example'
        uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, criado_em) VALUES (?,?,?,?)', (nome, email, senha, quando(330 - n * 40))).lastrowid
        clientes.append(con.execute('INSERT INTO clientes (usuario_id, telefone, cidade) VALUES (?,?,?)', (uid, f'8598800000{n}', CIDADES_DEMO[n])).lastrowid)
    precos = [(r['id'], r['preco_centavos']) for r in con.execute('SELECT id, preco_centavos FROM pacotes ORDER BY id')]
    pesos = [6 if n < 4 else 3 if n < 10 else 1 for n in range(len(precos))]  # poucos pacotes concentram as vendas
    for i in range(44):
        dias = i * 2 if i < 3 else int(330 * (1 - rnd.random() ** 1.6))  # as 3 primeiras são recentes (boletos a compensar); o resto pesa para os meses recentes
        pid, preco = rnd.choices(precos, pesos)[0]
        pessoas = rnd.choice([1, 2, 2, 3, 4])
        status = 'pendente' if dias < 6 else rnd.choices(['concluida', 'confirmada', 'cancelada'], [8, 2, 1] if dias > 45 else [1, 6, 1])[0]
        criado = quando(dias)
        rid = con.execute('INSERT INTO reservas (cliente_id, pessoas, valor_total_centavos, status, criado_em) VALUES (?,?,?,?,?)',
                          (rnd.choice(clientes), pessoas, preco * pessoas, status, criado)).lastrowid
        con.execute('INSERT INTO reserva_itens (reserva_id, pacote_id, data_desejada, preco_unitario_centavos) VALUES (?,?,?,?)',
                    (rid, pid, (hoje() - timedelta(days=dias - 30)).isoformat(), preco))
        pago = {'concluida': 'aprovado', 'confirmada': 'aprovado', 'pendente': 'pendente', 'cancelada': 'estornado'}[status]
        if pago:
            con.execute('INSERT INTO pagamentos (reserva_id, metodo, valor_centavos, status, codigo_transacao, criado_em) VALUES (?,?,?,?,?,?)',
                        (rid, 'boleto' if pago == 'pendente' else rnd.choice(['pix', 'pix', 'cartao']), preco * pessoas, pago, f'SIM-{rnd.getrandbits(48):012X}', criado))
    destinos = [r['id'] for r in con.execute('SELECT id FROM destinos ORDER BY id')]
    for _ in range(30):
        dias = int(330 * (1 - rnd.random() ** 1.5))
        servico = rnd.choice(['hospedagem', 'roteiro'])
        status = 'novo' if dias < 10 else rnd.choice(['novo', 'em_contato', 'orcado', 'fechado', 'perdido'])
        quando_ = quando(dias)
        con.execute('''INSERT INTO orcamentos (servico, destino_id, pessoas, noites, quarto, viajantes, nome, telefone, status, criado_em, atualizado_em)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                    (servico, rnd.choice(destinos), rnd.randint(1, 5), 3 if servico == 'hospedagem' else None, 'standard' if servico == 'hospedagem' else None,
                     'casal' if servico == 'roteiro' else None, rnd.choice(NOMES_DEMO), '85988000099', status, quando_, quando_))
    pedidos = [('duvida', 'Quais documentos preciso levar para Gramado? (demonstração)', 'aberta'), ('pagamento', 'Meu boleto venceu, posso gerar outro? (demonstração)', 'em_andamento'),
               ('alteracao', 'Quero trocar a data da saída. (demonstração)', 'resolvida'), ('cancelamento', 'Preciso cancelar por motivo pessoal. (demonstração)', 'resolvida'),
               ('outro', 'Vocês têm pacote para grupos de 20 pessoas? (demonstração)', 'aberta')]
    for n, (assunto, msg, status) in enumerate(pedidos):
        con.execute('INSERT INTO solicitacoes (cliente_id, assunto, mensagem, status, resposta, criado_em, atualizado_em) VALUES (?,?,?,?,?,?,?)',
                    (clientes[n], assunto, msg, status, 'Resposta demonstrativa da equipe.' if status == 'resolvida' else None, quando(n * 3), quando(n * 3)))
    con.commit()
