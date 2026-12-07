"""Propriedades salvas pelo agricultor (ficam neste computador, em dados/minhas_propriedades.json)."""
import json
from pathlib import Path

ARQUIVO = Path(__file__).parent / "dados" / "minhas_propriedades.json"


def carregar():
    """{nome: {"ponto": [lat, lon], "nome_local": str, "contorno": [[lat, lon], ...] | None,
    "analise_solo": dict | None}}"""
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _gravar(dados):
    ARQUIVO.parent.mkdir(exist_ok=True)
    ARQUIVO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def salvar(nome, ponto, nome_local, contorno=None, analise_solo=None):
    dados = carregar()
    dados[nome] = {"ponto": list(ponto), "nome_local": nome_local,
                   "contorno": [list(p) for p in contorno] if contorno else None,
                   "analise_solo": analise_solo}
    _gravar(dados)


def excluir(nome):
    dados = carregar()
    dados.pop(nome, None)
    _gravar(dados)
