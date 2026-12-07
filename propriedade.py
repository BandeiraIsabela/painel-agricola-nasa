"""Contorno da propriedade: área de um desenho e retângulo a partir de medidas."""
import math

RAIO_TERRA = 6_371_008.8  # metros


def _para_metros(pontos):
    """Projeta [(lat, lon)] em metros num plano local (bom para áreas de fazenda)."""
    lat0 = sum(p[0] for p in pontos) / len(pontos)
    lon0 = sum(p[1] for p in pontos) / len(pontos)
    k = math.cos(math.radians(lat0))
    return [(math.radians(lon - lon0) * RAIO_TERRA * k, math.radians(lat - lat0) * RAIO_TERRA)
            for lat, lon in pontos]


def area_m2(pontos):
    """Área em m² de um polígono [(lat, lon), ...]."""
    if len(pontos) < 3:
        return 0.0
    xy = _para_metros(pontos)
    soma = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:] + xy[:1]))
    return abs(soma) / 2


def perimetro_m(pontos):
    xy = _para_metros(pontos)
    return sum(math.dist(a, b) for a, b in zip(xy, xy[1:] + xy[:1]))


def centro(pontos):
    return (sum(p[0] for p in pontos) / len(pontos), sum(p[1] for p in pontos) / len(pontos))


def retangulo(lat, lon, largura_m, comprimento_m):
    """Retângulo centrado no ponto: largura no sentido leste-oeste, comprimento norte-sul."""
    dlat = math.degrees(comprimento_m / 2 / RAIO_TERRA)
    dlon = math.degrees(largura_m / 2 / (RAIO_TERRA * math.cos(math.radians(lat))))
    return [(lat - dlat, lon - dlon), (lat - dlat, lon + dlon),
            (lat + dlat, lon + dlon), (lat + dlat, lon - dlon)]


def de_geojson(desenho):
    """Converte um desenho (GeoJSON do mapa) em [(lat, lon)]."""
    geo = desenho.get("geometry", desenho)
    if geo.get("type") != "Polygon":
        return None
    return [(y, x) for x, y in geo["coordinates"][0][:-1]]


def formatar_area(m2):
    ha = m2 / 10_000
    m2_txt = f"{m2:,.0f}".replace(",", ".")
    ha_txt = f"{ha:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{ha_txt} ha ({m2_txt} m²)"
