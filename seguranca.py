"""Validação do que entra de fora (link compartilhado, busca, nomes digitados).

- Textos: só letras, números, espaço e pontuação simples. Sem <, >, [, ], *, !, ":" — assim um link
  malicioso não consegue injetar HTML, imagem, link ou formatação na página.
- Coordenadas: números finitos dentro do globo.
- Privacidade: no endereço da página a posição vai com 2 casas decimais (~1 km), o mesmo detalhe que
  o painel usa para buscar os dados — o ponto exato do GPS não fica no histórico nem em links.
"""
import math
import re
import unicodedata

LIMITE_NOME = 80
CASAS_LINK = 2  # ~1,1 km: suficiente para clima (~50 km) e solo (250 m) sem expor a casa de ninguém

_PROIBIDOS = re.compile(r"[^\w\s\-–.,()/'ºª]")


def texto_seguro(texto, limite=LIMITE_NOME):
    """Nome de lugar/propriedade sem nada que vire código, link ou formatação."""
    if not isinstance(texto, str):
        return ""
    texto = unicodedata.normalize("NFC", texto)
    texto = "".join(c for c in texto if unicodedata.category(c)[0] != "C")  # tira caracteres invisíveis
    texto = _PROIBIDOS.sub("", texto).replace("_", " ")
    texto = re.sub(r"(?i)www\.|\bhttps?\b|\bftp\b", "", texto)  # nada de endereço de site no nome
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:limite]


def coordenada(lat, lon):
    """(lat, lon) em float se forem válidas; senão ValueError."""
    lat, lon = float(lat), float(lon)
    if not (math.isfinite(lat) and math.isfinite(lon)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("coordenada fora do globo")
    return lat, lon


def para_link(valor):
    """Coordenada arredondada para ir no endereço da página."""
    return f"{valor:.{CASAS_LINK}f}"
