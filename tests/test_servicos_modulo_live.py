"""Módulo de serviços no navegador, com o servidor de verdade: buscas das três áreas, cotação e painel do admin.
Rode da raiz: python3 -I tests/test_servicos_modulo_live.py [pasta_para_capturas]"""
import json, os, subprocess, sys, tempfile, time, urllib.request
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

PORTA, B = 5062, 'http://127.0.0.1:5062'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
CAP = sys.argv[1] if len(sys.argv) > 1 else None
fut = lambda n: (date.today() + timedelta(days=n)).isoformat()
try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        pg.goto(B + '/servicos.html'); pg.wait_for_function("document.querySelectorAll('#cidades-voo option').length > 5")

        # passagens: escolher ida e volta libera a cotação
        f = '[data-form=voos] '
        pg.fill(f + '[name=destino]', 'Salvador'); pg.fill(f + '[name=ida]', fut(20)); pg.fill(f + '[name=volta]', fut(25)); pg.fill(f + '[name=passageiros]', '2')
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('[data-res=voos] .serv-item')
        assert pg.locator('[data-res=voos] .serv-item').count() == 6 and 'demonstrativa' in pg.inner_text('[data-res=voos]') and 'direto' in pg.inner_text('[data-res=voos]')
        assert pg.is_disabled('.serv-barra button')
        pg.locator('input[name=voo-ida]').first.check(); assert pg.is_disabled('.serv-barra button')  # falta a volta
        pg.locator('input[name=voo-volta]').first.check(); assert not pg.is_disabled('.serv-barra button') and 'Total demonstrativo' in pg.inner_text('.serv-barra')
        if CAP: pg.screenshot(path=CAP + '/serv_voos.png', full_page=True)
        pg.click('.serv-barra button'); pg.fill('#form-orc [name=nome]', 'Maria Teste'); pg.fill('#form-orc [name=telefone]', '85999991234'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Pedido nº')"); pg.click('#cancelar-orc')
        pg.fill(f + '[name=destino]', 'Lua'); pg.click(f + 'button[type=submit]'); pg.wait_for_function("document.querySelector('[data-res=voos]').textContent.includes('Nenhum voo')")

        # hospedagens
        pg.click('#aba-hoteis'); f = '[data-form=hoteis] '
        pg.select_option(f + '[name=destino]', 'jericoacoara'); pg.fill(f + '[name=entrada]', fut(30)); pg.fill(f + '[name=saida]', fut(33))
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('[data-res=hoteis] .sim-card')
        assert pg.locator('[data-res=hoteis] .sim-card').count() == 2 and 'avaliações fictícias' in pg.inner_text('[data-res=hoteis]').lower() and pg.locator('[data-res=hoteis] .serv-estrelas').count() == 2
        pg.locator('[data-res=hoteis] summary', has_text='Avaliações').first.click(); assert 'demonstração' in pg.inner_text('[data-res=hoteis] details[open]')
        pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(500)
        assert pg.evaluate("[...document.querySelectorAll('[data-res=hoteis] .destino-foto img')].filter(i=>!i.naturalWidth).length") == 0
        if CAP: pg.screenshot(path=CAP + '/serv_hoteis.png', full_page=True)
        pg.locator('[data-res=hoteis] button', has_text='Cotar').first.click(); pg.fill('#form-orc [name=nome]', 'Maria Teste'); pg.fill('#form-orc [name=telefone]', '85999991234'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Pedido nº')"); pg.click('#cancelar-orc')

        # veículos: devolver em outro local cobra a taxa
        pg.click('#aba-veiculos'); f = '[data-form=veiculos] '
        pg.fill(f + '[name=retirada]', fut(10)); pg.fill(f + '[name=devolucao]', fut(13)); pg.select_option(f + '[name=devolucao_local]', 'Rodoviária')
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('[data-res=veiculos] .sim-card')
        assert pg.locator('[data-res=veiculos] .sim-card').count() == 4 and 'taxa de' in pg.inner_text('[data-res=veiculos] .serv-total') and 'Condições de locação' in pg.inner_text('[data-res=veiculos]')
        if CAP: pg.screenshot(path=CAP + '/serv_veic.png', full_page=True)
        pg.locator('[data-res=veiculos] button', has_text='Solicitar cotação').first.click(); pg.fill('#form-orc [name=nome]', 'Maria Teste'); pg.fill('#form-orc [name=telefone]', '85999991234'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Pedido nº')"); pg.click('#cancelar-orc')

        # celular: sem rolagem lateral
        m = b.new_page(viewport={'width': 390, 'height': 800}); m.goto(B + '/servicos.html#hoteis'); m.wait_for_function("document.querySelectorAll('[name=destino] option').length > 3")
        m.fill('[data-form=hoteis] [name=entrada]', fut(30)); m.fill('[data-form=hoteis] [name=saida]', fut(32)); m.click('[data-form=hoteis] button[type=submit]'); m.wait_for_selector('[data-res=hoteis] .sim-card')
        assert not m.evaluate('document.documentElement.scrollWidth > innerWidth')
        if CAP: m.screenshot(path=CAP + '/serv_m.png', full_page=True)

        # administrador
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'atendente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Atende@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('[Passagem]')"); assert not pg.is_visible('#servicos-adm')
        pg.click('#sair'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'admin@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Admin@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_selector('#adm-serv-voos'); assert '(46)' in pg.inner_text('#adm-serv-voos summary')
        pg.click('#adm-serv-voos summary'); pg.click('#adm-serv-voos >> text=Novo voo'); g = '#form-serv '
        pg.click(g + 'button[type=submit]'); pg.wait_for_function("document.querySelector('#form-serv .reserva-resumo').textContent.includes('companhia')")
        for k, v in dict(companhia='Gama Demo', numero='GD 77', origem='Fortaleza', destino='Belém', partida='09:15', chegada='11:00', preco='450').items(): pg.fill(g + f'[name={k}]', v)
        pg.click(g + 'button[type=submit]'); pg.wait_for_selector('#dlg-serv', state='hidden'); pg.wait_for_function("document.querySelector('#adm-serv-voos summary').textContent.includes('(47)')")
        busca = lambda: json.load(urllib.request.urlopen(urllib.request.Request(B + '/api/servicos/voos/busca', json.dumps({'origem': 'Fortaleza', 'destino': 'Belém', 'ida': fut(9), 'passageiros': 1}).encode(), {'Content-Type': 'application/json'})))['ida']
        assert busca()[0]['preco'] == 450
        card = pg.locator('#adm-serv-voos article', has_text='Belém'); card.get_by_role('button', name='Editar').click(); pg.fill(g + '[name=preco]', '480'); pg.click(g + 'button[type=submit]')
        pg.wait_for_selector('#dlg-serv', state='hidden'); pg.wait_for_function("document.querySelector('#adm-serv-voos').textContent.includes('480')"); assert busca()[0]['preco'] == 480
        pg.locator('#adm-serv-voos article', has_text='Belém').get_by_role('button', name='Desativar').click(); pg.wait_for_function("document.querySelector('#adm-serv-voos').textContent.includes('Inativo')"); assert busca() == []
        pg.once('dialog', lambda d: d.accept()); pg.locator('#adm-serv-voos article', has_text='Belém').get_by_role('button', name='Excluir').click()
        pg.wait_for_function("document.querySelector('#adm-serv-voos summary').textContent.includes('(46)')")
        # hotel: o texto das linhas volta igual na edição
        pg.click('#adm-serv-hoteis summary'); pg.locator('#adm-serv-hoteis article').first.get_by_role('button', name='Editar').click()
        assert ' | ' in pg.input_value(g + '[name=quartos]'); pg.fill(g + '[name=quartos]', 'Standard | dois | 300'); pg.click(g + 'button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-serv .reserva-resumo').textContent.includes('Item 1')"); pg.click('#cancelar-serv')
        # veículo
        pg.click('#adm-serv-veiculos summary'); pg.click('#adm-serv-veiculos >> text=Novo veículo')
        for k, v in dict(modelo='SUV 2.0 ou similar', cidade='Belém', locais='Aeroporto de Belém', passageiros='5', malas='3', diaria='300', condicoes='Condições demonstrativas de locação.').items(): pg.fill(g + f'[name={k}]', v)
        pg.select_option(g + '[name=categoria]', 'suv'); pg.select_option(g + '[name=cambio]', 'automatico'); pg.click(g + 'button[type=submit]')
        pg.wait_for_selector('#dlg-serv', state='hidden'); pg.wait_for_function("document.querySelector('#adm-serv-veiculos summary').textContent.includes('(25)')")
        if CAP: pg.screenshot(path=CAP + '/serv_adm.png', full_page=False)
        assert not erros, erros
        b.close()
finally:
    srv.terminate()
print('ok')
