"""Marketing e promoções com o servidor de verdade: banner, página pública, cupom no simulador, painel (criar, publicar, encerrar) e indicadores.
Rode da raiz do projeto: python3 -I tests/test_marketing_live.py   (SHOTS=pasta salva capturas)"""
import json, os, subprocess, sys, tempfile, time, urllib.request
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

PORTA, B = 5072, 'http://127.0.0.1:5072'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
dia = lambda n: (date.today() + timedelta(days=n)).isoformat()


def salvar(pg, **campos):
    pg.wait_for_selector('#dlg-form[open]')
    for n, v in campos.items():
        c = pg.locator(f'#dlg-campos [name={n}]')
        c.select_option(v) if c.evaluate('e => e.tagName') == 'SELECT' else c.fill(str(v))
    pg.click('#form-dialogo button[type=submit]'); pg.wait_for_selector('#dlg-form[open]', state='detached')


def foto(pg, nome):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, nome), full_page=True)


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    saida = json.load(urllib.request.urlopen(B + '/api/pacotes/jericoacoara/saidas'))[0]['data']
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e))); pg.on('dialog', lambda d: d.accept())

        # 1) banner da página inicial
        pg.goto(B + '/'); pg.wait_for_selector('#camp-banner:not([hidden]) .camp-slide:not([hidden])')
        assert pg.locator('#camp-banner .camp-slide').count() >= 3 and pg.locator('#camp-banner .camp-pontos button').count() >= 3
        pg.locator('#camp-banner .camp-pontos button').nth(1).click(); pg.wait_for_timeout(200)
        assert pg.locator('#camp-banner .camp-slide:not([hidden])').count() == 1
        href = pg.locator('#camp-banner .camp-slide:not([hidden]) .camp-cta').get_attribute('href'); assert href.startswith('./promocoes.html#c-')
        foto(pg, 'mkt-home.png')

        # 2) página pública de promoções
        pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card')
        grupos = pg.locator('.camp-grupo h2').all_inner_texts()
        assert grupos == ['Ofertas relâmpago', 'Pacotes em destaque', 'Campanhas sazonais', 'Promoções', 'Cupons de desconto'], grupos
        texto = pg.inner_text('#camp-grupos')
        assert 'NORDESTE15' in texto and 'Termina em' in texto and 'Restam' in texto
        assert 'BLACKVAL' not in texto and 'SALVADOR12' not in texto and 'BEMVINDO100' not in texto  # encerrada, rascunho e privada não aparecem
        assert pg.locator('.camp-codigo a[href*="simulador.html?cupom=NORDESTE15"]').count() == 1
        pg.select_option('#camp-filtros [name=tipo]', 'relampago'); assert pg.locator('.camp-card').count() == 1
        pg.click('#camp-filtros button[type=reset]'); pg.wait_for_timeout(200)
        pg.select_option('#camp-filtros [name=destino]', 'jericoacoara'); assert 'Natal em Jericoacoara' in pg.inner_text('#camp-grupos') and 'Semana do Nordeste' not in pg.inner_text('#camp-grupos')
        pg.click('#camp-filtros button[type=reset]'); pg.wait_for_timeout(200)
        pg.locator('.camp-codigo:has-text("NORDESTE15") button').click(); pg.wait_for_timeout(200)
        foto(pg, 'mkt-promocoes.png')

        # 3) cupom no simulador: vem do link da página de promoções
        pg.goto(f'{B}/simulador.html?cupom=nordeste15'); pg.wait_for_selector('#form-sim')
        assert pg.input_value('#form-sim [name=cupom]') == 'NORDESTE15'
        pg.fill('#form-sim [name=ida]', saida); pg.fill('#form-sim [name=volta]', (date.fromisoformat(saida) + timedelta(days=4)).isoformat())
        pg.select_option('#form-sim [name=destino]', 'jericoacoara'); pg.click('#form-sim button[type=submit]'); pg.wait_for_selector('.sim-card')
        cupom = pg.inner_text('.sim-card .sim-cupom').replace('\xa0', ' ')
        assert 'Cupom NORDESTE15' in cupom and '−' in cupom, cupom
        foto(pg, 'mkt-simulador.png')
        pg.fill('#form-sim [name=cupom]', 'NAOEXISTE'); pg.click('#form-sim button[type=submit]'); pg.wait_for_function("document.querySelector('#sim-erro').textContent.includes('Cupom')")
        assert 'não encontrado' in pg.inner_text('#sim-erro')
        pg.fill('#form-sim [name=cupom]', 'BLACKVAL'); pg.click('#form-sim button[type=submit]'); pg.wait_for_function("document.querySelector('#sim-erro').textContent.includes('encerrada')")
        pg.fill('#form-sim [name=cupom]', 'nordeste15'); pg.click('#form-sim button[type=submit]'); pg.wait_for_selector('.sim-card .sim-cupom')
        pg.locator('.sim-card button:has-text("Solicitar orçamento")').first.click(); pg.wait_for_selector('#dlg-sim[open]')
        assert 'Com o cupom NORDESTE15' in pg.inner_text('#dlg-sim-resumo')
        pg.fill('#form-orc [name=nome]', 'Maria Cupom'); pg.fill('#form-orc [name=telefone]', '85999990000'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('enviado')")
        assert 'Cupom NORDESTE15 aplicado' in pg.inner_text('#form-orc .reserva-resumo')

        # 4) painel: só o administrador; criar, publicar, ver no site e encerrar
        a = b.new_page(); a.goto(B + '/admin.html'); a.wait_for_selector('#form-entrar:visible')
        a.fill('#form-entrar [name=email]', 'atendente@valturismo.example'); a.fill('#form-entrar [name=senha]', 'Atende@2026demo'); a.click('#form-entrar button[type=submit]')
        a.wait_for_selector('#adm-menu a'); assert a.locator('#adm-menu a[data-id=promocoes]').count() == 0; a.close()
        pg.goto(B + '/admin.html#promocoes'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'admin@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Admin@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('.adm-abas'); pg.wait_for_selector('tr:has-text("NORDESTE15")')
        assert pg.locator('tr:has-text("NORDESTE15")').inner_text().count('Ativa') == 1 and 'Rascunho' in pg.locator('tr:has-text("SALVADOR12")').inner_text()
        assert 'Agendada' in pg.locator('tr:has-text("GRAMADO20")').inner_text() and 'Esgotada' not in pg.inner_text('.adm-tabela')
        foto(pg, 'mkt-admin-campanhas.png')
        pg.click('text=Nova campanha')
        salvar(pg, tipo='relampago', titulo='Relâmpago de teste', descricao='Só para o teste.', codigo='live40', desconto_tipo='percentual', desconto=40, teto=250, inicio=dia(0), fim=dia(2), limite_uso=5, banner_cor='verde')
        pg.wait_for_selector('tr:has-text("LIVE40")'); assert 'Rascunho' in pg.locator('tr:has-text("LIVE40")').inner_text()
        pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card'); assert 'LIVE40' not in pg.inner_text('#camp-grupos')  # rascunho não aparece no site
        pg.goto(B + '/admin.html#promocoes'); pg.wait_for_selector('tr:has-text("LIVE40")')
        pg.locator('tr:has-text("LIVE40")').get_by_role('button', name='Publicar').click(); pg.wait_for_selector('tr:has-text("LIVE40"):has-text("Ativa")')
        pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card:has-text("LIVE40")'); assert 'Restam 5 usos' in pg.inner_text('.camp-card:has-text("LIVE40")')
        pg.goto(B + '/admin.html#promocoes'); pg.wait_for_selector('tr:has-text("LIVE40")')
        pg.locator('tr:has-text("LIVE40")').get_by_role('button', name='Encerrar').click(); pg.wait_for_selector('tr:has-text("LIVE40"):has-text("Encerrada")')
        pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card'); assert 'LIVE40' not in pg.inner_text('#camp-grupos')

        # 5) indicadores demonstrativos
        pg.goto(B + '/admin.html#promocoes'); pg.wait_for_selector('.adm-abas'); pg.click('.adm-abas button:has-text("Indicadores")'); pg.wait_for_selector('.adm-kpi')
        t = pg.inner_text('.adm-secao').replace('\xa0', ' ')
        assert 'Visualizações' in t and 'Solicitações' in t and 'Conversões' in t and 'demonstrativos' in t and 'Desempenho por campanha' in t
        assert pg.locator('.adm-svg svg').count() == 2 and pg.locator('.adm-hbarra').count() >= 8 and pg.locator('table tbody tr').count() >= 10
        foto(pg, 'mkt-admin-indicadores.png')
        pg.fill('input[name=de]', dia(1)); pg.locator('input[name=de]').dispatch_event('change'); pg.wait_for_timeout(500)
        assert pg.locator('.adm-kpi').count() == 5

        # 6) celular: sem rolagem lateral
        m = b.new_page(viewport={'width': 390, 'height': 800})
        for url in ('/', '/promocoes.html', '/simulador.html?cupom=NORDESTE15'):
            m.goto(B + url); m.wait_for_timeout(500)
            assert m.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), url
        m.goto(B + '/promocoes.html'); m.wait_for_selector('.camp-card'); foto(m, 'mkt-promocoes-celular.png')
        assert not erros, erros
        b.close()
    print('OK: marketing e promoções')
finally:
    srv.terminate()
