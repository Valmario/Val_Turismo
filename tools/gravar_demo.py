"""Grava as respostas (GET) do painel administrativo, com os dados fictícios do banco de demonstração, em admin-demo-dados.js.
O painel publicado no GitHub Pages (sem servidor) usa esse arquivo no lugar da API: ver demo-api.js. Rode `python3 -I tools/gravar_demo.py` depois de mudar o painel ou o seed."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
PORTA = 5094
BASE = f'http://127.0.0.1:{PORTA}'
CONTAS = {'admin': ('admin@valturismo.example', 'Admin@2026demo'), 'atendente': ('atendente@valturismo.example', 'Atende@2026demo')}


def main():
    srv = subprocess.Popen([sys.executable, '-c', f'from backend.app import create_app; create_app().run(port={PORTA})'], cwd=RAIZ,
                           env={**os.environ, 'VAL_DATABASE': tempfile.mktemp(), 'PYTHONPATH': str(RAIZ)}, stdout=-3, stderr=-3)
    for _ in range(60):
        try:
            urllib.request.urlopen(BASE + '/api/saude'); break
        except OSError:
            time.sleep(.25)
    gravado, menus = {}, {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
            for papel, (email, senha) in CONTAS.items():
                ctx = b.new_context(viewport={'width': 1300, 'height': 900}); pg = ctx.new_page()

                def guardar(r, papel=papel):
                    if r.request.method == 'GET' and '/api/' in r.url and r.ok and 'json' in (r.headers.get('content-type') or ''):
                        chave = r.url.split('/api', 1)[1]
                        if chave != '/painel/menu' and not chave.startswith('/auth'): gravado.setdefault(chave, r.json())
                pg.on('response', guardar)
                pg.goto(BASE + '/admin.html'); pg.fill('[name=email]', email); pg.fill('[name=senha]', senha); pg.click('#form-entrar [type=submit]')
                pg.wait_for_selector('#adm-app:visible')
                menus[papel] = ctx.request.get(BASE + '/api/painel/menu').json()
                if papel == 'admin':
                    for s in menus[papel]['secoes']:
                        pg.goto(f"{BASE}/admin.html#{s['id']}"); pg.wait_for_timeout(1200)
                    for _ in range(2):  # detalhes: para cada lista com ids, grava /<caminho>/<id>
                        for chave, dados in list(gravado.items()):
                            itens = dados if isinstance(dados, list) else next((v for v in dados.values() if isinstance(v, list)), []) if isinstance(dados, dict) else []
                            caminho = chave.split('?')[0]
                            for it in itens[:40]:
                                if isinstance(it, dict) and isinstance(it.get('id'), int) and f"{caminho}/{it['id']}?" not in chave + '?':
                                    r = ctx.request.get(f"{BASE}/api{caminho}/{it['id']}")
                                    if r.ok and 'json' in (r.headers.get('content-type') or ''): gravado.setdefault(f"{caminho}/{it['id']}", r.json())
                ctx.close()
            b.close()
    finally:
        srv.kill()
    texto = '// Gerado por tools/gravar_demo.py. Dados fictícios de demonstração: não edite à mão.\nwindow.ADMIN_DEMO = ' + json.dumps({'menus': menus, 'get': gravado}, ensure_ascii=False, separators=(',', ':')) + ';\n'
    (RAIZ / 'admin-demo-dados.js').write_text(texto, encoding='utf-8')
    print(f'{len(gravado)} respostas gravadas, {len(texto) // 1024} KB')


if __name__ == '__main__':
    main()
