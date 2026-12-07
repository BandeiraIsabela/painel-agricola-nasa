"""Solo (ISRIC SoilGrids) e água (NASA POWER) do ponto escolhido.

- SoilGrids: argila, areia, silte, pH e carbono orgânico do solo, mapa mundial de 250 m.
- NASA POWER: umidade do solo na zona das raízes (GWETROOT) e dados para estimar
  quanto de água a lavoura perde por evaporação (ET0, fórmula de Hargreaves).
"""
import math
import time

import pandas as pd
import requests
import streamlit as st

from nasa import BASE, DIAS_MES, MESES

UM_MES = 60 * 60 * 24 * 30

# Água que cada tipo de solo consegue guardar para as raízes (~60 cm de profundidade), em mm.
# Valores típicos: solo arenoso segura pouca água, argiloso segura mais.
AGUA_MAXIMA = {"Arenoso": 40, "Médio": 70, "Argiloso": 100}

# Camadas de 0 a 30 cm (onde ficam a maior parte das raízes) e a espessura de cada uma
CAMADAS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}


@st.cache_data(show_spinner=False, ttl=UM_MES)
def solo_ponto(lat, lon):
    """Dicionário com argila, areia, silte (%), pH e matéria orgânica (%) de 0 a 30 cm.
    Retorna None se o ponto não tem dado (água, cidade, gelo...)."""
    params = [("lat", lat), ("lon", lon), ("value", "mean")]
    params += [("property", p) for p in ("clay", "sand", "silt", "phh2o", "soc")]
    params += [("depth", d) for d in CAMADAS]
    # o SoilGrids aceita poucos pedidos por minuto e às vezes fica sobrecarregado:
    # se recusar (429/503), espera um pouco e tenta mais uma vez; não espera mais que ~25 s
    for tentativa in range(2):
        resp = requests.get("https://rest.isric.org/soilgrids/v2.0/properties/query",
                            params=params, timeout=(5, 25))
        if resp.status_code != 429 and resp.status_code < 500:
            break
        if tentativa == 0:
            time.sleep(3)
    resp.raise_for_status()
    valores = {}
    for camada in resp.json()["properties"]["layers"]:
        fator = camada["unit_measure"]["d_factor"]
        soma = peso = 0
        for d in camada["depths"]:
            v = d["values"]["mean"]
            if v is not None:
                soma += v / fator * CAMADAS[d["label"]]
                peso += CAMADAS[d["label"]]
        valores[camada["name"]] = soma / peso if peso else None
    if None in (valores.get("clay"), valores.get("sand"), valores.get("phh2o")):
        return None
    argila = round(valores["clay"])
    return {
        "argila": argila,
        "areia": round(valores["sand"]),
        "silte": round(valores.get("silt") or 0),
        "ph": round(valores["phh2o"], 1),
        # carbono orgânico (g/kg) × 1,724 = matéria orgânica; ÷ 10 para virar %
        "materia_organica": round((valores.get("soc") or 0) * 1.724 / 10, 1),
        "textura": textura(argila),
        "fonte": "SoilGrids",
    }


def da_analise(argila, ph, materia_organica=None):
    """Mesmo formato de solo_ponto, a partir da análise de solo que o agricultor digitou."""
    return {"argila": round(argila), "areia": None, "silte": None, "ph": round(ph, 1),
            "materia_organica": materia_organica, "textura": textura(argila), "fonte": "sua análise"}


def textura(argila):
    """Mesmos 3 grupos usados no ZARC."""
    if argila < 15:
        return "Arenoso"
    if argila <= 35:
        return "Médio"
    return "Argiloso"


def descrever_ph(ph):
    if ph < 5.0:
        return "muito ácido"
    if ph < 5.5:
        return "ácido"
    if ph < 6.0:
        return "pouco ácido"
    if ph <= 7.0:
        return "bom"
    return "alcalino"


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def agua_ponto(lat, lon):
    """12 meses: umidade do solo nas raízes (0-1) e evaporação de referência ET0 (mm/mês)."""
    params = {"parameters": "T2M,T2M_RANGE,TOA_SW_DWN,GWETROOT", "community": "AG",
              "latitude": lat, "longitude": lon, "format": "JSON"}
    resp = requests.get(f"{BASE}/point", params=params, timeout=60)
    resp.raise_for_status()
    p = resp.json()["properties"]["parameter"]
    linhas = []
    for m, dias in zip(MESES, DIAS_MES):
        # Hargreaves: ET0 = 0,0023 × (T + 17,8) × √(Tmáx − Tmín) × Ra   (Ra em mm/dia = MJ × 0,408)
        et0_dia = 0.0023 * (p["T2M"][m] + 17.8) * math.sqrt(max(p["T2M_RANGE"][m], 0)) \
            * p["TOA_SW_DWN"][m] * 0.408
        linhas.append({"umidade_solo": p["GWETROOT"][m], "et0": round(et0_dia * dias)})
    return pd.DataFrame(linhas)


def agua_guardada(umidade_solo, tipo_solo):
    """mm de água que as raízes ainda conseguem tirar do solo.
    A NASA dá a umidade de 0 (seco) a 1 (encharcado); abaixo de ~0,3 a planta já não consegue puxar."""
    disponivel = min(max((umidade_solo - 0.3) / 0.7, 0), 1)
    return round(AGUA_MAXIMA.get(tipo_solo, AGUA_MAXIMA["Médio"]) * disponivel)


def falta_agua(chuva, et0, guardada):
    """mm que faltam no mês (quanto irrigar); 0 se chuva + solo dão conta."""
    return max(0, round(et0 - chuva - guardada))
