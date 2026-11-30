"""Gera destinos-dados.js e pacotes-dados.js: cópia dos dados de demonstração para o site funcionar sem o servidor (arquivo aberto direto ou GitHub Pages).
Rode `python -m backend.exportar_dados` depois de mudar backend/app/destinos_data.py, pacotes_data.py ou seed_data.py.
Saídas (datas e vagas) ficam de fora: dependem do dia de hoje e vêm só da API."""
import json
import tempfile
from pathlib import Path

from .app import create_app
from .app.config import RAIZ
from .app.services import catalogo_service, destino_service

AVISO = '// Gerado por backend/exportar_dados.py. Dados demonstrativos: não edite à mão.\n'
DE_HOJE = ('id', 'preco_centavos', 'preco_casal_centavos', 'galeria', 'saidas', 'proxima_saida', 'vagas', 'esgotado')  # campos internos ou que mudam com a data


def conteudos():
    with tempfile.TemporaryDirectory() as pasta:
        app = create_app({'DATABASE': str(Path(pasta) / 'x.db'), 'TESTING': True})
        with app.app_context():
            destinos = [destino_service.obter(d['slug']) for d in destino_service.listar()]
            pacotes = catalogo_service.listar_pacotes()
    for d in destinos:
        d.pop('id'), d.pop('relacionados', None), [p.pop('preco_centavos') for p in d['pacotes']]
    for p in pacotes:
        [p.pop(k, None) for k in DE_HOJE]
    js = lambda nome, dados: f'{AVISO}window.{nome} = {json.dumps(dados, ensure_ascii=False, indent=1)};\n'
    return {'destinos-dados.js': js('DESTINOS_DEMO', destinos), 'pacotes-dados.js': js('PACOTES_DEMO', pacotes)}


if __name__ == '__main__':
    for nome, texto in conteudos().items():
        (RAIZ / nome).write_text(texto, encoding='utf-8')
    print('destinos-dados.js e pacotes-dados.js atualizados')
