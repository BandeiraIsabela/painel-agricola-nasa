"""Acesso aos dados da NASA POWER (médias climáticas de vários anos)."""
import calendar
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import streamlit as st

BASE = "https://power.larc.nasa.gov/api/temporal/climatology"
MESES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
NOMES_MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
               "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
DIAS_MES = [calendar.monthrange(2023, i + 1)[1] for i in range(12)]
UM_DIA = 60 * 60 * 24


@st.cache_data(show_spinner=False, ttl=UM_DIA)
def clima_ponto(lat, lon):
    """Tabela com 12 meses: temperatura, umidade e chuva de um ponto."""
    params = {"parameters": "T2M,RH2M,PRECTOTCORR", "community": "AG",
              "latitude": lat, "longitude": lon, "format": "JSON"}
    resp = requests.get(f"{BASE}/point", params=params, timeout=60)
    resp.raise_for_status()
    p = resp.json()["properties"]["parameter"]
    return pd.DataFrame({
        "Mês": NOMES_MESES,
        "Temperatura (°C)": [round(p["T2M"][m], 1) for m in MESES],
        "Umidade (%)": [round(p["RH2M"][m], 1) for m in MESES],
        "Chuva (mm)": [round(p["PRECTOTCORR"][m] * d) for m, d in zip(MESES, DIAS_MES)],  # mm/dia → mm/mês
    })


@st.cache_data(show_spinner=False, ttl=UM_DIA)
def historico_ponto(lat, lon, ano_inicio=1981):
    """Valores de cada mês de cada ano (desde 1981) para um ponto.
    Usado para comparar anos de El Niño, La Niña e neutros."""
    ano_fim = pd.Timestamp.today().year - 1
    params = {"parameters": "T2M,RH2M,PRECTOTCORR,T2M_MIN", "community": "AG",
              "latitude": lat, "longitude": lon, "start": ano_inicio, "end": ano_fim,
              "format": "JSON"}
    resp = requests.get(f"{BASE.replace('climatology', 'monthly')}/point", params=params, timeout=120)
    resp.raise_for_status()
    p = resp.json()["properties"]["parameter"]
    linhas = []
    for chave, temp in p["T2M"].items():
        ano, mes = int(chave[:4]), int(chave[4:])
        if mes == 13:  # 13 = média do ano, não é um mês
            continue
        umid, chuva = p["RH2M"][chave], p["PRECTOTCORR"][chave]
        if -999 in (temp, umid, chuva):  # dado faltando
            continue
        dias = calendar.monthrange(ano, mes)[1]
        tmin = p["T2M_MIN"].get(chave, -999)
        linhas.append({"ano": ano, "mes": mes, "temp": temp, "umid": umid, "chuva": chuva * dias,
                       "tmin": None if tmin == -999 else tmin})
    return pd.DataFrame(linhas)


# Ar a 2 m abaixo de ~2 °C já costuma formar geada no chão e nas folhas
LIMITE_GEADA = 2.0


def chance_geada(historico):
    """Para cada mês (0-11), a fração dos anos em que a mínima do mês ficou ≤ 2 °C."""
    if historico is None or "tmin" not in historico:
        return None
    validos = historico.dropna(subset=["tmin"])
    chance = (validos["tmin"] <= LIMITE_GEADA).groupby(validos["mes"]).mean()
    return [round(float(chance.get(m, 0.0)), 2) for m in range(1, 13)]


@st.cache_data(show_spinner=False, ttl=60 * 60 * 6)
def previsao_sazonal(lat, lon):
    """Previsão dos próximos ~6 meses (modelo europeu ECMWF SEAS5, via Open-Meteo).
    Retorna ano, mes (0-11), temp_anom (°C), chuva (mm) e chuva_anom (mm), relativos ao normal do modelo."""
    resp = requests.get(
        "https://seasonal-api.open-meteo.com/v1/seasonal",
        params={"latitude": lat, "longitude": lon,
                "monthly": "temperature_2m_anomaly,precipitation_mean,precipitation_anomaly"},
        timeout=30,
    )
    resp.raise_for_status()
    p = resp.json()["monthly"]
    linhas = []
    for data, t_anom, chuva, c_anom in zip(p["time"], p["temperature_2m_anomaly"],
                                           p["precipitation_mean"], p["precipitation_anomaly"]):
        if None in (t_anom, chuva, c_anom):
            continue
        ano, mes = int(data[:4]), int(data[5:7]) - 1
        linhas.append({"ano": ano, "mes": mes, "temp_anom": t_anom, "chuva": chuva, "chuva_anom": c_anom})
    return pd.DataFrame(linhas)


def aplicar_previsao(normal, previsao):
    """Clima do painel com a previsão aplicada sobre o normal da NASA (meses fora da previsão = normal).
    Temperatura: normal + anomalia. Chuva: normal × (previsto ÷ normal do modelo)."""
    tabela = normal.copy()
    meses = []
    for r in previsao.itertuples():
        base_modelo = r.chuva - r.chuva_anom
        fator = r.chuva / base_modelo if base_modelo > 1 else 1.0
        fator = min(max(fator, 0.2), 3.0)
        tabela.loc[r.mes, "Temperatura (°C)"] = round(tabela.loc[r.mes, "Temperatura (°C)"] + r.temp_anom, 1)
        tabela.loc[r.mes, "Chuva (mm)"] = round(tabela.loc[r.mes, "Chuva (mm)"] * fator)
        meses.append(r.mes)
    return tabela, meses


def _regional(parametro, lat, lon, raio):
    params = {"parameters": parametro, "community": "AG", "format": "JSON",
              "latitude-min": lat - raio, "latitude-max": lat + raio,
              "longitude-min": lon - raio, "longitude-max": lon + raio}
    resp = requests.get(f"{BASE}/regional", params=params, timeout=120)
    resp.raise_for_status()
    pontos = {}
    for f in resp.json()["features"]:
        x, y = f["geometry"]["coordinates"][:2]
        pontos[(round(y, 3), round(x, 3))] = f["properties"]["parameter"][parametro]
    return pontos


@st.cache_data(show_spinner=False, ttl=UM_DIA)
def clima_regiao(lat, lon, raio=2):
    """Grade de pontos ao redor (lat, lon). A API só aceita 1 parâmetro por vez,
    então fazemos 3 chamadas em paralelo."""
    with ThreadPoolExecutor(3) as ex:
        t, u, c = ex.map(lambda p: _regional(p, lat, lon, raio), ["T2M", "RH2M", "PRECTOTCORR"])
    linhas = []
    for chave in t.keys() & u.keys() & c.keys():
        for i, m in enumerate(MESES):
            linhas.append({"lat": chave[0], "lon": chave[1], "mes": i,
                           "temp": t[chave][m], "umid": u[chave][m],
                           "chuva": c[chave][m] * DIAS_MES[i]})
    return pd.DataFrame(linhas)


@st.cache_data(show_spinner=False, ttl=UM_DIA)
def procurar_cidade(nome):
    """Converte nome de cidade em (lat, lon, nome completo) usando o OpenStreetMap."""
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": nome, "format": "json", "limit": 1, "countrycodes": "br"},
        headers={"User-Agent": "painel-agricultor/1.0"}, timeout=20,
    )
    resp.raise_for_status()
    achados = resp.json()
    if not achados:
        return None
    a = achados[0]
    return float(a["lat"]), float(a["lon"]), a["display_name"]
