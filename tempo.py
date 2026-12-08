"""Previsão do tempo dia a dia (16 dias) e os dias bons para semear.

Fonte: Open-Meteo (modelos de previsão do tempo, uso não comercial gratuito).
Pedimos também os 7 dias anteriores, para saber quanto choveu antes de cada dia.
"""
import pandas as pd
import requests
import streamlit as st

from culturas import CULTURAS
from nasa import LIMITE_GEADA

URL = "https://api.open-meteo.com/v1/forecast"

# Regras de semeadura (simples e à mostra no painel)
CHUVA_ANTES_MIN = 20    # mm nos 5 dias anteriores: solo úmido o bastante para germinar
CHUVA_FORTE = 30        # mm em um dia: encharca, compacta e leva a semente
CHUVA_DEPOIS_MIN = 10   # mm nos 7 dias seguintes: a plantinha precisa de água depois de nascer
DIAS_DEPOIS = 7


@st.cache_data(show_spinner=False, ttl=60 * 60 * 3)
def previsao_diaria(lat, lon):
    """Uma linha por dia (7 dias atrás + 16 à frente): data, chuva, tmin, tmax, tmedia, prob_chuva, et0,
    umidade_solo (m³/m³, 3 a 9 cm, média do dia) e passado (True para os dias que já foram)."""
    params = {"latitude": lat, "longitude": lon, "timezone": "auto", "past_days": 7, "forecast_days": 16,
              "daily": "precipitation_sum,temperature_2m_min,temperature_2m_max,temperature_2m_mean,"
                       "precipitation_probability_max,et0_fao_evapotranspiration",
              "hourly": "soil_moisture_3_to_9cm"}
    resp = requests.get(URL, params=params, timeout=40)
    resp.raise_for_status()
    j = resp.json()
    d = j["daily"]
    df = pd.DataFrame({"data": pd.to_datetime(d["time"]), "chuva": d["precipitation_sum"],
                       "tmin": d["temperature_2m_min"], "tmax": d["temperature_2m_max"],
                       "tmedia": d["temperature_2m_mean"], "prob_chuva": d["precipitation_probability_max"],
                       "et0": d["et0_fao_evapotranspiration"]})
    h = pd.DataFrame({"hora": pd.to_datetime(j["hourly"]["time"]), "solo": j["hourly"]["soil_moisture_3_to_9cm"]})
    solo = h.groupby(h["hora"].dt.normalize())["solo"].mean()
    df["umidade_solo"] = df["data"].map(solo)
    df["chuva"] = df["chuva"].fillna(0.0)
    hoje = pd.Timestamp.now(tz=j.get("timezone") or None).tz_localize(None).normalize()
    df["passado"] = df["data"] < hoje
    return df


def dias_de_plantio(df, cultura):
    """Avalia cada dia da previsão (de hoje em diante) para semear `cultura`.

    Retorna DataFrame com data, situacao ('Bom', 'Atenção', 'Ruim') e motivo.
    Regras: solo úmido (chuva dos 5 dias anteriores), sem chuva forte no dia e no seguinte,
    chuva nos 7 dias seguintes, sem geada nos 3 dias seguintes e temperatura na faixa da cultura.
    """
    c = CULTURAS[cultura]
    t_min, t_max = c["temp"]
    linhas = []
    futuros = df.index[~df["passado"]]
    ultimo = df.index[-1]
    for i in futuros:
        dia = df.loc[i]
        antes = df.loc[max(i - 5, 0):i - 1, "chuva"].sum()
        depois_idx = range(i, min(i + DIAS_DEPOIS, ultimo + 1))
        depois = df.loc[list(depois_idx), "chuva"].sum()
        completo = i + DIAS_DEPOIS - 1 <= ultimo  # a previsão cobre os 7 dias seguintes?
        forte = max(dia["chuva"], df.loc[min(i + 1, ultimo), "chuva"])
        geada = df.loc[i:min(i + 3, ultimo), "tmin"].min() <= LIMITE_GEADA and c["geada"]

        ruins, atencao = [], []
        if geada:
            ruins.append("risco de geada nos próximos dias")
        if forte >= CHUVA_FORTE:
            ruins.append(f"chuva forte ({forte:.0f} mm) encharca o solo")
        if antes < CHUVA_ANTES_MIN and dia["chuva"] < CHUVA_ANTES_MIN:
            (atencao if antes >= CHUVA_ANTES_MIN / 2 else ruins).append(
                f"solo seco (choveu {antes:.0f} mm nos 5 dias antes)")
        if depois < CHUVA_DEPOIS_MIN:
            if completo:
                ruins.append(f"pouca chuva depois ({depois:.0f} mm na semana)")
            else:
                atencao.append("fim da previsão: não dá para saber se chove depois")
        if not t_min - 2 <= dia["tmedia"] <= t_max + 2:
            atencao.append(f"temperatura de {dia['tmedia']:.0f} °C fora do ideal ({t_min}–{t_max} °C)")

        if ruins:
            situacao, motivo = "Ruim", "; ".join(ruins + atencao)
        elif atencao:
            situacao, motivo = "Atenção", "; ".join(atencao)
        else:
            situacao, motivo = "Bom", f"solo úmido ({antes:.0f} mm antes) e chuva na semana ({depois:.0f} mm)"
        linhas.append({"data": dia["data"], "chuva": dia["chuva"], "tmin": dia["tmin"], "tmax": dia["tmax"],
                       "prob_chuva": dia["prob_chuva"], "situacao": situacao, "motivo": motivo})
    return pd.DataFrame(linhas)
