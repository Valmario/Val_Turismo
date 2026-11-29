"""Painel administrativo com o servidor de verdade: todas as seções, cadastro/edição/exclusão, permissões e celular.
Rode da raiz do projeto: python3 -I tests/test_admin_live.py   (SHOTS=pasta salva uma captura de cada seção)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5065, 'http://127.0.0.1:5065'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
SECOES = ['dashboard', 'clientes', 'destinos', 'pacotes', 'servicos', 'reservas', 'orcamentos', 'financeiro', 'promocoes', 'avaliacoes', 'indicacoes', 'fornecedores', 'atendimento', 'crm', 'relatorios', 'usuarios', 'configuracoes']


def entrar(pg, email, senha, largura=1280):
    pg.goto(B + '/admin.html'); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.fill('#form-entrar [name=senha]', senha); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector('#adm-menu a')


def ir(pg, sec):
    pg.click(f'#adm-menu a[data-id={sec}]'); pg.wait_for_function(f"location.hash === '#{sec}' && document.querySelector('.adm-secao') && document.querySelector('.adm-secao').children.length > 0")
    pg.wait_for_timeout(350)


def salvar(pg, **campos):
    pg.wait_for_selector('#dlg-form[open]')
    for n, v in campos.items():
        c = pg.locator(f'#dlg-campos [name={n}]')
        c.select_option(v) if c.evaluate('e => e.tagName') == 'SELECT' else c.fill(str(v))
    pg.click('#form-dialogo button[type=submit]'); pg.wait_for_selector('#dlg-form[open]', state='detached')


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        pg.goto(B + '/admin.html'); pg.wait_for_selector('#form-entrar:visible')
        assert 'Entre com uma conta da equipe' in pg.inner_text('#adm-aviso')
        pg.fill('#form-entrar [name=email]', 'cliente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Cliente@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_function("document.querySelector('#adm-aviso').textContent.includes('só da equipe')")  # cliente não passa
        if SHOTS: pg.screenshot(path=f'{SHOTS}/admin-login.png')
        pg.evaluate("fetch('/api/auth/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})")
        entrar(pg, 'admin@valturismo.example', 'Admin@2026demo')
        assert [a.get_attribute('data-id') for a in pg.query_selector_all('#adm-menu a')] == SECOES

        # 1) as 15 seções abrem com conteúdo
        for sec in SECOES:
            ir(pg, sec)
            assert pg.inner_text('#adm-titulo') and 'alert' not in (pg.get_attribute('.adm-secao p', 'role') or ''), sec
            if SHOTS: pg.screenshot(path=f'{SHOTS}/admin-{sec}.png', full_page=True)
        ir(pg, 'dashboard')
        t = pg.inner_text('.adm-secao')
        for parte in ('Total de clientes', 'Reservas', 'Orçamentos pendentes', 'Pacotes cadastrados', 'Faturamento simulado', 'Destinos mais procurados', 'Pacotes mais vendidos', 'Faturamento mensal'): assert parte in t, parte
        assert pg.locator('.adm-svg svg').count() == 3 and pg.locator('.adm-barra').count() >= 24

        # 2) cliente: cadastro, edição, busca e exclusão
        ir(pg, 'clientes'); pg.click('text=Novo cliente')
        salvar(pg, nome='Zeca Teste', email='zeca@valturismo.example', telefone='85911223344', cidade='Aquiraz', senha='Zeca2027senha')
        pg.fill('.adm-busca', 'zeca'); pg.wait_for_selector('tr:has-text("Zeca Teste")')
        pg.locator('tr:has-text("Zeca Teste")').get_by_role('button', name='Editar').click(); salvar(pg, cidade='Eusébio', endereco='Rua Teste, 1')
        pg.wait_for_selector('tr:has-text("Eusébio")')
        pg.on('dialog', lambda d: d.accept())
        pg.locator('tr:has-text("Zeca Teste")').get_by_role('button', name='Excluir').click(); pg.wait_for_function("!document.querySelector('.adm-secao').textContent.includes('Zeca Teste')")

        # 3) promoção, fornecedor e usuário da equipe
        ir(pg, 'promocoes'); pg.click('text=Nova campanha')
        salvar(pg, titulo='Promo Teste', codigo='teste30', desconto_tipo='percentual', desconto=30, inicio='2026-12-01', fim='2026-12-31')
        pg.wait_for_selector('tr:has-text("TESTE30")'); pg.locator('tr:has-text("TESTE30")').get_by_role('button', name='Excluir').click(); pg.wait_for_function("!document.querySelector('.adm-secao').textContent.includes('TESTE30')")
        ir(pg, 'fornecedores'); pg.click('text=Novo fornecedor')
        salvar(pg, nome='Fornecedor Teste (fictício)', categoria='passeios', contato='Zé', telefone='85930001111', email='f@teste.example', cidade='Fortaleza'); pg.wait_for_selector('tr:has-text("Fornecedor Teste")')
        pg.locator('tr:has-text("Fornecedor Teste")').get_by_role('button', name='Desativar').click(); pg.wait_for_selector('tr:has-text("Fornecedor Teste"):has-text("Inativo")')
        ir(pg, 'usuarios'); pg.click('text=Novo usuário'); salvar(pg, nome='Rita Equipe', email='rita@valturismo.example', papel='atendente', senha='Rita2027senha'); pg.wait_for_selector('tr:has-text("Rita Equipe")')
        pg.locator('tr:has-text("Ana Admin")').get_by_role('button', name='Editar').click(); pg.wait_for_selector('#dlg-form[open]')
        pg.select_option('#dlg-campos [name=papel]', 'atendente'); pg.click('#form-dialogo button[type=submit]')  # o admin não rebaixa a si mesmo
        pg.wait_for_function("document.querySelector('#form-dialogo .reserva-resumo').textContent.includes('próprio perfil')"); pg.click('#dlg-cancelar')

        # 4) reservas, financeiro, relatório e configurações
        ir(pg, 'reservas'); pg.click('text=Nova reserva')
        pg.wait_for_selector('#dlg-form[open]'); pg.select_option('#dlg-campos [name=pacote]', 'jericoacoara'); pg.fill('#dlg-campos [name=data_desejada]', '2027-03-10'); pg.click('#form-dialogo button[type=submit]'); pg.wait_for_selector('#dlg-form[open]', state='detached')
        pg.wait_for_selector('tr:has-text("Pendente")')
        ir(pg, 'financeiro'); pg.click('.adm-abas button:has-text("Pagamentos")'); pg.select_option('.adm-barra-ferramentas [name=status]', 'pendente'); pg.wait_for_selector('button:has-text("Compensar")')
        antes = pg.locator('button:has-text("Compensar")').count(); pg.locator('button:has-text("Compensar")').first.click()
        pg.wait_for_function(f"[...document.querySelectorAll('.adm-secao button')].filter(b => b.textContent === 'Compensar').length === {antes - 1}")
        ir(pg, 'relatorios')
        with pg.expect_download() as d: pg.click('text=Baixar CSV')
        assert d.value.suggested_filename == 'relatorio-vendas.csv'
        ir(pg, 'configuracoes'); pg.fill('[name=horario]', 'Seg a sex, 9h às 17h'); pg.click('text=Salvar configurações'); pg.wait_for_function("document.querySelector('.adm-secao .reserva-resumo').textContent.includes('salvas')")
        ir(pg, 'pacotes'); pg.locator('tr:has-text("Bora pra Jeri")').get_by_role('button', name='Roteiro').click(); pg.wait_for_selector('tr:has-text("Documentos")')
        if SHOTS: pg.screenshot(path=f'{SHOTS}/admin-roteiro-pacote.png', full_page=True)
        pg.click('text=Novo item'); salvar(pg, dia=2, horario='19:00', titulo='Jantar de teste'); pg.wait_for_selector('tr:has-text("Jantar de teste")')
        pg.locator('tr:has-text("Jantar de teste")').get_by_role('button', name='Excluir').click(); pg.wait_for_function("!document.querySelector('.adm-secao').textContent.includes('Jantar de teste')")
        pg.click('text=Saídas'); pg.wait_for_selector('.adm-tabela td')

        # 5) atendente: só 6 seções e nenhuma operação de admin
        a = b.new_page(viewport={'width': 1280, 'height': 900}); a.on('pageerror', lambda e: erros.append(str(e)))
        entrar(a, 'atendente@valturismo.example', 'Atende@2026demo')
        assert [x.get_attribute('data-id') for x in a.query_selector_all('#adm-menu a')] == ['dashboard', 'clientes', 'reservas', 'orcamentos', 'avaliacoes', 'atendimento', 'crm']
        a.goto(B + '/admin.html#financeiro'); a.wait_for_selector('#adm-menu a'); a.wait_for_timeout(500); assert a.inner_text('#adm-titulo') == 'Dashboard'  # seção que não é dele cai no dashboard
        ir(a, 'clientes'); assert a.locator('text=Novo cliente').count() == 0 and a.locator('button:has-text("Excluir")').count() == 0
        ir(a, 'reservas'); assert a.locator('text=Nova reserva').count() == 0 and a.locator('button:has-text("Excluir")').count() == 0 and a.locator('button:has-text("Cancelar")').count() > 0
        ir(a, 'orcamentos'); assert a.locator('text=Nova proposta').count() == 1; a.click('.adm-abas button[data-k=solicitacoes]'); a.wait_for_selector('text=Novo pedido'); assert a.locator('text=Novo pedido').count() == 1 and a.locator('button:has-text("Excluir")').count() == 0
        ir(a, 'atendimento'); a.locator('tbody tr').first.get_by_role('button', name='Editar').click(); salvar(a, status='em_andamento', resposta='Resposta do atendente de teste.')
        assert a.evaluate("fetch('/api/painel/financeiro').then(r => r.status)") == 403
        if SHOTS: ir(a, 'dashboard'); a.screenshot(path=f'{SHOTS}/admin-atendente.png', full_page=True)

        # 6) celular: sem rolagem horizontal em todas as seções, tema escuro
        m = b.new_page(viewport={'width': 375, 'height': 800}); m.on('pageerror', lambda e: erros.append(str(e)))
        entrar(m, 'admin@valturismo.example', 'Admin@2026demo'); m.evaluate("document.documentElement.dataset.tema = 'escuro'")
        for sec in SECOES:
            ir(m, sec); w = m.evaluate('document.documentElement.scrollWidth'); assert w <= 376, (sec, w)
            if SHOTS and sec in ('dashboard', 'clientes'): m.screenshot(path=f'{SHOTS}/admin-mobile-{sec}.png', full_page=True)
        assert not erros, erros
        b.close()
    print('OK: painel administrativo')
finally:
    srv.terminate()
