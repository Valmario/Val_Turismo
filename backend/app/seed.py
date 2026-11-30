"""Dados FICTÍCIOS de demonstração. As senhas abaixo são públicas de propósito e servem só para estudo."""
import json
import os
import random
from datetime import date, datetime, time, timedelta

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
NOMES_DEMO = ['Marina Costa', 'Rafael Lima', 'Júlia Souza', 'Pedro Alves', 'Camila Rocha', 'Lucas Prado', 'Helena Matos', 'Tiago Brandão']
CIDADES_DEMO = ['Fortaleza', 'Caucaia', 'Maracanaú', 'Eusébio', 'Aquiraz', 'Sobral', 'Juazeiro do Norte', 'Pacatuba']


def completar_painel(con):
    """Fornecedores e um ano de movimento FICTÍCIO (clientes, reservas, pagamentos, pedidos e atendimentos) para os gráficos do painel."""
    for f in FORNECEDORES:
        con.execute('INSERT OR IGNORE INTO fornecedores (nome, categoria, contato, telefone, email, cidade, observacoes) VALUES (?,?,?,?,?,?,?)', f)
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


CRM_PREFERENCIAS = ['praia, família, baixa temporada', 'serra, casal, gastronomia', 'aventura, natureza, grupos', 'cidades históricas, cultura', 'luxo, romântico, lua de mel', 'econômico, excursão, ônibus', 'internacional, aviação, compras']
CRM_PERDAS = ['Preço acima do orçamento', 'Escolheu outra agência', 'Adiou a viagem', 'Sem retorno do cliente', 'Data indisponível']
CRM_CONTATOS = [('whatsapp', 'Cliente pediu opções de pacotes para o feriado (demonstração).'), ('telefone', 'Ligação para confirmar datas e número de viajantes (demonstração).'),
                ('email', 'Enviada a proposta com valores e formas de pagamento (demonstração).'), ('presencial', 'Visita à agência; levou o folder dos pacotes (demonstração).'),
                ('whatsapp', 'Dúvidas sobre bagagem e documentos respondidas (demonstração).'), ('telefone', 'Retorno sobre negociação de desconto (demonstração).')]
CRM_LEMBRETES = ['Retornar a ligação sobre o orçamento', 'Enviar a proposta revisada', 'Cobrar a confirmação do pagamento', 'Oferecer a promoção vigente', 'Perguntar como foi a viagem',
                 'Reativar o contato com um novo pacote', 'Confirmar os documentos dos viajantes', 'Combinar a data da saída']


def completar_crm(con):
    """Dados FICTÍCIOS do CRM: cadastro completo dos clientes de demonstração, vínculo dos pedidos aos clientes, origens, responsáveis, contatos e lembretes."""
    from .services import crm_service
    if con.execute("SELECT 1 FROM clientes WHERE cpf LIKE 'DEMO-%'").fetchone():
        return  # só uma vez
    rnd = random.Random(2026)
    quando = lambda dias: datetime.combine(hoje() - timedelta(days=dias), time(rnd.randint(8, 19), rnd.randint(0, 59))).strftime('%Y-%m-%d %H:%M:%S')
    senha = generate_password_hash('Cliente@2026demo')
    # dois clientes a mais para a classificação ter exemplos: um inativo (única compra antiga) e um potencial (só conversou)
    pacote = con.execute('SELECT id, preco_centavos FROM pacotes ORDER BY id LIMIT 1').fetchone()
    for nome, email, dias_conta, cidade in (('Bruno Teixeira', 'bruno.teixeira@demo.valturismo.example', 320, 'Sobral'), ('Larissa Vieira', 'larissa.vieira@demo.valturismo.example', 12, 'Fortaleza')):
        uid = con.execute('INSERT INTO usuarios (nome, email, senha_hash, criado_em) VALUES (?,?,?,?)', (nome, email, senha, quando(dias_conta))).lastrowid
        cid = con.execute('INSERT INTO clientes (usuario_id, telefone, cidade) VALUES (?,?,?)', (uid, '85988000077', cidade)).lastrowid
        if nome.startswith('Bruno'):
            rid = con.execute("INSERT INTO reservas (cliente_id, pessoas, valor_total_centavos, status, criado_em) VALUES (?,?,?,'concluida',?)", (cid, 2, pacote['preco_centavos'] * 2, quando(290))).lastrowid
            con.execute('INSERT INTO reserva_itens (reserva_id, pacote_id, data_desejada, preco_unitario_centavos) VALUES (?,?,?,?)', (rid, pacote['id'], (hoje() - timedelta(days=260)).isoformat(), pacote['preco_centavos']))
            con.execute("INSERT INTO pagamentos (reserva_id, metodo, valor_centavos, status, codigo_transacao, criado_em) VALUES (?,'pix',?,'aprovado',?,?)", (rid, pacote['preco_centavos'] * 2, f'SIM-{rnd.getrandbits(48):012X}', quando(290)))
    clientes = con.execute("SELECT c.id, u.nome FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.email LIKE '%@demo.valturismo.example' OR u.email IN ('cliente@valturismo.example', 'davi@valturismo.example') ORDER BY c.id").fetchall()
    for n, c in enumerate(clientes):
        con.execute('UPDATE clientes SET cpf = ?, whatsapp = ?, estado = ?, preferencias = ?, observacoes = ? WHERE id = ?',
                    (f'DEMO-{n + 1:04d}', f'85987{n:06d}'[:11], 'CE' if n % 5 else 'PE', CRM_PREFERENCIAS[n % len(CRM_PREFERENCIAS)],
                     'Prefere contato por WhatsApp à tarde (anotação demonstrativa).' if n % 2 else 'Costuma viajar nas férias de julho (anotação demonstrativa).', c['id']))
    por_nome = {}
    for c in clientes:
        por_nome.setdefault(c['nome'], []).append(c['id'])
    for o in con.execute('SELECT id, nome FROM orcamentos WHERE cliente_id IS NULL').fetchall():  # os pedidos de demonstração passam a ter dono
        if por_nome.get(o['nome']):
            con.execute('UPDATE orcamentos SET cliente_id = ? WHERE id = ?', (por_nome[o['nome']][0], o['id']))
    crm_service.sincronizar_tudo(con)
    equipe = [r['id'] for r in con.execute("SELECT id FROM usuarios WHERE papel != 'cliente' ORDER BY id")]
    for op in con.execute('SELECT id, etapa, valor_centavos, reserva_id FROM crm_oportunidades ORDER BY id').fetchall():
        etapa = op['etapa']
        if etapa == 'orcamento_enviado' and rnd.random() < .5:
            crm_service._mover(con, op['id'], 'negociacao', rnd.choice(equipe))
            etapa = 'negociacao'
        con.execute('UPDATE crm_oportunidades SET origem = ?, responsavel_id = ?, valor_centavos = ?, motivo_perda = ? WHERE id = ?',
                    (rnd.choice(['site', 'whatsapp', 'whatsapp', 'telefone', 'indicacao', 'redes_sociais']), rnd.choice(equipe),
                     op['valor_centavos'] or rnd.randrange(250_000, 1_200_000, 5_000), rnd.choice(CRM_PERDAS) if etapa == 'oportunidade_perdida' else None, op['id']))
    for op in con.execute('SELECT id, etapa, orcamento_id, criado_em FROM crm_oportunidades').fetchall():  # tempos realistas: vendas levam dias e o funil aberto anda
        if op['etapa'] == 'venda_confirmada' and not op['orcamento_id']:
            antes = (datetime.strptime(op['criado_em'], '%Y-%m-%d %H:%M:%S') - timedelta(days=rnd.randint(2, 25))).strftime('%Y-%m-%d %H:%M:%S')
            con.execute('UPDATE crm_oportunidades SET criado_em = ? WHERE id = ?', (antes, op['id']))
            con.execute('UPDATE crm_historico SET criado_em = ? WHERE oportunidade_id = ?', (antes, op['id']))
        elif op['etapa'] not in ('venda_confirmada', 'oportunidade_perdida') and rnd.random() < .75:
            con.execute('UPDATE crm_oportunidades SET atualizado_em = ? WHERE id = ?', (quando(rnd.randint(0, 6)), op['id']))
    for c in clientes + con.execute("SELECT c.id FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.email LIKE 'larissa%'").fetchall():
        if c['nome'] == 'Bruno Teixeira' if 'nome' in c.keys() else False:
            continue  # o cliente inativo de exemplo fica sem contato recente
        for _ in range(rnd.randint(1, 3)):
            canal, texto = rnd.choice(CRM_CONTATOS)
            con.execute('INSERT INTO crm_contatos (cliente_id, tipo, canal, resumo, autor_id, criado_em) VALUES (?,?,?,?,?,?)',
                        (c['id'], rnd.choice(['contato', 'contato', 'atendimento']), canal, texto, rnd.choice(equipe), quando(rnd.randint(2, 150))))
    abertas = [r['id'] for r in con.execute("SELECT id FROM crm_oportunidades WHERE etapa NOT IN ('venda_confirmada', 'oportunidade_perdida') ORDER BY id")]
    for n, titulo in enumerate(CRM_LEMBRETES):  # vencimentos: atrasados, de hoje e futuros
        op = con.execute('SELECT id, cliente_id FROM crm_oportunidades WHERE id = ?', (abertas[n % len(abertas)],)).fetchone() if abertas else None
        cliente = op['cliente_id'] if op else clientes[n % len(clientes)]['id']
        con.execute('INSERT INTO crm_lembretes (cliente_id, oportunidade_id, titulo, vencimento, feito, responsavel_id) VALUES (?,?,?,?,?,?)',
                    (cliente, op['id'] if op else None, titulo, (hoje() + timedelta(days=(-4, -1, 0, 0, 2, 5, 9, -8)[n])).isoformat(), int(n == 7), rnd.choice(equipe)))
    con.commit()


# (status final, cliente, adultos, crianças, desconto %, dias desde a criação, ligada a um pedido?)
PROPOSTAS_DEMO = [('em_elaboracao', 0, 2, 0, 0, 1, True), ('em_elaboracao', 3, 4, 2, 5, 2, False), ('enviado', 1, 2, 0, 0, 4, True), ('enviado', 4, 2, 1, 10, 5, False),
                  ('enviado', 6, 6, 0, 8, 6, False), ('em_negociacao', 2, 2, 0, 10, 8, True), ('em_negociacao', 5, 3, 2, 15, 9, False), ('aprovado', 7, 2, 0, 5, 11, False),
                  ('reserva', 8, 2, 0, 0, 13, False), ('contratacao', 1, 2, 2, 10, 20, False), ('contratacao', 9, 4, 0, 5, 25, False), ('recusado', 4, 2, 0, 0, 16, False),
                  ('expirado', 2, 2, 0, 0, 30, False), ('expirado', 6, 3, 0, 5, 35, False)]
TRANSPORTE_TXT = {'aviao': 'Passagem aérea ida e volta', 'onibus': 'Ônibus executivo ida e volta', 'translado': 'Traslados aeroporto/hotel inclusos', 'local': 'Transporte local incluso'}


def completar_propostas(con):
    """Dados FICTÍCIOS: propostas comerciais nos seis status, algumas ligadas a pedidos, uma virou reserva e duas viraram contratação confirmada."""
    from .services import proposta_service as ps
    if con.execute('SELECT 1 FROM propostas LIMIT 1').fetchone():
        return
    equipe = [dict(r) for r in con.execute("SELECT id, nome, papel FROM usuarios WHERE papel != 'cliente' ORDER BY id")]
    clientes = [r['id'] for r in con.execute("SELECT c.id FROM clientes c JOIN usuarios u ON u.id = c.usuario_id WHERE u.email LIKE '%@demo.valturismo.example' AND u.email NOT LIKE 'bruno.%' AND u.email NOT LIKE 'larissa.%' ORDER BY c.id")]  # Bruno (inativo) e Larissa (potencial) ficam como estão
    pacotes = [dict(r) | {'destino_slug': r['dslug']} for r in con.execute(
        'SELECT p.*, d.slug AS dslug FROM pacotes p JOIN destinos d ON d.id = p.destino_id WHERE p.ativo = 1 ORDER BY p.id')]
    if not equipe or not clientes or not pacotes:
        return
    pedidos = con.execute("SELECT id, cliente_id, destino_id FROM orcamentos WHERE cliente_id IS NOT NULL AND reserva_id IS NULL AND status IN ('novo', 'em_contato', 'orcado') ORDER BY id").fetchall()
    for n, (final, ci, adultos, criancas, desc, dias, com_pedido) in enumerate(PROPOSTAS_DEMO):
        pedido = pedidos.pop(0) if com_pedido and pedidos else None
        cliente = pedido['cliente_id'] if pedido else clientes[ci % len(clientes)]
        escolhidos = [p for p in pacotes if pedido and p['destino_id'] == pedido['destino_id']] or pacotes
        pk = escolhidos[(n * 3) % len(escolhidos)]
        pax = adultos + criancas
        ida = hoje() + timedelta(days=45 + n * 6)
        passeios = json.loads(pk['passeios'])[:3]
        itens = [{'categoria': 'pacote', 'descricao': f"Pacote {pk['nome']} ({pk['dias']} dias/{pk['noites']} noites)", 'quantidade': pax, 'valor_unitario': pk['preco_centavos'] / 100},
                 {'categoria': 'transporte', 'descricao': 'Traslado privativo aeroporto/hotel', 'quantidade': 1, 'valor_unitario': 180 + 20 * (n % 4)},
                 *[{'categoria': 'passeio', 'descricao': f'Passeio: {x}', 'quantidade': pax, 'valor_unitario': 70 + 15 * i} for i, x in enumerate(passeios[:2])]]
        if n % 3 == 0:
            itens.append({'categoria': 'hospedagem', 'descricao': 'Upgrade para quarto superior', 'quantidade': max(pk['noites'], 1), 'valor_unitario': 110})
        autor = equipe[n % len(equipe)]
        dados = {'cliente_id': cliente, 'destino': pk['destino_slug'], 'pacote': pk['slug'], 'adultos': adultos, 'criancas': criancas, 'data_ida': ida.isoformat(),
                 'data_volta': (ida + timedelta(days=max(pk['dias'] - 1, 1))).isoformat(), 'transporte': TRANSPORTE_TXT[pk['transporte']], 'hospedagem': pk['hospedagem'] or 'Pousada confortável com café da manhã',
                 'passeios': passeios, 'itens': itens, 'desconto_percentual': desc, 'desconto_motivo': 'Condição especial de demonstração' if desc else '',
                 'formas_pagamento': ['pix', 'cartao'] if n % 2 else ['pix', 'cartao', 'boleto'], 'validade': (hoje() + timedelta(days=14 + n)).isoformat(),
                 'condicoes': 'Entrada de 30% para garantir a reserva e saldo até 15 dias antes da viagem. Cancelamento com 7 dias ou mais de antecedência tem reembolso integral. (condição fictícia)'}
        if pedido:
            dados['orcamento_id'] = pedido['id']
        pid = ps.criar(autor, dados)['id']
        if final in ('enviado', 'em_negociacao', 'aprovado', 'reserva', 'contratacao', 'recusado', 'expirado'):
            ps.alterar_status(autor, pid, 'enviado')
        if final == 'em_negociacao':
            ps.alterar_status(autor, pid, 'em_negociacao')
        elif final in ('aprovado', 'reserva', 'contratacao'):
            ps.alterar_status(autor, pid, 'aprovado')
        elif final == 'recusado':
            ps.alterar_status(autor, pid, 'recusado', 'Cliente achou o valor acima do orçado (motivo fictício).')
        elif final == 'expirado':
            con.execute('UPDATE propostas SET validade = ? WHERE id = ?', ((hoje() - timedelta(days=2)).isoformat(), pid))
            ps.expirar()
        if final in ('reserva', 'contratacao'):
            rid = ps.converter(autor, pid)['reserva_id']
            if final == 'contratacao':
                total = con.execute('SELECT valor_total_centavos FROM reservas WHERE id = ?', (rid,)).fetchone()[0]
                con.execute("UPDATE reservas SET status = 'confirmada' WHERE id = ?", (rid,))
                con.execute("INSERT INTO pagamentos (reserva_id, metodo, valor_centavos, status, codigo_transacao) VALUES (?, 'pix', ?, 'aprovado', ?)", (rid, total, f'SIM-PRO{pid:09d}'))
                from .services import crm_service
                crm_service.sincronizar_reserva(con, rid)
        for tabela, chave in (('propostas', 'id'), ('proposta_historico', 'proposta_id')):  # espalha as datas para o histórico parecer de verdade
            con.execute(f"UPDATE {tabela} SET criado_em = datetime(criado_em, '-{dias} days')" + ('' if tabela == 'proposta_historico' else ", atualizado_em = datetime(atualizado_em, '-" + str(dias) + " days')") + f' WHERE {chave} = ?', (pid,))
    con.commit()


def completar_financeiro(con):
    """Lançamentos FICTÍCIOS do financeiro: comissões, descontos, reembolsos, parcelamentos, despesas fixas e variáveis de seis meses, receitas extras e atrasos para demonstrar os vencidos."""
    from .services import financeiro_service as fs
    if con.execute("SELECT 1 FROM lancamentos WHERE categoria != 'venda' LIMIT 1").fetchone():
        return
    rnd = random.Random(2026)
    h = hoje()
    equipe = [r['id'] for r in con.execute("SELECT id FROM usuarios WHERE papel != 'cliente' ORDER BY id")]
    forn = {r['nome'].split(' (')[0]: r['id'] for r in con.execute('SELECT id, nome FROM fornecedores')}
    dia = lambda n: (h + timedelta(days=n)).isoformat()

    def novo(tipo, cat, desc, centavos, comp, venc, pago=None, forma=None, **ids):
        colunas = ['tipo', 'categoria', 'descricao', 'valor_centavos', 'competencia', 'vencimento', 'status', 'pago_em', 'forma'] + list(ids)
        valores = [tipo, cat, desc, int(centavos), comp, venc, 'pago' if pago else 'aberto', pago, forma if pago else None] + list(ids.values())
        return con.execute(f"INSERT INTO lancamentos ({', '.join(colunas)}) VALUES ({','.join('?' * len(colunas))})", valores).lastrowid

    vendas = [dict(r) for r in con.execute("SELECT * FROM lancamentos WHERE categoria = 'venda' AND status != 'cancelado' ORDER BY id")]
    # parcelamentos: três vendas em aberto (uma com parcela vencida) e uma compra de passagens parcelada
    abertas = [v for v in vendas if v['status'] == 'aberto' and v['valor_centavos'] >= 100000]
    planos = [(3, dia(-75), 2, 'A'), (4, dia(-10), 1, 'B'), (2, dia(10), 0, 'C')]
    for v, (n, primeiro, pagas, _) in zip(abertas, planos):
        grupo = fs.parcelar(v['id'], {'parcelas': n, 'primeiro_vencimento': primeiro})
        for p in grupo['itens'][:pagas]:
            con.execute("UPDATE lancamentos SET status = 'pago', pago_em = ?, forma = 'cartao' WHERE id = ?", (p['vencimento'], p['id']))
    for v in abertas[len(planos):len(planos) + 1]:  # uma venda sem pagamento já passou do vencimento
        con.execute('UPDATE lancamentos SET vencimento = ? WHERE id = ?', (dia(-12), v['id']))
    compra = novo('pagar', 'fornecedor', 'Passagens do grupo de janeiro (Céu Azul Aéreo)', 960000, dia(-60), dia(-30), fornecedor_id=forn.get('Céu Azul Aéreo'))
    fs.parcelar(compra, {'parcelas': 3, 'primeiro_vencimento': dia(-30)})
    for p in con.execute("SELECT id, vencimento FROM lancamentos WHERE descricao LIKE 'Passagens do grupo%' AND parcela = 1").fetchall():
        con.execute("UPDATE lancamentos SET status = 'pago', pago_em = ?, forma = 'transferencia' WHERE id = ?", (p['vencimento'], p['id']))
    # comissões: 5% das vendas pagas, para a equipe em rodízio; as mais antigas ficam pagas e algumas esquecidas viram vencidas
    pagas = [v for v in con.execute("SELECT * FROM lancamentos WHERE categoria = 'venda' AND status = 'pago' AND parcelas = 1 ORDER BY id")]
    for i, v in enumerate(pagas):
        venc = (date.fromisoformat(v['competencia']) + timedelta(days=30)).isoformat()
        quitar = venc <= h.isoformat() and i % 9 != 4
        novo('pagar', 'comissao', f"Comissão de {fs.COMISSAO}% da reserva #{v['reserva_id']}", v['valor_centavos'] * fs.COMISSAO // 100, v['competencia'], venc, venc if quitar else None, 'pix',
             cliente_id=v['cliente_id'], pacote_id=v['pacote_id'], reserva_id=v['reserva_id'], responsavel_id=equipe[i % len(equipe)])
    # descontos concedidos (cupons e negociações) e reembolsos
    for i, v in enumerate(pagas[::max(len(pagas) // 6, 1)][:6]):
        pct = (3, 5, 8)[i % 3]
        novo('desconto', 'desconto', f"Desconto de {pct}% ({'cupom VERAO10' if i % 2 else 'negociação com o cliente'})", v['valor_centavos'] * pct // 100, v['competencia'], v['competencia'], v['competencia'],
             cliente_id=v['cliente_id'], pacote_id=v['pacote_id'], reserva_id=v['reserva_id'], responsavel_id=equipe[i % len(equipe)])
    if not con.execute("SELECT 1 FROM lancamentos WHERE categoria = 'reembolso'").fetchone():
        for i, v in enumerate(pagas[3:5]):
            novo('pagar', 'reembolso', f"Reembolso parcial da reserva #{v['reserva_id']} (mudança de hotel)", v['valor_centavos'] // 10, h.isoformat(), dia(-8 if i else 6), dia(-8) if i else None, 'pix',
                 cliente_id=v['cliente_id'], pacote_id=v['pacote_id'], reserva_id=v['reserva_id'])
    # seis meses de despesas e receitas extras
    for k in range(h.month - 1, -1, -1):  # de janeiro até o mês atual
        y, m = divmod(h.year * 12 + h.month - 1 - k, 12)
        ini = date(y, m + 1, 1)
        fim = (date(y + (m + 1) // 12, (m + 1) % 12 + 1, 1) - timedelta(days=1)).isoformat()
        base = con.execute("SELECT COALESCE(SUM(valor_centavos), 0) FROM lancamentos WHERE categoria = 'venda' AND status != 'cancelado' AND competencia BETWEEN ? AND ?", (ini.isoformat(), fim)).fetchone()[0]
        itens = [('operacional', 'Aluguel da sala comercial', 180000, 5, None), ('salario', 'Salários e encargos da equipe', 520000, 5, None), ('operacional', 'Internet e telefonia', 35000, 10, None),
                 ('operacional', 'Licenças do sistema de gestão (demonstração)', 40000, 10, None), ('marketing', 'Anúncios em redes sociais', rnd.randint(80000, 150000), 15, None),
                 ('imposto', 'Impostos sobre vendas (6%, valor fictício)', base * 6 // 100, 20, None), ('fornecedor', 'Hospedagens (Hotel Serra Verde e Pousada Brisa do Mar)', base * 18 // 100, 12, 'Pousada Brisa do Mar'),
                 ('fornecedor', 'Transporte e passeios (Trans Litoral e Buggy & Cia)', base * 12 // 100, 18, 'Trans Litoral Turismo')]
        for cat, desc, valor, d, f in itens:
            if valor <= 0:
                continue
            venc = date(y, m + 1, d).isoformat()
            esquecida = k == 1 and cat in ('marketing', 'fornecedor') or k == 3 and cat == 'operacional' and 'Internet' in desc  # atrasos de demonstração
            pago = None if esquecida or venc > h.isoformat() else (date.fromisoformat(venc) + timedelta(days=rnd.randint(0, 3))).isoformat()
            if pago and pago > h.isoformat():
                pago = h.isoformat()
            novo('pagar', cat, desc, valor, ini.isoformat(), venc, pago, rnd.choice(('pix', 'transferencia', 'boleto')), fornecedor_id=forn.get(f))
        for desc, valor, d in (('Comissão de parceiros (hotéis e passeios)', base * 4 // 100, 25), ('Taxa de serviço de roteiros personalizados', rnd.randint(60000, 90000), 28)):
            venc = date(y, m + 1, d).isoformat()
            novo('receber', 'receita_extra', desc, valor, ini.isoformat(), venc, venc if venc <= h.isoformat() and not (k == 0 and 'Taxa' in desc) else None, 'pix')
    con.commit()


CAMPANHAS = [  # campos de marketing_service + datas em dias a partir de hoje; tudo fictício
    dict(tipo='promocao', titulo='Verão nos Lençóis', codigo='VERAO10', desconto_tipo='percentual', desconto_valor=10, ini=-20, fim=40, pacote='lencois-maranhenses', banner=1, cor='azul',
         descricao='Dez por cento em saídas de dezembro a fevereiro (demonstrativa).'),
    dict(tipo='cupom', titulo='Semana do Nordeste', codigo='NORDESTE15', desconto_tipo='percentual', desconto_valor=15, teto=60000, minimo=150000, ini=-5, fim=25, limite=200, banner=1, cor='laranja',
         descricao='Quinze por cento em qualquer viagem a partir de R$ 1.500, com desconto de até R$ 600 (demonstrativa).'),
    dict(tipo='sazonal', titulo='Lua de mel em Gramado', codigo='GRAMADO20', desconto_tipo='percentual', desconto_valor=20, ini=10, fim=70, destino='gramado', banner=1, cor='roxo',
         descricao='Campanha de inverno para casais em Gramado, com início na semana que vem (demonstrativa).'),
    dict(tipo='cupom', titulo='Black Val', codigo='BLACKVAL', desconto_tipo='percentual', desconto_valor=25, ini=-90, fim=-60, status='encerrada',
         descricao='Campanha encerrada, mantida para consulta.'),
    dict(tipo='cupom', titulo='Família em viagem', codigo='FAMILIA10', desconto_tipo='percentual', desconto_valor=10, minimo=300000, ini=-30, fim=60,
         descricao='Dez por cento em viagens de R$ 3.000 ou mais, pensadas para grupos de 4 pessoas ou mais (demonstrativa).'),
    dict(tipo='relampago', titulo='Relâmpago de sexta', codigo='RELAMPAGO30', desconto_tipo='percentual', desconto_valor=30, teto=40000, ini=-1, fim=2, limite=30, banner=1, cor='roxo',
         descricao='Trinta por cento por poucos dias, com desconto de até R$ 400 e só 30 usos (demonstrativa).'),
    dict(tipo='sazonal', titulo='Natal em Jericoacoara', codigo='NATAL150', desconto_tipo='fixo', desconto_valor=15000, ini=-10, fim=35, destino='jericoacoara', cor='verde',
         descricao='R$ 150 de desconto em viagens a Jericoacoara para passar o fim de ano na praia (demonstrativa).'),
    dict(tipo='destaque', titulo='Maragogi em destaque', ini=-10, fim=60, pacote='maragogi', cor='azul', descricao='As piscinas naturais de Maragogi são o destaque da temporada (demonstrativa).'),
    dict(tipo='promocao', titulo='Carnaval em Salvador', codigo='SALVADOR12', desconto_tipo='percentual', desconto_valor=12, ini=55, fim=85, destino='salvador', status='rascunho',
         descricao='Rascunho de campanha de carnaval, ainda não publicada (demonstrativa).'),
    dict(tipo='cupom', titulo='Boas-vindas', codigo='BEMVINDO100', desconto_tipo='fixo', desconto_valor=10000, minimo=80000, ini=-60, fim=120, limite=100, publica=0,
         descricao='Cupom privado para o primeiro pedido, enviado por e-mail (demonstrativo).'),
]


def completar_marketing(con, promocoes_antigas, demo):
    """Banco antigo: as promoções simples viram campanhas do tipo cupom. Com `demo`, cria as campanhas fictícias e o movimento (eventos) delas."""
    if promocoes_antigas:
        con.execute("""INSERT OR IGNORE INTO campanhas (tipo, titulo, descricao, codigo, desconto_tipo, desconto_valor, inicio, fim, pacote_id, status)
                       SELECT 'cupom', titulo, descricao, codigo, 'percentual', desconto_percentual, inicio, fim, pacote_id, CASE WHEN ativo = 1 THEN 'publicada' ELSE 'encerrada' END FROM promocoes""")
    if not demo:
        return
    pacotes = {r['slug']: r['id'] for r in con.execute('SELECT slug, id FROM pacotes')}
    destinos = {r['slug']: r['id'] for r in con.execute('SELECT slug, id FROM destinos')}
    dia = lambda n: (hoje() + timedelta(days=n)).isoformat()
    for c in CAMPANHAS:
        con.execute("""INSERT OR IGNORE INTO campanhas (tipo, titulo, descricao, codigo, desconto_tipo, desconto_valor, minimo_centavos, teto_centavos, inicio, fim, limite_uso,
                       pacote_id, destino_id, banner, banner_cor, publica, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (c['tipo'], c['titulo'], c['descricao'], c.get('codigo'), c.get('desconto_tipo', 'nenhum'), c.get('desconto_valor', 0), c.get('minimo', 0), c.get('teto'), dia(c['ini']), dia(c['fim']),
                     c.get('limite'), pacotes.get(c.get('pacote')), destinos.get(c.get('destino')), c.get('banner', 0), c.get('cor', 'azul'), c.get('publica', 1), c.get('status', 'publicada')))
    rnd = random.Random(2026)
    sem_movimento = "SELECT * FROM campanhas WHERE status != 'rascunho' AND inicio <= ? AND NOT EXISTS (SELECT 1 FROM campanha_eventos e WHERE e.campanha_id = campanhas.id)"
    for c in con.execute(sem_movimento, (hoje().isoformat(),)).fetchall():
        ini, fim = date.fromisoformat(c['inicio']), min(date.fromisoformat(c['fim']), hoje())
        dias = (fim - ini).days + 1
        vistas = dias * rnd.randint(10, 35) if c['publica'] else 0
        pedidos = max(int(max(vistas, dias * 12) * rnd.uniform(.03, .08)), 3)
        if c['limite_uso']:
            pedidos = min(pedidos, int(c['limite_uso'] * .8))
        convertidos = int(pedidos * rnd.uniform(.2, .45))
        linhas = [(c['id'], t, f"{(ini + timedelta(days=rnd.randrange(dias))).isoformat()} {rnd.randint(8, 22):02d}:{rnd.randint(0, 59):02d}:00")
                  for t, n in (('visualizacao', vistas), ('solicitacao', pedidos), ('conversao', convertidos)) for _ in range(n)]
        con.executemany('INSERT INTO campanha_eventos (campanha_id, tipo, quando) VALUES (?,?,?)', linhas)
        if c['codigo']:
            con.execute('UPDATE campanhas SET usos = ? WHERE id = ?', (pedidos, c['id']))


def completar_mapa(con):
    """Pontos demonstrativos do mapa; só entram se a tabela está vazia. Destinos e hotéis aparecem no mapa direto das suas tabelas."""
    from . import mapa_data as md
    from .services.catalogo_service import _slug
    if con.execute('SELECT 1 FROM pontos_mapa').fetchone():
        return
    for cat, nome, dest, lat, lon, local, desc in md.PONTOS:
        d = con.execute('SELECT id, regiao, cidade, uf FROM destinos WHERE slug = ?', (dest,)).fetchone()
        if not d:
            continue
        con.execute('INSERT OR IGNORE INTO pontos_mapa (slug, categoria, nome, destino_id, regiao, descricao, endereco, info, latitude, longitude) VALUES (?,?,?,?,?,?,?,?,?,?)',
                    (_slug(nome), cat, nome, d['id'], d['regiao'], desc, f"{local}, {d['cidade']}-{d['uf']} (endereço demonstrativo)", md.CATEGORIAS[cat][4], lat, lon))


COMENTARIOS_DEMO = [
    'Viagem muito bem organizada, o guia conhecia cada detalhe do roteiro e os horários foram cumpridos.',
    'A hospedagem superou o esperado: quarto limpo, café da manhã farto e equipe sempre disponível.',
    'Passeios incríveis! Só achei o tempo em alguns pontos curto, mas voltaria com certeza.',
    'O atendimento da agência foi rápido antes e durante a viagem, resolveram tudo pelo WhatsApp.',
    'Boa experiência no geral. O transporte atrasou um pouco na ida, mas compensou na estadia.',
    'Paisagens lindas e roteiro equilibrado entre descanso e aventura. Recomendo para casais.',
    'Fomos em família e as crianças adoraram. Tudo muito seguro e com bom custo-benefício.',
    'Hotel bem localizado e passeios nos horários certos. Faltou só mais opções de restaurantes.',
]


def completar_social(con):
    """Avaliações e indicações de demonstração, a partir das reservas que já existem. Só semeia se as tabelas estão vazias."""
    from datetime import datetime
    from .services import indicacao_service
    agora = datetime.now().isoformat(timespec='seconds')
    if not con.execute('SELECT 1 FROM avaliacoes').fetchone():
        itens = con.execute('''SELECT i.id, i.pacote_id, p.destino_id, r.cliente_id FROM reserva_itens i JOIN reservas r ON r.id = i.reserva_id
                               JOIN pacotes p ON p.id = i.pacote_id WHERE r.status = 'concluida' ORDER BY i.id LIMIT 24''').fetchall()
        for n, it in enumerate(itens):
            nota = (5, 5, 4, 5, 4, 3, 5, 4)[n % 8]
            status = 'rejeitada' if n == 7 else 'pendente' if n in (5, 11, 17) else 'aprovada'
            con.execute('''INSERT INTO avaliacoes (item_id, cliente_id, destino_id, pacote_id, nota, nota_hospedagem, nota_atendimento, nota_passeios, comentario, status, motivo, criado_em, atualizado_em)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (it['id'], it['cliente_id'], it['destino_id'], it['pacote_id'], nota, min(5, nota + (n % 2)), 5 if n % 3 else 4, max(1, nota - (n % 2)),
                         COMENTARIOS_DEMO[n % 8], status, 'Comentário fora do tema (demonstração).' if status == 'rejeitada' else None, agora, agora))
            if status == 'aprovada':
                con.execute("UPDATE avaliacoes SET moderado_em = ? WHERE item_id = ?", (agora, it['id']))
    if not con.execute('SELECT 1 FROM indicacoes').fetchone():
        pagos = [r[0] for r in con.execute("SELECT DISTINCT r.cliente_id FROM reservas r JOIN pagamentos p ON p.reserva_id = r.id AND p.status = 'aprovado' ORDER BY r.cliente_id")]
        todos = [r[0] for r in con.execute('SELECT id FROM clientes ORDER BY id')]
        sem = [c for c in todos if c not in pagos]
        if len(pagos) >= 5 and len(sem) >= 2:
            ind_a, ind_b = pagos[0], pagos[1]
            for c in (ind_a, ind_b):
                indicacao_service.codigo_do(con, c)
            plano = [(ind_a, pagos[2], 'convertida'), (ind_a, pagos[3], 'convertida'), (ind_b, pagos[4], 'convertida'), (ind_a, sem[0], 'cadastrada'), (ind_b, sem[1], 'recusada')]
            for a, b, st in plano:
                cod = con.execute('SELECT codigo_indicacao FROM clientes WHERE id = ?', (a,)).fetchone()[0]
                con.execute('INSERT INTO indicacoes (indicador_id, indicado_id, codigo, status, motivo, criado_em) VALUES (?,?,?,?,?,?)',
                            (a, b, cod, 'recusada' if st == 'recusada' else 'cadastrada', 'Mesmo telefone de quem indicou (demonstração).' if st == 'recusada' else None, '2020-01-01T00:00:00'))
            indicacao_service.sincronizar(con)
            b = con.execute("SELECT id FROM beneficios WHERE status = 'liberado' ORDER BY id LIMIT 1").fetchone()
            if b:
                con.execute("UPDATE beneficios SET status = 'utilizado', utilizado_em = ? WHERE id = ?", (agora, b['id']))


LEGENDAS_MACEIO = ['Orla da Praia de Pajuçara, em Maceió, com coqueiral, quiosques e mar de cor turquesa, vista de cima',
                   'Vista aérea da orla de Ponta Verde, em Maceió, com o mirante Marco dos Corais avançando sobre os recifes e o mar azul-esverdeado',
                   'Jangadas coloridas e banhistas sobre os recifes das piscinas naturais de Pajuçara, em Maceió, vistas de cima',
                   'Vista aérea da orla de Maceió, com a baía de águas azul-turquesa, o coqueiral e os prédios ao longo da praia',
                   'Mirante Marco dos Corais, em Maceió, com passarela de vidro sobre os recifes, placa de identificação e coqueiros ao fundo',
                   'Jangadas de velas coloridas ancoradas em águas rasas e cristalinas das piscinas naturais de Maceió']


LEGENDAS_SAO_MIGUEL = ['Vista aérea de uma baía de águas azul-turquesa com a fileira de coqueiros e a faixa de areia clara em São Miguel dos Milagres',
                       'Vista aérea do litoral de São Miguel dos Milagres, com recifes de águas claras de um lado e o coqueiral que acompanha a praia do outro',
                       'Praia de São Miguel dos Milagres onde um riacho encontra o mar, com guarda-sol de palha, espreguiçadeiras e coqueiros ao fundo',
                       'Vista de cima de um coqueiral junto à praia de areia branca e mar verde-azulado em São Miguel dos Milagres',
                       'Capela branca à beira da praia, entre vegetação rasteira e coqueiros, em São Miguel dos Milagres',
                       'Barcos de passeio em águas rasas e transparentes diante da praia de São Miguel dos Milagres']
FOTOS_ENVIADAS = {'maceio': LEGENDAS_MACEIO, 'sao-miguel-dos-milagres': LEGENDAS_SAO_MIGUEL}  # fotos em images/destinos/<slug>/ (ver CREDITOS.md); capa + uma por legenda restante


def completar_fotos_enviadas(con):
    """Destinos com fotos enviadas pelo cliente ganham capa e galeria. Idempotente e só vale enquanto o destino ainda não tem fotos."""
    for slug, legendas in FOTOS_ENVIADAS.items():
        con.execute('UPDATE destinos SET fotos = ?, legendas = ? WHERE slug = ? AND fotos = 0', (len(legendas) - 1, json.dumps(legendas, ensure_ascii=False), slug))


DESTAQUES_EXPANSAO = ('paris', 'roma', 'lisboa', 'nova-york', 'toquio', 'buenos-aires', 'cidade-do-cabo', 'sydney', 'pipa', 'fernando-de-noronha', 'chapada-diamantina', 'paraty')


def completar_expansao(con):
    """Expansão do catálogo: 186 destinos (81 do Brasil, 105 do exterior) lidos de destinos_expansao.json, sem fotos (as imagens dependem de fontes
    externas e licenças). Roda uma vez, quando o banco ainda não tem a coluna `continente`; destino que já existe com o mesmo endereço (slug) é preservado."""
    from .services.catalogo_service import _slug
    from .services.destino_service import UFS, _regiao_pacotes
    con.execute("UPDATE destinos SET continente = 'América do Sul' WHERE pais = 'Brasil' AND continente = ''")
    arquivo = os.path.join(os.path.dirname(__file__), 'destinos_expansao.json')
    with open(arquivo, encoding='utf-8') as f:
        dados = json.load(f)
    for d in dados:
        slug = _slug(d['nome'])
        existe = con.execute('SELECT 1 FROM destinos WHERE slug = ? OR (lower(nome) = lower(?) AND pais = ?)', (slug, d['nome'], d['pais'])).fetchone()
        if existe:
            continue
        estado = UFS[d['uf']][0] if d['uf'] else d['estado']
        con.execute('''INSERT INTO destinos (slug, nome, pais, uf, estado, cidade, regiao, descricao, categorias, pontos, atracoes, melhor_epoca, passeios, latitude, longitude,
                       fotos, publicado, continente, duracao, experiencia, destaque) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,1,?,?,?,?)''',
                    (slug, d['nome'], d['pais'], d['uf'], estado, d['cidade'], _regiao_pacotes(d['pais'], d['uf']), d['descricao'], json.dumps(d['cats']),
                     json.dumps(d['pontos'], ensure_ascii=False), json.dumps(d['atracoes'], ensure_ascii=False), d['epoca'], json.dumps(d['passeios'], ensure_ascii=False),
                     d['lat'], d['lon'], d['continente'], d['duracao'], d['exp'], int(slug in DESTAQUES_EXPANSAO)))
