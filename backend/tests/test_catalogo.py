import re
from pathlib import Path

from backend.app.config import RAIZ
from backend.app.seed_data import PACOTES, perfil_do_pacote

from .conftest import primeira_saida


def test_seed_confere_com_o_site():
    """Os dados fictícios do banco devem continuar iguais aos pacotes do index.html."""
    html = (RAIZ / 'index.html').read_text(encoding='utf-8')
    precos = {slug: int(p.replace('.', '')) for slug, p in re.findall(r'data-slug="([\w-]+)".*?pacote-preco">R\$ ([\d.]+)', html, re.S)}
    assert precos == {p['slug']: p['preco'] for p in PACOTES}
    perfis = dict(re.findall(r'data-slug="([\w-]+)" data-perfil="(\w+)"', html))
    assert perfis == {p['slug']: perfil_do_pacote(p['slug']) for p in PACOTES}


def test_listar_filtrar_e_ordenar(anonimo):
    assert len(anonimo.get('/api/pacotes').json) == 12
    assert {p['regiao'] for p in anonimo.get('/api/pacotes?regiao=ceara').json} == {'ceara'}
    assert [p['slug'] for p in anonimo.get('/api/pacotes?q=lencois').json] == ['lencois-maranhenses']
    precos = [p['preco'] for p in anonimo.get('/api/pacotes?ordem=menor').json]
    assert precos == sorted(precos)


def test_pacote_inexistente_devolve_404_no_formato_padrao(anonimo):
    r = anonimo.get('/api/pacotes/nao-existe')
    assert r.status_code == 404 and r.json['erro']['codigo'] == 'nao_encontrado'


def test_saidas_sao_futuras_e_com_vagas(anonimo):
    s = anonimo.get('/api/pacotes/jericoacoara/saidas').json
    assert len(s) == 6 and all(x['vagas_disponiveis'] > 0 for x in s)


def test_front_end_so_serve_arquivos_permitidos(anonimo):
    assert anonimo.get('/').status_code == 200
    assert anonimo.get('/style.css').status_code == 200
    for proibido in ('/backend/app/config.py', '/backend/data/valturismo.db', '/.git/config', '/README.md', '/images/../backend/run.py', '/images/%2e%2e/backend/run.py', '/images//etc/passwd'):
        assert anonimo.get(proibido).status_code == 404
