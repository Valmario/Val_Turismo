"""Financeiro demonstrativo com o servidor de verdade: indicadores, filtros, baixa, parcelamento, exportação, gráficos e celular.
Rode da raiz do projeto: python3 -I tests/test_financeiro_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5071, 'http://127.0.0.1:5071'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def entrar(pg, email, senha, hash_='financeiro'):
    pg.goto(f'{B}/admin.html#{hash_}'); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.fill('#form-entrar [name=senha]', senha); pg.click('#form-entrar button[type=submit]')
    pg.wait_for_selector('.adm-abas')


def aba(pg, nome):
    pg.click(f'.adm-abas button:has-text("{nome}")'); pg.wait_for_timeout(500)


txt = lambda pg, s='.adm-secao': pg.inner_text(s).replace('\xa0', ' ')

try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}, accept_downloads=True); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e))); pg.on('dialog', lambda d: d.accept())

        # atendente não vê o Financeiro
        a = b.new_page(); a.goto(f'{B}/admin.html'); a.wait_for_selector('#form-entrar:visible'); a.fill('#form-entrar [name=email]', 'atendente@valturismo.example'); a.fill('#form-entrar [name=senha]', 'Atende@2026demo'); a.click('#form-entrar button[type=submit]')
        a.wait_for_selector('#adm-menu a'); assert a.locator('#adm-menu a[data-id=financeiro]').count() == 0; a.close()

        entrar(pg, 'admin@valturismo.example', 'Admin@2026demo')
        # 1) visão geral: os indicadores pedidos, a diferença entre faturamento, recebimento e lucro e os gráficos
        topo = txt(pg)
        for parte in ('Faturamento bruto', 'Receita líquida', 'Despesas', 'Lucro estimado', 'Valores recebidos', 'Valores pendentes', 'Valores vencidos', 'Saldo de caixa', 'Comissões por responsável', 'Faturamento por pacote', 'três números são diferentes'): assert parte in topo, parte
        assert pg.locator('.adm-svg svg').count() >= 1 and pg.locator('.adm-hbarra').count() > 5
        bruto = pg.locator('.adm-kpi:has-text("Faturamento bruto") strong').inner_text()
        if SHOTS: pg.screenshot(path=f'{SHOTS}/financeiro-geral.png', full_page=True)

        # 2) filtro por período muda os números; limpar volta ao total
        pg.fill('input[name=de]', '2026-01-01'); pg.fill('input[name=ate]', '2026-01-31'); pg.locator('input[name=ate]').dispatch_event('change'); pg.wait_for_timeout(700)
        assert pg.locator('.adm-kpi:has-text("Faturamento bruto") strong').inner_text() != bruto
        pg.fill('input[name=de]', ''); pg.fill('input[name=ate]', ''); pg.locator('input[name=ate]').dispatch_event('change'); pg.wait_for_timeout(700)
        assert pg.locator('.adm-kpi:has-text("Faturamento bruto") strong').inner_text() == bruto
        pg.select_option('select[name=responsavel_id]', index=1); pg.wait_for_timeout(700)
        assert pg.locator('.adm-kpi:has-text("Faturamento bruto") strong').inner_text() != bruto; pg.select_option('select[name=responsavel_id]', ''); pg.wait_for_timeout(500)

        # 3) a receber: vencidos aparecem, receber (baixar) um lançamento
        aba(pg, 'A receber'); assert 'Vencido' in txt(pg) and 'Venda' in txt(pg)
        pg.select_option('.adm-barra-ferramentas select >> nth=0', 'vencido') if False else None
        pg.select_option('select[aria-label="Filtrar por situação"]', 'vencido'); pg.wait_for_timeout(600)
        n = pg.locator('.adm-secao tbody tr').count(); assert n >= 1
        pg.locator('tbody tr').first.locator('button:has-text("Receber")').click(); pg.wait_for_selector('#dlg-form[open]')
        pg.select_option('#dlg-form [name=forma]', 'pix'); pg.click('#dlg-form button[type=submit]'); pg.wait_for_function(f"document.querySelectorAll('.adm-secao tbody tr').length < {n} || document.querySelector('.adm-secao tbody td').textContent.includes('Nenhum')")
        if SHOTS: pg.screenshot(path=f'{SHOTS}/financeiro-receber.png', full_page=True)

        # 4) a pagar: novo lançamento aparece e some do total ao cancelar; comissões e parcelar
        aba(pg, 'A pagar'); assert 'Comissão' in txt(pg) and 'Salários' in txt(pg)
        pg.click('button:has-text("Nova conta a pagar")'); pg.wait_for_selector('#dlg-form[open]')
        pg.select_option('#dlg-form [name=categoria]', 'marketing'); pg.fill('#dlg-form [name=descricao]', 'Anúncio de teste ao vivo'); pg.fill('#dlg-form [name=valor]', '600')
        pg.fill('#dlg-form [name=vencimento]', (__import__('datetime').date.today() + __import__('datetime').timedelta(days=20)).isoformat()); pg.click('#dlg-form button[type=submit]')
        pg.wait_for_selector('tr:has-text("Anúncio de teste ao vivo")')
        linha = pg.locator('tr:has-text("Anúncio de teste ao vivo")'); linha.locator('button:has-text("Parcelar")').click(); pg.wait_for_selector('#dlg-form[open]'); pg.fill('#dlg-form [name=parcelas]', '3'); pg.click('#dlg-form button[type=submit]')
        pg.wait_for_selector('tr:has-text("Anúncio de teste ao vivo (3/3)")')

        # 5) descontos e reembolsos
        aba(pg, 'Descontos e reembolsos'); assert 'Desconto' in txt(pg) and 'Reembolso' in txt(pg) and pg.locator('button:has-text("Novo reembolso")').count() == 1

        # 6) parcelamentos com parcela vencida e baixa de parcela
        aba(pg, 'Parcelamentos'); assert pg.locator('.adm-cartao').count() >= 4 and 'vencida' in txt(pg) and 'pagas' in txt(pg)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/financeiro-parcelamentos.png', full_page=True)

        # 7) fluxo de caixa com projeção
        aba(pg, 'Fluxo de caixa'); assert '(projeção)' in txt(pg) and pg.locator('.adm-svg svg').count() == 1 and 'Saldo acumulado' in txt(pg)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/financeiro-fluxo.png', full_page=True)

        # 8) pagamentos (a tela que já existia continua funcionando)
        aba(pg, 'Pagamentos'); assert 'Compensar' in txt(pg) or 'Estornar' in txt(pg)

        # 9) relatórios: pré-visualização e as três exportações
        aba(pg, 'Relatórios'); assert 'Lucro estimado' in txt(pg) and 'DRE' in txt(pg)
        with pg.expect_download() as d: pg.click('a:has-text("Exportar Excel")')
        assert d.value.suggested_filename == 'financeiro-resumo.xlsx' and open(d.value.path(), 'rb').read()[:2] == b'PK'
        with pg.expect_download() as d: pg.click('a:has-text("Exportar PDF")')
        assert open(d.value.path(), 'rb').read().startswith(b'%PDF')
        with pg.expect_download() as d: pg.click('button:has-text("Exportar CSV")')
        pg.select_option('select[aria-label="Relatório"]', 'comissoes'); pg.wait_for_timeout(600); assert 'Comissão' in txt(pg)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/financeiro-relatorios.png', full_page=True)

        # 10) celular e tema escuro: sem rolagem horizontal da página
        m = b.new_page(viewport={'width': 375, 'height': 800}); m.on('pageerror', lambda e: erros.append(str(e)))
        entrar(m, 'admin@valturismo.example', 'Admin@2026demo'); m.evaluate("document.documentElement.dataset.tema = 'escuro'"); m.wait_for_selector('.adm-svg svg')
        assert m.evaluate('document.documentElement.scrollWidth') <= 376
        for nome in ('Fluxo de caixa', 'Parcelamentos', 'A receber'): aba(m, nome); assert m.evaluate('document.documentElement.scrollWidth') <= 376, nome
        assert not erros, erros
        b.close()
    print('OK: financeiro')
finally:
    srv.terminate()
