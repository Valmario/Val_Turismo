"""Painel sem servidor: login fictício, menu por perfil, telas de consulta e gravação recusada (servidor estático simples, como o GitHub Pages)."""
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CONTAS = {'admin': ('admin@valturismo.example', 'Admin@2026demo', 17), 'atendente': ('atendente@valturismo.example', 'Atende@2026demo', 7)}

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '5096'], cwd=RAIZ, stdout=-3, stderr=-3)
time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for papel, (email, senha, n) in CONTAS.items():
            pg = b.new_page(); pg.set_default_timeout(8000); pg.goto('http://127.0.0.1:5096/admin.html'); pg.wait_for_selector('.adm-demo-aviso')
            pg.fill('[name=email]', email); pg.fill('[name=senha]', 'errada'); pg.click('#form-entrar [type=submit]'); pg.wait_for_function("document.querySelector('#form-entrar').textContent.includes('incorretos')")
            pg.fill('[name=senha]', senha); pg.click('#form-entrar [type=submit]'); pg.wait_for_selector('#adm-app:visible')
            assert pg.locator('#adm-menu a').count() == n, papel
            for a in pg.locator('#adm-menu a').all():
                a.click(); pg.wait_for_timeout(300)
                assert pg.locator('#adm-conteudo [role=alert]').count() == 0, (papel, a.inner_text())
            pg.goto('http://127.0.0.1:5096/admin.html#clientes'); pg.wait_for_selector('#adm-conteudo table, #adm-conteudo .adm-btn')
            pg.click('#sair'); pg.wait_for_selector('#adm-entrada:visible')
        b.close()
    print('painel demonstrativo ok')
finally:
    srv.kill()
