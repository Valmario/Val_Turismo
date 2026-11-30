"""Simulador no navegador, com o servidor de verdade: preencher, pesquisar, filtrar, ver a simulação e pedir orçamento.
Rode da raiz: python3 -I tests/test_simulador_live.py [pasta_para_capturas]"""
import json, os, subprocess, sys, tempfile, time, urllib.request
from datetime import date, timedelta

from playwright.sync_api import sync_playwright

PORTA, B = 5059, 'http://127.0.0.1:5059'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
banco = os.path.join(tempfile.mkdtemp(), 'live.db')
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': banco, 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
CAP = sys.argv[1] if len(sys.argv) > 1 else None
try:
    for _ in range(50):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    ida = json.load(urllib.request.urlopen(B + '/api/pacotes/jericoacoara/saidas'))[0]['data']
    volta = (date.fromisoformat(ida) + timedelta(days=4)).isoformat()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1100, 'height': 900}); erros = []
        pg.on('pageerror', lambda e: erros.append(str(e)))
        pg.goto(B + '/simulador.html'); pg.wait_for_function("document.querySelectorAll('[name=destino] option').length > 12")
        # erro por campo antes de preencher
        pg.click('#form-sim button[type=submit]'); pg.wait_for_function("document.querySelector('#sim-erro').textContent.includes('Data de ida')")
        f = '#form-sim '
        pg.fill(f + '[name=origem]', 'Fortaleza'); pg.select_option(f + '[name=destino]', 'jericoacoara')
        pg.fill(f + '[name=ida]', ida); pg.fill(f + '[name=volta]', volta); pg.fill(f + '[name=adultos]', '2'); pg.fill(f + '[name=criancas]', '2')
        assert pg.locator('[name=idade]').count() == 2
        pg.click(f + 'button[type=submit]'); pg.wait_for_function("document.querySelector('#sim-erro').textContent.includes('Idades')")  # falta a idade
        pg.locator('[name=idade]').nth(0).fill('3'); pg.locator('[name=idade]').nth(1).fill('9')
        pg.fill(f + '[name=orcamento]', '9000'); pg.select_option(f + '[name=hospedagem]', 'pousada')
        pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#sim-lista .sim-card')
        assert pg.locator('#sim-lista .sim-card').count() == 1 and 'Bora pra Jeri' in pg.inner_text('#sim-lista')
        assert 'Dentro do orçamento' in pg.inner_text('#sim-lista') and 'Na sua data' in pg.inner_text('#sim-lista')
        pg.click('#sim-lista summary'); linhas = pg.locator('#sim-lista .sim-tabela tbody tr').all_inner_texts()
        assert [l.split('\t')[0] for l in linhas] == ['Transporte', 'Hospedagem', 'Alimentação', 'Passeios', 'Outros gastos']
        assert 'Valor estimado da viagem' in pg.inner_text('#sim-lista .sim-tabela tfoot') and 'Montar a viagem sem pacote' in pg.inner_text('#sim-livre')
        assert 'demonstrativ' in pg.inner_text('.aviso-demo')
        # filtros: preço baixo esconde, duração e categoria
        pg.fill('#sim-filtros [name=preco]', '100'); assert pg.locator('#sim-lista .sim-card').count() == 0 and 'Nenhum pacote passa' in pg.inner_text('#sim-total')
        pg.fill('#sim-filtros [name=preco]', ''); pg.select_option('#sim-filtros [name=duracao]', 'curta'); assert pg.locator('#sim-lista .sim-card').count() == 0
        pg.select_option('#sim-filtros [name=duracao]', 'media'); pg.select_option('#sim-filtros [name=categoria]', 'romantico'); assert pg.locator('#sim-lista .sim-card').count() == 1
        pg.select_option('#sim-filtros [name=categoria]', 'promocional'); assert pg.locator('#sim-lista .sim-card').count() == 0
        pg.click('#sim-filtros [type=reset]'); pg.wait_for_function("document.querySelectorAll('#sim-lista .sim-card').length == 1")
        if CAP: pg.screenshot(path=CAP + '/sim_d.png', full_page=True)
        # pedido de orçamento
        pg.click('#sim-lista >> text=Solicitar orçamento'); assert pg.is_visible('#dlg-sim')
        pg.click('#form-orc button[type=submit]'); pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Nome')")
        pg.fill('#form-orc [name=nome]', 'Maria Teste'); pg.fill('#form-orc [name=telefone]', '(85) 99999-1234'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Pedido nº')")
        pg.click('#cancelar-orc')
        # sem pacote
        pg.click('#sim-livre >> text=Solicitar orçamento sob medida'); pg.fill('#form-orc [name=nome]', 'Maria Teste'); pg.fill('#form-orc [name=telefone]', '85999991234'); pg.click('#form-orc button[type=submit]')
        pg.wait_for_function("document.querySelector('#form-orc .reserva-resumo').textContent.includes('Pedido nº')"); pg.click('#cancelar-orc')
        # a equipe vê os pedidos com o resumo
        pg.goto(B + '/conta.html'); pg.wait_for_selector('#form-entrar:visible')
        pg.fill('#form-entrar [name=email]', 'atendente@valturismo.example'); pg.fill('#form-entrar [name=senha]', 'Atende@2026demo'); pg.click('#form-entrar button[type=submit]')
        pg.wait_for_function("document.querySelector('#lista-orcamentos').textContent.includes('[Simulador]')")
        # celular: sem rolagem lateral e destino vindo da URL
        m = b.new_page(viewport={'width': 390, 'height': 800})
        m.goto(B + '/simulador.html?destino=gramado'); m.wait_for_function("document.querySelector('[name=destino]').value == 'gramado'")
        m.fill('#form-sim [name=ida]', ida); m.fill('#form-sim [name=volta]', volta); m.fill('#form-sim [name=criancas]', '1'); m.fill('[name=idade]', '7')
        m.click('#form-sim button[type=submit]'); m.wait_for_selector('#sim-livre .sim-tabela')
        assert not m.evaluate('document.documentElement.scrollWidth > innerWidth')
        if CAP: m.screenshot(path=CAP + '/sim_m.png', full_page=True)
        assert not erros, erros
        b.close()
finally:
    srv.terminate()
print('ok')
