"""Planejador de viagens com o servidor de verdade: formulário, resultado, mapa, dias, outra sugestão, login, salvar, aba do cliente, abrir e excluir.
Rode da raiz do projeto: python3 -I tests/test_planejador_live.py   (SHOTS=pasta salva capturas)"""
import os, subprocess, sys, tempfile, time, urllib.request

from playwright.sync_api import sync_playwright

PORTA, B = 5073, 'http://127.0.0.1:5073'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS')
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def foto(pg, nome):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, nome), full_page=True)


try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1280, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e))); pg.on('dialog', lambda d: d.accept())

        pg.goto(B + '/planejador.html'); pg.wait_for_selector('#form-plan [name=origem] option', state='attached')
        assert 'Demonstração' in pg.inner_text('#plan-aviso') and pg.locator('#plan-prefs input').count() == 9
        assert pg.input_value('#form-plan [name=origem]') == 'Fortaleza'
        # validação do servidor aparece na tela
        pg.fill('#form-plan [name=dias]', '40'); pg.click('#form-plan button[type=submit]'); pg.wait_for_function("document.querySelector('#plan-erro').textContent.includes('entre 2 e 15')")
        pg.fill('#form-plan [name=dias]', '5'); pg.fill('#form-plan [name=periodo]', '2027-01'); pg.select_option('#form-plan [name=tipo_viagem]', 'praia')
        pg.check('#plan-prefs input[value=gastronomia]'); pg.select_option('#form-plan [name=destino]', 'jericoacoara')
        pg.click('#form-plan button[type=submit]'); pg.wait_for_selector('#plan-resultado .plan-dia')
        t = pg.inner_text('#plan-resultado')
        assert 'DEMONSTRATIVO' in t and 'Jericoacoara' in t and 'Estimativa de gastos' in t and 'Hospedagem sugerida' in t and 'Alimentação' in t and 'Programação diária' in t
        assert pg.locator('.plan-dia').count() == 5 and pg.locator('.plan-mapa-svg').count() == 1 and pg.locator('.plan-mapa-svg circle').count() >= 6
        pg.wait_for_function("(i => i && i.complete && i.naturalWidth > 0)(document.querySelector('.plan-foto'))"); assert pg.locator('.plan-sug').count() == 4
        assert pg.locator('.plan-mapa-link').first.get_attribute('href').startswith('https://www.openstreetmap.org/search')
        pg.click('summary:has-text("Como o planejador decidiu")'); assert 'sem consultar' in pg.inner_text('.plan-como').lower() or 'nenhum modelo de ia' in pg.inner_text('.plan-como').lower()
        foto(pg, 'plan-resultado.png')

        # outra sugestão vira o destino principal
        nome = pg.locator('.plan-sug h3').first.inner_text()
        pg.locator('.plan-sug button').first.click(); pg.wait_for_function(f"document.querySelector('#plan-titulo').textContent.includes({nome!r})")

        # salvar sem login abre o diálogo; entrar salva
        pg.click('#plan-salvar'); pg.wait_for_selector('#dlg-plan-login[open]')
        pg.fill('#form-plan-login [name=email]', 'cliente@valturismo.example'); pg.fill('#form-plan-login [name=senha]', 'errada'); pg.click('#form-plan-login button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-plan-login .reserva-resumo').textContent.length > 0")
        pg.fill('#form-plan-login [name=senha]', 'Cliente@2026demo'); pg.click('#form-plan-login button[type=submit]')
        pg.wait_for_selector('#plan-msg:has-text("Roteiro salvo")'); assert pg.locator('#plan-salvar').is_disabled()

        # aba do cliente: abrir e excluir
        pg.goto(B + '/cliente.html#roteiros'); pg.wait_for_selector('.conta-reserva:has-text("Destino")')
        assert 'Roteiros salvos' in pg.inner_text('#cli-abas') and pg.locator('.conta-reserva').count() == 1
        foto(pg, 'plan-cliente.png')
        pg.click('a:has-text("Abrir roteiro")'); pg.wait_for_selector('#plan-resultado .plan-dia'); assert pg.locator('#plan-salvar').is_disabled() and nome in pg.inner_text('#plan-titulo')
        pg.goto(B + '/cliente.html#roteiros'); pg.wait_for_selector('.conta-reserva'); pg.click('button:has-text("Excluir")'); pg.wait_for_selector('text=Você ainda não salvou roteiros')

        # celular: sem rolagem lateral
        m = b.new_page(viewport={'width': 390, 'height': 800})
        m.goto(B + '/planejador.html'); m.wait_for_selector('#form-plan [name=origem] option', state='attached'); m.click('#form-plan button[type=submit]'); m.wait_for_selector('.plan-dia')
        assert m.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'); foto(m, 'plan-celular.png')
        assert not erros, erros
        b.close()
    print('OK: planejador de viagens')
finally:
    srv.terminate()
