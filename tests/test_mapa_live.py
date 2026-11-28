"""Mapa interativo com o servidor de verdade: página do mapa, filtros, detalhe do ponto, página do destino, Meu roteiro e cadastro no painel.
Sem internet os blocos do OpenStreetMap não carregam: o teste confere só o que não depende deles.
Rode da raiz do projeto: python3 -I tests/test_mapa_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5074, 'http://127.0.0.1:5074'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def foto(pg, nome):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, nome), full_page=True)


def pins(pg):
    return pg.locator('.mapa-area .leaflet-marker-icon').count()


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e))); pg.on('dialog', lambda d: d.accept())

        # 1) mapa completo
        pg.goto(B + '/mapa.html'); pg.wait_for_selector('.mapa-area .leaflet-marker-icon')
        assert 'demonstrativ' in pg.inner_text('.mapa-mod .aviso-demo').lower() and pg.locator('.mapa-chip').count() == 8 and pg.locator('.leaflet-container').count() == 1
        assert pg.locator('.leaflet-control-attribution').inner_text().count('OpenStreetMap') == 1
        total = int(pg.inner_text('.mapa-total').split()[0]); assert total >= 100 and pins(pg) == total == pg.locator('.mapa-item').count()
        # filtros: categoria, região, busca, limpar
        for c in ('destino', 'praia', 'hotel', 'restaurante', 'parque', 'aeroporto', 'rodoviaria'): pg.uncheck(f'.mapa-chip input[value={c}]')
        t2 = int(pg.inner_text('.mapa-total').split()[0]); assert 20 < t2 < total and pins(pg) == t2
        pg.select_option('.mapa-filtros [name=regiao]', 'ceara'); t3 = int(pg.inner_text('.mapa-total').split()[0]); assert 0 < t3 < t2 and pins(pg) == t3
        pg.fill('.mapa-filtros [name=q]', 'pedra furada'); assert pg.inner_text('.mapa-total').startswith('1 ponto') and pins(pg) == 1
        pg.fill('.mapa-filtros [name=q]', 'zzzz'); assert 'Nenhum ponto' in pg.inner_text('.mapa-total') and pins(pg) == 0
        pg.click('.mapa-filtros button[type=reset]'); pg.wait_for_function(f"document.querySelector('.mapa-total').textContent.startsWith('{total} ')")
        # detalhe: pelo marcador e pela lista
        pg.locator('.mapa-area .leaflet-marker-icon').first.click(force=True); pg.wait_for_selector('#mapa-nome')
        pg.fill('.mapa-filtros [name=q]', 'Pedra Furada'); pg.locator('.mapa-item').first.click(); pg.wait_for_function("document.querySelector('#mapa-nome')?.textContent === 'Pedra Furada'")
        d = pg.inner_text('.mapa-detalhe')
        assert 'Ponto turístico' in d and 'Endereço' in d and 'Informações turísticas' in d and 'Pacotes relacionados' in d and 'Bora pra Jeri' in d and 'Foto ilustrativa' in d
        assert pg.locator('.mapa-foto img').evaluate('i => i.complete && i.naturalWidth > 0') if pg.wait_for_function("(i => i && i.complete && i.naturalWidth > 0)(document.querySelector('.mapa-foto img'))") else 0
        assert pg.locator('.mapa-links a[href^="https://www.openstreetmap.org/"]').count() == 1 and pg.locator('.mapa-links a[href*="destino.html?slug=jericoacoara"]').count() == 1
        pg.click('.mapa-filtros button[type=reset]'); pg.wait_for_timeout(300); foto(pg, 'mapa-pagina.png')
        # tema escuro
        pg.click('.theme-toggle'); assert pg.evaluate('document.documentElement.dataset.tema') in ('claro', 'escuro')

        # 2) página do destino e catálogo
        pg.goto(B + '/destino.html?slug=fortaleza'); pg.wait_for_selector('#mapa-destino .leaflet-marker-icon')
        n = pins(pg); assert 10 <= n <= 20 and pg.locator('.mapa-filtros [name=regiao]').count() == 0
        assert 'Mapa do destino' in pg.inner_text('#destino'); pg.locator('#mapa-destino .mapa-item', has_text='Pinto Martins').click(); pg.wait_for_selector('.mapa-selo:has-text("Aeroporto")')
        pg.goto(B + '/destinos.html'); pg.wait_for_selector('.destino-card'); assert pg.locator('.destino-mapa-link').count() >= 12
        href = pg.locator('.destino-mapa-link').first.get_attribute('href'); assert href.startswith('./mapa.html?destino='); pg.goto(B + href[1:]); pg.wait_for_selector('.mapa-area .leaflet-marker-icon'); assert 'destino=' in pg.url and pins(pg) < 20

        # 3) Meu roteiro
        pg.goto(B + '/cliente.html#roteiro'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'cliente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Cliente@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('.rot-mapa .leaflet-marker-icon'); assert 'Mapa da viagem' in pg.inner_text('#cli-conteudo') if pg.locator('#cli-conteudo').count() else True
        foto(pg, 'mapa-roteiro.png')

        # 4) painel: criar ponto, ele aparece no mapa; excluir
        a = b.new_page(viewport={'width': 1280, 'height': 900}); a.on('dialog', lambda d: d.accept())
        a.goto(B + '/admin.html#servicos'); a.wait_for_selector('#form-entrar:visible')
        a.fill('#form-entrar [name=email]', 'admin@valturismo.example'); a.fill('#form-entrar [name=senha]', 'Admin@2026demo'); a.click('#form-entrar button[type=submit]')
        a.wait_for_selector('.adm-abas button:has-text("Pontos do mapa")'); a.click('.adm-abas button:has-text("Pontos do mapa")'); a.wait_for_selector('tr:has-text("Pedra Furada")'); foto(a, 'mapa-admin.png')
        a.click('text=Novo ponto'); a.wait_for_selector('#dlg-form[open]')
        for k, v in (('nome', 'Praia do Teste Vivo'), ('latitude', '-3.72'), ('longitude', '-38.51'), ('descricao', 'Criada pelo teste ao vivo.')): a.fill(f'#dlg-campos [name={k}]', v)
        a.select_option('#dlg-campos [name=categoria]', 'praia'); a.select_option('#dlg-campos [name=destino_slug]', 'fortaleza'); a.select_option('#dlg-campos [name=regiao]', 'ceara')
        a.click('#form-dialogo button[type=submit]'); a.wait_for_selector('#dlg-form[open]', state='detached'); a.wait_for_selector('tr:has-text("Praia do Teste Vivo")')
        pg.goto(B + '/mapa.html?destino=fortaleza'); pg.wait_for_selector('.mapa-item'); pg.fill('.mapa-filtros [name=q]', 'Teste Vivo'); assert pins(pg) == 1
        a.locator('tr:has-text("Praia do Teste Vivo")').get_by_role('button', name='Despublicar').click(); a.wait_for_selector('tr:has-text("Praia do Teste Vivo"):has-text("Rascunho")')
        pg.reload(); pg.wait_for_selector('.mapa-item'); pg.fill('.mapa-filtros [name=q]', 'Teste Vivo'); assert pins(pg) == 0
        a.locator('tr:has-text("Praia do Teste Vivo")').get_by_role('button', name='Excluir').click(); a.wait_for_function("!document.body.innerText.includes('Praia do Teste Vivo')")

        # 5) celular: sem rolagem lateral
        m = b.new_page(viewport={'width': 390, 'height': 800})
        for url in ('/mapa.html', '/destino.html?slug=gramado'):
            m.goto(B + url); m.wait_for_selector('.leaflet-marker-icon'); m.wait_for_timeout(300)
            assert m.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), url
        m.goto(B + '/mapa.html'); m.wait_for_selector('.leaflet-marker-icon'); foto(m, 'mapa-celular.png')
        assert not erros, erros
        b.close()
    print('OK: mapa interativo')
finally:
    srv.terminate()
