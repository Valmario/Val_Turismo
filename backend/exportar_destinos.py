"""Gera destinos-dados.js: cópia dos destinos de demonstração para o site funcionar sem o servidor (arquivo aberto direto ou GitHub Pages).
Rode `python -m backend.exportar_destinos` depois de mudar backend/app/destinos_data.py ou os pacotes."""
import json
import tempfile
from pathlib import Path

from .app import create_app
from .app.config import RAIZ
from .app.services import destino_service


def conteudo():
    with tempfile.TemporaryDirectory() as pasta:
        app = create_app({'DATABASE': str(Path(pasta) / 'x.db'), 'TESTING': True})
        with app.app_context():
            dados = [destino_service.obter(d['slug']) for d in destino_service.listar()]
    for d in dados:  # campos internos que a página não usa
        d.pop('id'), [p.pop('preco_centavos') for p in d['pacotes']]
    return '// Gerado por backend/exportar_destinos.py. Dados demonstrativos: não edite à mão.\nwindow.DESTINOS_DEMO = ' + json.dumps(dados, ensure_ascii=False, indent=1) + ';\n'


if __name__ == '__main__':
    (RAIZ / 'destinos-dados.js').write_text(conteudo(), encoding='utf-8')
    print('destinos-dados.js atualizado')
