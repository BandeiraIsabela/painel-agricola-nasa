"""Saúde da vegetação por satélite: NDVI do MODIS (NASA), pixel de 250 m, uma imagem a cada 16 dias.

Serviço gratuito do ORNL DAAC (NASA). Ele é lento (~30 s por pedido) e aceita até 10 datas
por pedido, então os pedidos são feitos em paralelo.
"""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import streamlit as st

BASE = "https://modis.ornl.gov/rst/api/v1"
PRODUTOS = ["MOD13Q1", "MYD13Q1"]  # satélites Terra e Aqua (se um falhar, tenta o outro)
BANDA = "250m_16_days_NDVI"
POR_PEDIDO = 10


def _datas(produto, lat, lon):
    resp = requests.get(f"{BASE}/{produto}/dates", params={"latitude": lat, "longitude": lon}, timeout=60)
    resp.raise_for_status()
    return [d["modis_date"] for d in resp.json()["dates"]]


def _bloco(produto, lat, lon, inicio, fim):
    resp = requests.get(f"{BASE}/{produto}/subset", timeout=120, params={
        "latitude": lat, "longitude": lon, "band": BANDA, "startDate": inicio, "endDate": fim,
        "kmAboveBelow": 0, "kmLeftRight": 0})
    resp.raise_for_status()
    j = resp.json()
    escala = float(j.get("scale") or 0.0001)
    return [(s["calendar_date"], s["data"][0] * escala) for s in j["subset"] if s["data"]]


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def ndvi_ponto(lat, lon, imagens=46):
    """Série de NDVI (~2 anos com 46 imagens). Colunas: data, ndvi (-1 a 1)."""
    erro = None
    for produto in PRODUTOS:
        try:
            datas = _datas(produto, lat, lon)[-imagens:]
            blocos = [datas[i:i + POR_PEDIDO] for i in range(0, len(datas), POR_PEDIDO)]
            with ThreadPoolExecutor(len(blocos)) as ex:
                partes = ex.map(lambda b: _bloco(produto, lat, lon, b[0], b[-1]), blocos)
            linhas = [x for parte in partes for x in parte]
            df = pd.DataFrame(linhas, columns=["data", "ndvi"])
            df["data"] = pd.to_datetime(df["data"])
            df = df[df["ndvi"].between(-1, 1)].drop_duplicates("data").sort_values("data")
            if not df.empty:
                return df.reset_index(drop=True)
        except Exception as e:  # tenta o próximo satélite
            erro = e
    raise RuntimeError(f"NDVI indisponível: {erro}")


def descrever_ndvi(valor):
    if valor < 0.2:
        return "solo exposto ou palha"
    if valor < 0.4:
        return "vegetação rala ou pasto seco"
    if valor < 0.6:
        return "vegetação moderada"
    return "vegetação densa e vigorosa"
