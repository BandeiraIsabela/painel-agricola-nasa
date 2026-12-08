"""Dados do IBGE: produtividade das lavouras por município e contornos dos municípios.

- Produção Agrícola Municipal (PAM), API SIDRA: tabela 1612 (lavouras temporárias) e
  1613 (lavouras permanentes). Variáveis: 112 = rendimento médio (kg/ha), 214 = quantidade produzida (t),
  215 = valor da produção (mil R$) e 216 = área colhida (ha). Valor ÷ quantidade = preço médio recebido.
- Malhas territoriais (API de serviços de dados do IBGE).
"""
import pandas as pd
import requests
import streamlit as st

UM_MES = 60 * 60 * 24 * 30
CLASSIFICACAO = {1612: "c81", 1613: "c82"}  # produtos das lavouras temporárias / permanentes


def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):  # "-", "...", "X" = sem produção ou dado sigiloso
        return None


@st.cache_data(show_spinner=False, ttl=UM_MES)
def producao_municipio(geocodigo, tabela, anos=10):
    """Rendimento, quantidade, valor e área de todos os produtos de uma tabela, últimos `anos` anos.
    Colunas: codigo, produto, ano, rendimento (kg/ha), quantidade (t), valor (mil R$), area (ha)."""
    url = (f"https://apisidra.ibge.gov.br/values/t/{tabela}/n6/{geocodigo}/v/112,214,215,216/"
           f"p/last%20{anos}/{CLASSIFICACAO[tabela]}/all")
    resp = requests.get(url, timeout=40)
    resp.raise_for_status()
    linhas = resp.json()[1:]  # a 1ª linha é o cabeçalho
    df = pd.DataFrame([{"codigo": int(x["D4C"]), "produto": x["D4N"], "ano": int(x["D3C"]),
                        "variavel": x["D2C"], "valor": _numero(x["V"])} for x in linhas])
    if df.empty:
        return pd.DataFrame(columns=["codigo", "produto", "ano", "rendimento", "quantidade", "valor", "area"])
    df = df.pivot_table(index=["codigo", "produto", "ano"], columns="variavel", values="valor",
                        aggfunc="first").reset_index()
    df = df.rename(columns={"112": "rendimento", "214": "quantidade", "215": "valor", "216": "area"})
    for col in ("rendimento", "quantidade", "valor", "area"):
        if col not in df:
            df[col] = None
    return df


def serie_cultura(geocodigo, ibge):
    """Série anual de uma cultura no município, ou None.
    Colunas: ano, rendimento (kg/ha), area (ha), preco (R$/kg recebido pelo produtor, se houver)."""
    if not geocodigo or not ibge:
        return None
    tabela, codigo = ibge
    df = producao_municipio(geocodigo, tabela)
    df = df[(df["codigo"] == codigo) & df["rendimento"].notna() & (df["rendimento"] > 0)]
    if df.empty:
        return None
    df = df.sort_values("ano").copy()
    q = pd.to_numeric(df["quantidade"], errors="coerce")
    v = pd.to_numeric(df["valor"], errors="coerce")
    df["preco"] = (v * 1000 / (q * 1000)).where(q > 0)  # mil R$ / t  ->  R$ / kg
    return df[["ano", "rendimento", "area", "preco"]]


def formatar_rendimento(kg_ha, sacas=False):
    """'4,2 t/ha' ou, para grãos e café, '4,2 t/ha (70 sc/ha)' (saca de 60 kg)."""
    t = f"{kg_ha / 1000:.1f}".replace(".", ",")
    return f"{t} t/ha ({kg_ha / 60:.0f} sc/ha)" if sacas else f"{t} t/ha"


@st.cache_data(show_spinner=False, ttl=UM_MES)
def malha_estado(uf):
    """GeoJSON com o contorno (simplificado) de cada município do estado."""
    resp = requests.get(
        f"https://servicodados.ibge.gov.br/api/v3/malhas/estados/{uf}",
        params={"intrarregiao": "municipio", "qualidade": "minima", "formato": "application/vnd.geo+json"},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()
