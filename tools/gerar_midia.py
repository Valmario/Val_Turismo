"""Gera os prints, o GIF e o vídeo do README a partir do projeto como ele está agora. Rode da raiz: python3 -I tools/gerar_midia.py
Saídas na raiz: val-turismo.png, val-turismo-escuro.png, val-turismo.gif, val-turismo-painel.png, val-turismo-crm.png, val-turismo-propostas.png, val-turismo-financeiro.png, val-turismo-marketing.png, val-turismo-marketing-painel.png, val-turismo-planejador.png, val-turismo-mapa.png e val-turismo.mp4 (precisa de ffmpeg).
Sobe um servidor próprio com banco temporário de demonstração (porta 5068)."""
import datetime, io, os, shutil, subprocess, sys, tempfile, time, urllib.request

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORTA = 5068
B = f'http://127.0.0.1:{PORTA}'
ESTATICO = f'file://{RAIZ}/index.html'
srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                       env={**os.environ, 'VAL_DATABASE': os.path.join(tempfile.mkdtemp(), 'midia.db'), 'PYTHONPATH': RAIZ}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def navegador(p):
    return p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])


def prints_e_gif(b):
    W, H = 1100, 660
    pg = b.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light').new_page()
    pg.goto(ESTATICO, wait_until='domcontentloaded'); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{RAIZ}/val-turismo.png', full_page=True)
    pg = b.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='dark').new_page()
    pg.goto(ESTATICO, wait_until='domcontentloaded'); pg.wait_for_timeout(600)
    pg.evaluate("document.querySelector('#pacotes').scrollIntoView({behavior:'instant'})"); pg.wait_for_timeout(300)
    pg.screenshot(path=f'{RAIZ}/val-turismo-escuro.png')
    pg = b.new_context(viewport={'width': W, 'height': H}, color_scheme='light').new_page()
    pg.goto(ESTATICO, wait_until='domcontentloaded'); pg.wait_for_timeout(600)
    frames, tempos = [], []

    def tira(ms):
        pg.wait_for_timeout(250); frames.append(Image.open(io.BytesIO(pg.screenshot())).convert('RGB')); tempos.append(ms)
    tira(1400)
    pg.evaluate("document.querySelector('#pacotes').scrollIntoView({behavior:'instant'})"); tira(1300)
    pg.click('.theme-toggle'); tira(1300)
    pg.click('.filtro[data-regiao="ceara"]'); tira(1200)
    pg.click('.filtro[data-regiao="nordeste"]'); tira(1200)
    pg.click('.filtro[data-regiao="todos"]'); tira(900)
    pg.locator('.pacote[data-slug="jericoacoara"] h3').first.click(); tira(1800)
    pg.keyboard.press('Escape'); pg.click('.theme-toggle'); tira(1300)
    pal = [f.convert('P', palette=Image.ADAPTIVE, colors=128) for f in frames]
    pal[0].save(f'{RAIZ}/val-turismo.gif', save_all=True, append_images=pal[1:], duration=tempos, loop=0, optimize=True, disposal=2)


def entrar(pg, url, email, senha, espera):
    pg.goto(B + url); pg.wait_for_selector('#form-entrar:visible')
    pg.fill('#form-entrar [name=email]', email); pg.wait_for_timeout(400); pg.fill('#form-entrar [name=senha]', senha); pg.wait_for_timeout(400)
    pg.click('#form-entrar button[type=submit]'); pg.wait_for_selector(espera)


def prints_do_painel(b):
    pg = b.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light').new_page()
    entrar(pg, '/admin.html', 'admin@valturismo.example', 'Admin@2026demo', '#adm-menu a'); pg.wait_for_selector('.adm-svg svg'); pg.wait_for_timeout(500)
    pg.screenshot(path=f'{RAIZ}/val-turismo-painel.png')
    pg.click('#adm-menu a[data-id=crm]'); pg.wait_for_selector('.adm-funil .adm-op'); pg.wait_for_timeout(500)
    pg.screenshot(path=f'{RAIZ}/val-turismo-crm.png')
    pg.click('#adm-menu a[data-id=orcamentos]'); pg.wait_for_selector('.adm-tabela tbody a'); pg.wait_for_timeout(500)
    pg.click('.adm-tabela tbody a >> nth=4'); pg.wait_for_selector('.adm-fases'); pg.wait_for_timeout(500)
    pg.screenshot(path=f'{RAIZ}/val-turismo-propostas.png', full_page=True)
    pg.click('#adm-menu a[data-id=financeiro]'); pg.wait_for_selector('.adm-kpi'); pg.wait_for_selector('.adm-svg svg'); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{RAIZ}/val-turismo-financeiro.png', full_page=True)
    pg.click('#adm-menu a[data-id=promocoes]'); pg.wait_for_selector('.adm-tabela tbody tr'); pg.click('.adm-abas button:has-text("Indicadores")'); pg.wait_for_selector('.adm-svg svg'); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{RAIZ}/val-turismo-marketing-painel.png', full_page=True)
    pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card'); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{RAIZ}/val-turismo-marketing.png', full_page=True)
    pg.goto(B + '/planejador.html'); pg.wait_for_selector('#form-plan [name=origem] option', state='attached'); pg.select_option('#form-plan [name=destino]', 'jericoacoara'); pg.check('#plan-prefs input[value=gastronomia]')
    pg.click('#form-plan button[type=submit]'); pg.wait_for_selector('.plan-dia'); pg.wait_for_timeout(800)
    pg.screenshot(path=f'{RAIZ}/val-turismo-planejador.png', full_page=True)
    pg.goto(B + '/mapa.html'); pg.wait_for_selector('.mapa-area .leaflet-marker-icon'); pg.fill('.mapa-filtros [name=q]', 'Pedra Furada'); pg.locator('.mapa-item').first.click(); pg.wait_for_selector('#mapa-nome'); pg.fill('.mapa-filtros [name=q]', ''); pg.wait_for_timeout(1200)
    pg.screenshot(path=f'{RAIZ}/val-turismo-mapa.png', full_page=True)
    pg.goto(B + '/destino.html?slug=jericoacoara'); pg.wait_for_selector('.dest-aval-item'); pg.locator('#avaliacoes-destino').scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    pg.locator('#avaliacoes-destino').screenshot(path=f'{RAIZ}/val-turismo-avaliacoes.png')
    pg.goto(B + '/admin.html#indicacoes'); pg.wait_for_selector('#adm-menu a'); pg.wait_for_selector('text=Quem mais indica'); pg.wait_for_timeout(600)
    pg.screenshot(path=f'{RAIZ}/val-turismo-indicacoes.png', full_page=True)


def rolar(pg, total, passos=6, ms=450):
    for _ in range(passos):
        pg.evaluate(f'window.scrollBy({{top: {total // passos}, behavior: "smooth"}})'); pg.wait_for_timeout(ms)


def video(b):
    pasta = tempfile.mkdtemp()
    ctx = b.new_context(viewport={'width': 1280, 'height': 720}, color_scheme='light', record_video_dir=pasta, record_video_size={'width': 1280, 'height': 720})
    pg = ctx.new_page(); pausa = pg.wait_for_timeout
    hoje = datetime.date.today()
    # site
    pg.goto(B + '/index.html'); pausa(1800); pg.evaluate("document.querySelector('#pacotes').scrollIntoView({behavior:'smooth'})"); pausa(1500)
    pg.click('.theme-toggle'); pausa(1200); pg.click('.filtro[data-regiao="ceara"]'); pausa(1200); pg.click('.filtro[data-regiao="todos"]'); pausa(900)
    pg.locator('.pacote[data-slug="jericoacoara"] h3').first.click(); pausa(1800); pg.keyboard.press('Escape'); pg.click('.theme-toggle'); pausa(800)
    # destinos, simulador e serviços
    pg.goto(B + '/destinos.html'); pausa(1200); rolar(pg, 1200, 4); pausa(500)
    pg.goto(B + '/simulador.html'); pg.wait_for_function("document.querySelectorAll('[name=destino] option').length > 12"); pausa(800)
    f = '#form-sim '
    pg.fill(f + '[name=origem]', 'Fortaleza'); pg.select_option(f + '[name=destino]', 'jericoacoara'); pg.fill(f + '[name=ida]', (hoje + datetime.timedelta(days=60)).isoformat())
    pg.fill(f + '[name=volta]', (hoje + datetime.timedelta(days=65)).isoformat()); pg.fill(f + '[name=adultos]', '2'); pg.fill(f + '[name=criancas]', '0'); pg.fill(f + '[name=orcamento]', '9000'); pausa(700)
    pg.click(f + 'button[type=submit]'); pg.wait_for_selector('#sim-lista .sim-card'); pausa(1200); rolar(pg, 700, 3); pausa(600)
    pg.goto(B + '/servicos.html'); pausa(1500); rolar(pg, 900, 4); pausa(500)
    # área do cliente
    entrar(pg, '/cliente.html', 'cliente@valturismo.example', 'Cliente@2026demo', '#cli-area:visible'); pausa(1500)
    for aba in ('Minhas reservas', 'Meu roteiro'):
        pg.click(f'#cli-abas >> text={aba}'); pausa(1500); rolar(pg, 500, 2)
    pg.click('#cli-abas >> text=Indicações'); pg.wait_for_selector('.ind-codigo'); pausa(1500); rolar(pg, 900, 3)
    pg.goto(B + '/destino.html?slug=jericoacoara'); pg.wait_for_selector('.dest-aval-item'); pg.locator('#avaliacoes-destino').scroll_into_view_if_needed(); pausa(1800); rolar(pg, 600, 2)
    # painel e CRM
    entrar(pg, '/admin.html', 'admin@valturismo.example', 'Admin@2026demo', '#adm-menu a'); pg.wait_for_selector('.adm-svg svg'); pausa(1500); rolar(pg, 500, 2, 600)
    for sec in ('clientes', 'reservas', 'financeiro'):
        pg.click(f'#adm-menu a[data-id={sec}]'); pausa(1300)
    pg.click('#adm-menu a[data-id=crm]'); pg.wait_for_selector('.adm-funil .adm-op'); pausa(1800)
    pg.click('#adm-menu a[data-id=orcamentos]'); pg.wait_for_selector('.adm-tabela tbody a'); pausa(1500); pg.click('.adm-tabela tbody a >> nth=4'); pg.wait_for_selector('.adm-fases'); pausa(1800); rolar(pg, 600, 2, 600)
    pg.click('#adm-menu a[data-id=financeiro]'); pg.wait_for_selector('.adm-svg svg'); pausa(1500); rolar(pg, 1400, 4, 600)
    pg.click('.adm-abas button:has-text("Fluxo de caixa")'); pg.wait_for_selector('.adm-svg svg'); pausa(1800)
    pg.click('#adm-menu a[data-id=promocoes]'); pg.wait_for_selector('.adm-tabela tbody tr'); pausa(1500); pg.click('.adm-abas button:has-text("Indicadores")'); pg.wait_for_selector('.adm-svg svg'); pausa(1500); rolar(pg, 900, 3, 600)
    pg.goto(B + '/promocoes.html'); pg.wait_for_selector('.camp-card'); pausa(1500); rolar(pg, 1200, 4, 600); pausa(600)
    pg.goto(B + '/admin.html#avaliacoes'); pg.wait_for_selector('.adm-cartao'); pausa(1500); rolar(pg, 700, 2, 600)
    pg.click('#adm-menu a[data-id=indicacoes]'); pg.wait_for_selector('text=Quem mais indica'); pausa(1500); rolar(pg, 900, 3, 600)
    pg.goto(B + '/planejador.html'); pg.wait_for_selector('#form-plan [name=origem] option', state='attached'); pg.select_option('#form-plan [name=destino]', 'jericoacoara'); pausa(800); pg.click('#form-plan button[type=submit]'); pg.wait_for_selector('.plan-dia'); pausa(1200); rolar(pg, 2400, 6, 600); pausa(600)
    pg.goto(B + '/mapa.html'); pg.wait_for_selector('.mapa-area .leaflet-marker-icon'); pausa(1000); pg.fill('.mapa-filtros [name=q]', 'Cristo'); pg.locator('.mapa-item').first.click(); pausa(1500); rolar(pg, 1200, 3, 600); pausa(600)
    pg.goto(B + '/admin.html'); pg.wait_for_selector('#adm-menu a'); pg.wait_for_selector('.adm-svg svg')
    pg.click('#adm-menu a[data-id=crm]'); pg.wait_for_selector('.adm-funil .adm-op'); pausa(800)
    pg.locator('.adm-coluna.novo_contato .adm-op').first.locator('select').select_option('negociacao'); pausa(1800)
    pg.click('.adm-abas button[data-k=clientes]'); pausa(1500); pg.click('tbody .adm-link >> nth=0'); pg.wait_for_selector('.adm-ficha-topo'); pausa(1500); rolar(pg, 1400, 4, 600)
    pg.click('.adm-abas button[data-k=lembretes]'); pausa(1500); pg.click('.adm-abas button[data-k=conversao]'); pg.wait_for_selector('.adm-hbarras'); pausa(1500); rolar(pg, 700, 3, 600); pausa(800)
    webm = pg.video.path(); ctx.close()
    shutil.move(webm, os.path.join(pasta, 'tour.webm'))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(pasta, 'tour.webm'), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '27', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', f'{RAIZ}/val-turismo.mp4'], check=True)


try:
    for _ in range(60):
        try: urllib.request.urlopen(B + '/api/saude'); break
        except OSError: time.sleep(.2)
    with sync_playwright() as p:
        b = navegador(p)
        prints_e_gif(b); prints_do_painel(b); video(b)
        b.close()
    print('ok: prints, gif e vídeo atualizados')
finally:
    srv.terminate()
