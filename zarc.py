"""Zoneamento Agrícola de Risco Climático (ZARC) — MAPA/Embrapa.

Lê o arquivo gerado por preparar_zarc.py. Cada linha tem um texto de 36 letras,
uma por decêndio (períodos de ~10 dias): "2"=20% de risco, "3"=30%, "4"=40%, "0"=não indicado.
"""
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from culturas import CULTURAS

ARQUIVO = Path(__file__).parent / "dados" / "zarc.parquet"
SOLOS = ["Não sei", "Arenoso", "Médio", "Argiloso"]
MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
FIM_MES = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# culturas do painel -> nomes no ZARC
EQUIVALENTES = {nome: c["zarc"] for nome, c in CULTURAS.items() if c["zarc"]}


@st.cache_resource(show_spinner=False)
def carregar():
    """Tabela do ZARC ou None se o arquivo ainda não foi gerado."""
    if not ARQUIVO.exists():
        return None
    return pd.read_parquet(ARQUIVO)


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24 * 30)
def municipio_do_ponto(lat, lon):
    """(geocódigo IBGE de 7 dígitos, nome, UF) do município onde fica o ponto."""
    resp = requests.get(
        "https://nominatim.openstreetmap.org/reverse",
        params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 10, "extratags": 1},
        headers={"User-Agent": "painel-agricultor/1.0"}, timeout=20,
    )
    resp.raise_for_status()
    j = resp.json()
    codigo = (j.get("extratags") or {}).get("IBGE:GEOCODIGO", "")[:7]
    uf = j.get("address", {}).get("ISO3166-2-lvl4", "BR-")[3:]
    return (codigo or None), j.get("name"), uf


@st.cache_data(show_spinner=False, max_entries=500)
def riscos_municipio(_zarc, geocodigo, manejo, solo):
    """Uma linha por cultura com o texto de 36 riscos (o melhor entre os solos se 'Não sei').
    (_zarc começa com _ para o cache do Streamlit não tentar comparar a tabela inteira.)"""
    zarc = _zarc
    df = zarc[(zarc["geocodigo"] == geocodigo) & (zarc["manejo"] == manejo)]
    if solo != "Não sei":
        df = df[df["solo"] == solo]
    if df.empty:
        return {}
    resultado = {}
    for cultura, grupo in df.groupby("cultura"):
        melhores = []
        for i in range(36):
            valores = [int(r[i]) for r in grupo["riscos"] if r[i] != "0"]
            melhores.append(min(valores) if valores else 0)
        resultado[cultura] = melhores
    return resultado


@st.cache_data(show_spinner=False, max_entries=200)
def riscos_estado(_zarc, uf, cultura, manejo, solo, mes):
    """{geocódigo: (nome do município, menor risco no mês: 20/30/40, ou 0 = não indicado)}
    para todos os municípios de um estado — usado para pintar o mapa do ZARC."""
    nomes = EQUIVALENTES.get(cultura, [])
    df = _zarc[(_zarc["UF"] == uf) & (_zarc["manejo"] == manejo) & _zarc["cultura"].isin(nomes)]
    if solo != "Não sei":
        df = df[df["solo"] == solo]
    todos = _zarc.loc[_zarc["UF"] == uf, ["geocodigo", "municipio"]].drop_duplicates("geocodigo")
    resultado = {g: (m, 0) for g, m in zip(todos["geocodigo"], todos["municipio"])}
    if df.empty:
        return resultado
    # os 3 decêndios do mês viram números; 0 (não indicado) não conta como "menor risco"
    decs = pd.concat([df["riscos"].str[mes * 3 + i].astype(int) for i in range(3)], axis=1)
    melhor = decs.replace(0, 99).min(axis=1)
    por_mun = melhor.groupby(df["geocodigo"]).min()
    for g, r in por_mun.items():
        resultado[g] = (resultado.get(g, ("", 0))[0], 0 if r == 99 else int(r) * 10)
    return resultado


def risco_no_mes(riscos, mes):
    """Menor risco (20/30/40) nos 3 decêndios do mês, ou 0 se não indicado."""
    valores = [r for r in riscos[mes * 3: mes * 3 + 3] if r]
    return min(valores) * 10 if valores else 0


def _data(dec, inicio):
    mes, parte = divmod(dec, 3)
    dia = (1, 11, 21)[parte] if inicio else (10, 20, FIM_MES[mes])[parte]
    return f"{dia:02d}/{MESES_CURTOS[mes]}"


def periodos(riscos, so_mes=None):
    """Texto com os períodos de plantio indicados, ex.: '01/out a 20/dez'."""
    idx = range(so_mes * 3, so_mes * 3 + 3) if so_mes is not None else range(36)
    ativos = [i for i in idx if riscos[i]]
    if not ativos:
        return "—"
    blocos, ini, ant = [], ativos[0], ativos[0]
    for i in ativos[1:]:
        if i != ant + 1:
            blocos.append((ini, ant))
            ini = i
        ant = i
    blocos.append((ini, ant))
    return ", ".join(f"{_data(a, True)} a {_data(b, False)}" for a, b in blocos)


def rotulo_risco(risco):
    return {20: "✅ Baixo (20%)", 30: "🟡 Médio (30%)", 40: "🟠 Alto (40%)"}.get(risco, "❌ Não indicado")


def cor_risco(risco):
    return {20: "#2e9e44", 30: "#f2c230", 40: "#e8833a"}.get(risco, "#d64541")


def risco_na_data(riscos, data):
    """Risco (20/30/40) do decêndio da data (dias 1-10, 11-20, 21-fim), ou 0 se não indicado."""
    dec = (data.month - 1) * 3 + min((data.day - 1) // 10, 2)
    return riscos[dec] * 10 if riscos[dec] else 0


def selo_seguro(risco):
    """(classe CSS, texto curto, explicação) sobre seguro rural e crédito, ou None se não há ZARC.

    risco: 20/30/40 = dentro da janela do ZARC; 0 = fora; None = cultura não zoneada aqui.
    """
    if risco is None:
        return None
    if risco:
        return ("seguro-ok", "Dentro do ZARC: Proagro e seguro com subsídio",
                "Plantando nesta janela, a lavoura pode ter Proagro, seguro rural com subvenção do governo "
                "(PSR) e crédito de custeio nas regras oficiais.")
    return ("seguro-nao", "Fora do ZARC: sem Proagro nem seguro com subsídio",
            "Fora da janela do ZARC a lavoura perde o acesso ao Proagro e à subvenção do seguro rural, e o "
            "banco pode negar o crédito de custeio.")
