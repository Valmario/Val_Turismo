"""Uso: python -m backend.run  (a partir da raiz do projeto). Abre em http://127.0.0.1:5000"""
from backend.app import create_app

if __name__ == '__main__':
    create_app().run(debug=False)
