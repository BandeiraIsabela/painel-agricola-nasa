"""El Niño / La Niña a partir do índice ONI da NOAA.

O ONI é a anomalia de temperatura do mar no Pacífico (média de 3 meses).
Regra oficial da NOAA: El Niño quando ONI >= +0,5 por pelo menos 5 trimestres
seguidos; La Niña quando ONI <= -0,5 por pelo menos 5 trimestres seguidos.
"""
import pandas as pd
import requests
import streamlit as st

URL_ONI = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
# Trimestre -> mês central (DJF = dez/jan/fev -> janeiro)
TRIMESTRES = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]

EL_NINO, LA_NINA, NEUTRO = "El Niño", "La Niña", "Neutro"
ICONES = {EL_NINO: "🔥", LA_NINA: "❄️", NEUTRO: "⚖️"}


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def carregar_oni():
    """Tabela com ano, mês (1-12), anomalia e fase (El Niño / La Niña / Neutro)."""
    texto = requests.get(URL_ONI, timeout=30).text
    linhas = []
    for linha in texto.strip().splitlines()[1:]:
        partes = linha.split()
        if len(partes) == 4 and partes[0] in TRIMESTRES:
            linhas.append({"ano": int(partes[1]), "mes": TRIMESTRES.index(partes[0]) + 1,
                           "anomalia": float(partes[3])})
    df = pd.DataFrame(linhas).sort_values(["ano", "mes"]).reset_index(drop=True)

    # aplica a regra dos 5 trimestres seguidos
    df["fase"] = NEUTRO
    for fase, condicao in ((EL_NINO, df["anomalia"] >= 0.5), (LA_NINA, df["anomalia"] <= -0.5)):
        grupo = (condicao != condicao.shift()).cumsum()
        tamanho = condicao.groupby(grupo).transform("size")
        df.loc[condicao & (tamanho >= 5), "fase"] = fase
    return df


def intensidade(anomalia):
    a = abs(anomalia)
    fem = anomalia < 0  # "La Niña" é feminino
    if a >= 1.5:
        return "forte"
    if a >= 1.0:
        return "moderada" if fem else "moderado"
    return "fraca" if fem else "fraco"


def clima_na_fase(historico, oni, fase=None):
    """Média de cada mês considerando só os anos em que aquele mês estava na fase pedida.
    fase=None usa todos os anos. Retorna (tabela no formato do painel, nº de anos por mês)."""
    from nasa import NOMES_MESES

    dados = historico.merge(oni[["ano", "mes", "fase"]], on=["ano", "mes"], how="inner")
    if fase:
        dados = dados[dados["fase"] == fase]
    medias = dados.groupby("mes").agg(temp=("temp", "mean"), umid=("umid", "mean"),
                                      chuva=("chuva", "mean"), anos=("ano", "nunique"))
    medias = medias.reindex(range(1, 13))
    tabela = pd.DataFrame({
        "Mês": NOMES_MESES,
        "Temperatura (°C)": medias["temp"].round(1).values,
        "Umidade (%)": medias["umid"].round(1).values,
        "Chuva (mm)": medias["chuva"].round(0).values,
    })
    return tabela, medias["anos"].fillna(0).astype(int).tolist()


def situacao_atual(oni):
    """Texto curto sobre o último dado da NOAA."""
    ult = oni.iloc[-1]
    if ult["anomalia"] >= 0.5:
        fase = EL_NINO
    elif ult["anomalia"] <= -0.5:
        fase = LA_NINA
    else:
        return NEUTRO, "⚖️ Hoje o Pacífico está **neutro** (sem El Niño nem La Niña)."
    trimestre = TRIMESTRES[int(ult["mes"]) - 1]
    return fase, (f"{ICONES[fase]} Hoje há **{fase} {intensidade(ult['anomalia'])}** "
                  f"no Pacífico (NOAA, trimestre {trimestre}/{int(ult['ano'])}: {ult['anomalia']:+.1f} °C).")
