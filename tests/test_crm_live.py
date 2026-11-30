"""CRM com o servidor de verdade: funil, ficha do cliente, contatos, lembretes, conversão, atalhos e celular.
Rode da raiz do projeto: python3 -I tests/test_crm_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5067, 'http://127.0.0.1:5067'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ABAS = {'funil': 'Funil de vendas', 'clientes': 'Clientes', 'lembretes': 'Lembretes', 'conversao': 'Conversão'}


def entrar(pg, email, senha):
    pg.goto(B + '/admin.html#crm'); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.fill('#form-entrar [name=senha]', senha); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector('.adm-funil .adm-op')


def aba(pg, k):
    pg.click(f'.adm-abas button[data-k={k}]'); pg.wait_for_timeout(500)


def salvar(pg, **campos):
    pg.wait_for_selector('#dlg-form[open]')
    for n, v in campos.items():
        c = pg.locator(f'#dlg-campos [name={n}]')
        c.select_option(v) if c.evaluate('e => e.tagName') == 'SELECT' else c.fill(str(v))
    pg.click('#form-dialogo button[type=submit]'); pg.wait_for_selector('#dlg-form[open]', state='detached')


def qtd(pg, etapa):
    return int(pg.inner_text(f'.adm-coluna.{etapa} > .adm-coluna-topo small').split()[0])


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        entrar(pg, 'admin@valturismo.example', 'Admin@2026demo')

        # 1) funil: 7 colunas, indicadores e filtros
        assert pg.locator('.adm-coluna').count() == 7 and [pg.inner_text(f'.adm-coluna:nth-child({i}) > .adm-coluna-topo strong') for i in (1, 7)] == ['Novo contato', 'Oportunidade perdida']
        topo = pg.inner_text('.adm-secao')
        for parte in ('Clientes potenciais', 'Clientes recorrentes', 'Clientes inativos', 'Oportunidades abertas', 'Lembretes atrasados'): assert parte in topo, parte
        if SHOTS: pg.screenshot(path=f'{SHOTS}/crm-funil.png', full_page=True)
        total = pg.locator('.adm-op').count()
        pg.select_option('.adm-barra-ferramentas select[aria-label="Filtrar por origem"]', 'whatsapp'); pg.wait_for_timeout(500)
        assert 0 < pg.locator('.adm-op').count() < total
        pg.select_option('.adm-barra-ferramentas select[aria-label="Filtrar por origem"]', ''); pg.wait_for_timeout(500)

        # 2) mover uma oportunidade: etapa nova, contadores mudam; perder pede o motivo
        antes = qtd(pg, 'negociacao')
        pg.locator('.adm-coluna.novo_contato .adm-op').first.locator('select').select_option('negociacao'); pg.wait_for_timeout(700)
        assert qtd(pg, 'negociacao') == antes + 1
        perdidas = qtd(pg, 'oportunidade_perdida')
        pg.locator('.adm-coluna.negociacao .adm-op').first.locator('select').select_option('oportunidade_perdida')
        pg.wait_for_selector('#dlg-form[open]'); pg.click('#form-dialogo button[type=submit]')  # sem motivo, a perda é recusada
        pg.wait_for_function("document.querySelector('#form-dialogo .reserva-resumo').textContent.includes('motivo da perda')")
        salvar(pg, motivo_perda='Escolheu outra agência'); pg.wait_for_timeout(500)
        assert qtd(pg, 'oportunidade_perdida') == perdidas + 1 and pg.locator('.adm-coluna.oportunidade_perdida >> text=Motivo: Escolheu outra agência').count() >= 1

        # 3) nova oportunidade
        pg.click('text=Nova oportunidade'); salvar(pg, titulo='Pacote família Gramado', valor='7200', origem='indicacao', etapa='orcamento_enviado')
        pg.wait_for_selector('.adm-op:has-text("Pacote família Gramado")')

        # 4) clientes: classificação, filtros, ficha completa, contato e lembrete
        aba(pg, 'clientes')
        assert pg.locator('.adm-selo:has-text("Inativo")').count() >= 1 and pg.locator('.adm-selo:has-text("Recorrente")').count() >= 1 and pg.locator('.adm-selo:has-text("Potencial")').count() >= 1
        pg.select_option('.adm-barra-ferramentas select[aria-label="Filtrar por classificação"]', 'inativo'); pg.wait_for_timeout(500)
        assert pg.locator('tbody tr').count() == 1 and 'Bruno Teixeira' in pg.inner_text('tbody')
        if SHOTS: pg.screenshot(path=f'{SHOTS}/crm-clientes.png', full_page=True)
        pg.click('tbody .adm-link'); pg.wait_for_selector('.adm-ficha-topo')
        ficha = pg.inner_text('.adm-secao')
        for parte in ('Dados do cliente', 'Oportunidades', 'Histórico de compras e reservas', 'Histórico de orçamentos', 'Registro de contatos', 'Histórico de atendimento', 'Lembretes comerciais', 'CPF (demonstrativo)', 'DEMO-'): assert parte.lower() in ficha.lower(), parte
        if SHOTS: pg.screenshot(path=f'{SHOTS}/crm-ficha.png', full_page=True)
        pg.click('text=Novo contato'); salvar(pg, tipo='contato', canal='whatsapp', resumo='Ofereci a promoção de reativação.')
        pg.wait_for_selector('td:has-text("Ofereci a promoção de reativação.")')
        pg.click('text=Novo lembrete'); salvar(pg, titulo='Ligar para reativar o cliente', vencimento='2030-01-15'); pg.wait_for_selector('td:has-text("Ligar para reativar o cliente")')
        pg.click('text=Editar dados'); salvar(pg, preferencias='praia, família, baixa temporada', estado='CE', cpf='DEMO-7777'); pg.wait_for_selector('dd:has-text("DEMO-7777")')
        pg.click('text=← Clientes'); pg.wait_for_selector('.adm-tabela')
        pg.click('text=Novo cliente'); salvar(pg, nome='Paula Nova', email='paula.nova@demo.valturismo.example', telefone='85988887777', whatsapp='85988887777', cidade='Eusébio', estado='CE', cpf='DEMO-8888', preferencias='serra')
        pg.wait_for_selector('.adm-ficha-topo:has-text("Paula Nova")'); assert 'Potencial' in pg.inner_text('.adm-ficha-topo') and 'Esqueci minha senha' in pg.inner_text('.adm-aviso')

        # 5) lembretes e conversão
        aba(pg, 'lembretes'); assert pg.locator('.adm-selo:has-text("Atrasado")').count() >= 1
        pg.locator('tbody tr').first.get_by_role('button', name='Concluir').click(); pg.wait_for_timeout(500)
        aba(pg, 'conversao'); pg.wait_for_selector('.adm-hbarras')
        t = pg.inner_text('.adm-secao')
        for parte in ('Taxa de conversão', 'Tempo até fechar', 'Funil de conversão', 'Por origem', 'Por responsável', 'Motivos de perda', 'Oportunidades criadas e vendas por mês'): assert parte in t, parte
        assert pg.locator('.adm-svg svg').count() == 1 and pg.locator('.adm-hbarra').count() >= 7
        if SHOTS: pg.screenshot(path=f'{SHOTS}/crm-conversao.png', full_page=True)
        with pg.expect_download() as d: pg.click('text=Baixar CSV')
        assert d.value.suggested_filename == 'crm-oportunidades.csv'
        pg.fill('.adm-barra-ferramentas [name=de]', '2999-01-01'); pg.click('text=Gerar'); pg.wait_for_timeout(500)
        assert 'em 0 oportunidade(s)' in pg.inner_text('.adm-secao')  # período sem oportunidades

        # 6) atalhos: do cadastro de clientes e das reservas direto para a ficha
        pg.goto(B + '/admin.html#clientes'); pg.wait_for_selector('.adm-tabela td'); pg.locator('tbody tr').first.get_by_role('button', name='CRM').click(); pg.wait_for_selector('.adm-ficha-topo')
        pg.goto(B + '/admin.html#reservas'); pg.wait_for_selector('.adm-tabela td'); pg.locator('tbody tr').first.get_by_role('button', name='CRM').click(); pg.wait_for_selector('.adm-ficha-topo')
        assert '#crm/cliente/' in pg.url

        # 7) atendente: usa o CRM, mas não exclui oportunidades nem contatos
        a = b.new_page(viewport={'width': 1280, 'height': 900}); a.on('pageerror', lambda e: erros.append(str(e)))
        entrar(a, 'atendente@valturismo.example', 'Atende@2026demo')
        assert a.locator('.adm-op button:has-text("Excluir")').count() == 0 and a.locator('.adm-op select').count() > 0
        aba(a, 'clientes'); a.click('tbody .adm-link >> nth=0'); a.wait_for_selector('.adm-ficha-topo')
        assert a.locator('button:has-text("Excluir")').count() == 0 and a.locator('text=Editar dados').count() == 1
        a.click('text=Editar dados'); a.wait_for_selector('#dlg-form[open]'); assert a.locator('#dlg-campos [name=nome]').count() == 0 and a.locator('#dlg-campos [name=whatsapp]').count() == 1  # nome e e-mail só o admin muda
        a.click('#dlg-cancelar')

        # 8) celular: nenhuma aba cria rolagem horizontal da página
        m = b.new_page(viewport={'width': 375, 'height': 800}); m.on('pageerror', lambda e: erros.append(str(e)))
        entrar(m, 'admin@valturismo.example', 'Admin@2026demo'); m.evaluate("document.documentElement.dataset.tema = 'escuro'")
        for k in ABAS:
            aba(m, k); w = m.evaluate('document.documentElement.scrollWidth'); assert w <= 376, (k, w)
            if SHOTS and k == 'funil': m.screenshot(path=f'{SHOTS}/crm-mobile-funil.png')
        m.click('.adm-abas button[data-k=clientes]'); m.wait_for_timeout(400); m.click('tbody .adm-link >> nth=0'); m.wait_for_selector('.adm-ficha-topo'); assert m.evaluate('document.documentElement.scrollWidth') <= 376
        assert not erros, erros
        b.close()
    print('OK: CRM')
finally:
    srv.terminate()
