"""Painel do Agricultor — clima da NASA, previsão sazonal, El Niño/La Niña, solo, geada,
zoneamento oficial (ZARC), produtividade do IBGE, NDVI por satélite e contorno da propriedade.

Rodar:  streamlit run app.py
"""
import math
import re
from html import escape
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from folium.plugins import Draw
from streamlit_folium import st_folium

import ibge
import propriedades
import satelite
import solo as solos
import zarc
from culturas import CULTURAS, avaliar_cultura, cor, descrever_ciclo, ranking, rotulo
from enso import EL_NINO, ICONES, LA_NINA, NEUTRO, carregar_oni, clima_na_fase, situacao_atual
from nasa import (NOMES_MESES, aplicar_previsao, chance_geada, clima_ponto, clima_regiao, historico_ponto,
                  previsao_sazonal, procurar_cidade)
from propriedade import area_m2, centro, de_geojson, formatar_area, perimetro_m, retangulo
from relatorio import gerar_relatorio

st.set_page_config(page_title="Painel do Agricultor", page_icon="🌱", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'estilo.css').read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True)

COLS = ["Temperatura (°C)", "Umidade (%)", "Chuva (mm)"]
PREVISAO, NORMAL = "previsao", "normal"
ROTULOS_ANO = {PREVISAO: "📡 Previsão (próximos meses)", NORMAL: "Ano normal",
               EL_NINO: f"{ICONES[EL_NINO]} El Niño", LA_NINA: f"{ICONES[LA_NINA]} La Niña"}
MODOS = [":material/location_on: Local", ":material/draw: Desenhar", ":material/straighten: Medidas"]
CAMADAS = ["Sem cores", "Aptidão pelo clima", "Zoneamento oficial (ZARC)"]
MANEJOS = {"Sequeiro": "Só chuva (sequeiro)", "Irrigado": "Irrigado"}
RISCO_TEXTO = {20: "risco baixo (20%)", 30: "risco médio (30%)", 40: "risco alto (40%)"}
GRAOS = {"Milho", "Soja", "Feijão", "Arroz", "Trigo", "Aveia", "Cevada", "Sorgo", "Café", "Girassol",
         "Amendoim", "Canola", "Gergelim"}  # rendimento também em sacas de 60 kg
VERDE, AZUL, LARANJA = "#2E7D32", "#4A7FB5", "#E07B2E"

# Botão "Usar minha localização": pede a posição ao navegador (GPS do celular ou Wi-Fi do computador).
# Só funciona em endereço seguro (https ou localhost) — o navegador bloqueia em http comum.
GPS = st.components.v2.component(
    "minha_localizacao",
    html="<button type='button'>📍 Usar minha localização</button><div class='msg'></div>",
    css="""
    button { width: 100%; padding: .45rem .75rem; border-radius: .6rem; cursor: pointer; font: inherit;
             font-size: .9rem; border: 1px solid var(--st-primary-color); background: var(--st-primary-color);
             color: #fff; font-weight: 600; }
    button:hover { filter: brightness(1.08); }
    button:disabled { opacity: .6; cursor: wait; }
    .msg { font-size: .78rem; opacity: .75; margin-top: 4px; }
    .msg:empty { display: none; }
    """,
    js="""
    export default function(component) {
        const { parentElement, setTriggerValue } = component;
        const botao = parentElement.querySelector('button');
        const msg = parentElement.querySelector('.msg');
        botao.onclick = () => {
            if (!window.isSecureContext || !navigator.geolocation) {
                setTriggerValue('erro', 'inseguro');
                return;
            }
            botao.disabled = true;
            msg.textContent = 'Procurando sua posição… aceite o pedido do navegador.';
            navigator.geolocation.getCurrentPosition(
                (p) => {
                    botao.disabled = false; msg.textContent = '';
                    setTriggerValue('posicao', {lat: p.coords.latitude, lon: p.coords.longitude,
                                                precisao: p.coords.accuracy});
                },
                (e) => {
                    botao.disabled = false; msg.textContent = '';
                    setTriggerValue('erro', e.code === 1 ? 'negado' : e.code === 3 ? 'demorou' : 'indisponivel');
                },
                {enableHighAccuracy: true, timeout: 20000, maximumAge: 60000}
            );
        };
    }
    """,
)
ERROS_GPS = {
    "negado": "Você não permitiu o acesso à localização. Para liberar, clique no cadeado ao lado do "
              "endereço da página e permita a localização.",
    "demorou": "O GPS demorou para responder. Vá para um lugar aberto e tente de novo.",
    "indisponivel": "Não foi possível descobrir sua posição. Ligue a localização do aparelho e tente de novo.",
    "inseguro": "O navegador só libera a localização em endereço seguro (https). Abra o painel pelo "
                "endereço com https ou procure a cidade.",
}


def descrever_precisao(metros):
    return f"{metros:.0f} m" if metros < 1000 else f"{br(metros / 1000)} km"

if "ponto" not in st.session_state:
    st.session_state.ponto = (-15.78, -47.93)  # Brasília
    st.session_state.nome_local = "Brasília - DF"
    st.session_state.propriedade = None
    # link compartilhado: ?lat=..&lon=..&mes=..&nome=..
    q = st.query_params
    try:
        if "lat" in q and "lon" in q:
            st.session_state.ponto = (float(q["lat"]), float(q["lon"]))
            st.session_state.nome_local = q.get("nome", f"Ponto {float(q['lat']):.2f}, {float(q['lon']):.2f}")
        if "mes" in q and 1 <= int(q["mes"]) <= 12:
            st.session_state.mes = int(q["mes"]) - 1
    except ValueError:
        pass


def mudar_local(lat_, lon_, nome):
    st.session_state.ponto = (lat_, lon_)
    st.session_state.nome_local = nome
    st.session_state.propriedade = None  # local novo: apaga o contorno antigo
    st.session_state.analise_solo = None  # e a análise de solo da propriedade antiga


def abrir_salva():
    """Callback do seletor 'Minhas propriedades'."""
    nome = st.session_state.get("abrir")
    p = propriedades.carregar().get(nome) if nome else None
    if p:
        st.session_state.ponto = tuple(p["ponto"])
        st.session_state.nome_local = p["nome_local"]
        st.session_state.propriedade = [tuple(x) for x in p["contorno"]] if p.get("contorno") else None
        st.session_state.analise_solo = p.get("analise_solo")
    st.session_state.abrir = ""


def br(valor, casas=1):
    """Número no jeito brasileiro: 23,6."""
    return f"{valor:.{casas}f}".replace(".", ",")


def html(texto):
    st.markdown(texto, unsafe_allow_html=True)


def negrito(texto):
    """Converte **texto** (markdown) para <b> dentro de blocos HTML."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)


def classe_nota(nota):
    return "otima" if nota >= 85 else "boa" if nota >= 60 else "evitar"


def lista12(tabela, reserva=None):
    """Tabela de 12 meses -> [(temp, umid, chuva)]; meses sem dado usam a `reserva`."""
    saida = []
    for i in range(12):
        r = tabela.iloc[i]
        if reserva is not None and pd.isna(r[COLS[0]]):
            r = reserva.iloc[i]
        saida.append((float(r[COLS[0]]), float(r[COLS[1]]), float(r[COLS[2]])))
    return saida


def cabecalho(subtitulo, chips, aviso=""):
    """Faixa verde do topo (+ aviso do El Niño logo abaixo)."""
    return ("<div class='hero'><div>"
            "<div class='rotulo'>Recomendação de plantio</div>"
            f"<h1>{escape(st.session_state.nome_local)}</h1><p>{subtitulo}</p>"
            "</div><div class='chips'>" + "".join(f"<span class='chip'>{escape(c)}</span>" for c in chips)
            + "</div></div>" + aviso)


# ======================= Barra lateral: local e período =======================
with st.sidebar:
    html("<div class='marca'><div class='marca-icone'>🌱</div><div>"
         "<div class='marca-nome'>Painel do Agricultor</div>"
         "<div class='marca-sub'>Clima, solo e zoneamento para o plantio</div></div></div>")
    st.divider()
    html("<div class='secao'>Local</div>")
    with st.form("busca", border=False):
        cidade = st.text_input("Procurar cidade", placeholder="Ex.: Rio Verde, GO",
                               label_visibility="collapsed")
        if st.form_submit_button(":material/search: Procurar", width="stretch") and cidade.strip():
            try:
                achado = procurar_cidade(cidade.strip())
            except Exception:
                achado = False
                st.warning("Busca indisponível agora. Clique no mapa para escolher o local.")
            if achado:
                mudar_local(achado[0], achado[1], achado[2].split(",")[0])
                st.rerun()
            elif achado is None:
                st.warning("Cidade não encontrada. Tente escrever de outro jeito ou clique no mapa.")

    gps = GPS(key="gps", on_posicao_change=lambda: None, on_erro_change=lambda: None)
    if gps.posicao:
        p = gps.posicao
        mudar_local(p["lat"], p["lon"], f"Ponto {p['lat']:.2f}, {p['lon']:.2f}")
        st.session_state.posicao_gps = (p["lat"], p["lon"], p["precisao"])
        st.session_state.modo = MODOS[1]  # já abre o mapa no satélite, pronto para desenhar a área
        st.rerun()
    elif gps.erro:
        st.warning(ERROS_GPS.get(gps.erro, ERROS_GPS["indisponivel"]))

    marca_gps = st.session_state.get("posicao_gps")
    if marca_gps and tuple(marca_gps[:2]) == tuple(st.session_state.ponto):
        if marca_gps[2] > 500:
            st.caption(f":material/my_location: Posição aproximada (~{descrever_precisao(marca_gps[2])}). "
                       "No computador ela vem da internet; confira o ponto no mapa.")
        else:
            st.caption(f":material/my_location: Você está aqui (precisão de ~{descrever_precisao(marca_gps[2])}). "
                       "Desenhe a área no mapa.")
    else:
        st.caption("Ou clique no mapa para marcar o local.")

    salvas = propriedades.carregar()
    if salvas:
        st.selectbox("Minhas propriedades", [""] + list(salvas), key="abrir", on_change=abrir_salva,
                     format_func=lambda x: x or "Abrir uma propriedade salva…", label_visibility="collapsed")

    html("<div class='secao' style='margin-top:14px'>Período</div>")
    if "mes" not in st.session_state:
        st.session_state.mes = pd.Timestamp.today().month - 1
    mes = st.selectbox("Mês do plantio", range(12), format_func=lambda i: NOMES_MESES[i], key="mes")

lat, lon = round(st.session_state.ponto[0], 2), round(st.session_state.ponto[1], 2)

# o cabeçalho aparece já no começo; é completado quando os dados chegam
topo = st.empty()
topo.markdown(cabecalho("Buscando clima, solo e zoneamento deste local...", [f"📅 {NOMES_MESES[mes]}"]),
              unsafe_allow_html=True)

# ======================= Dados =======================
try:
    with st.spinner("Consultando El Niño / La Niña na NOAA..."):
        oni = carregar_oni()
    fase_hoje, texto_hoje = situacao_atual(oni)
except Exception:
    oni, fase_hoje, texto_hoje = None, NEUTRO, None

historico = None
if oni is not None:
    try:
        with st.spinner("Buscando o histórico da NASA (desde 1981)..."):
            historico = historico_ponto(lat, lon)
    except Exception:
        historico = None
try:
    with st.spinner("Buscando a previsão dos próximos meses (ECMWF)..."):
        previsao = previsao_sazonal(lat, lon)
    if previsao.empty:
        previsao = None
except Exception:
    previsao = None

with st.sidebar:
    opcoes = ([PREVISAO] if previsao is not None else []) + [NORMAL]
    if historico is not None:
        opcoes += [EL_NINO, LA_NINA]
    if st.session_state.get("tipo_ano") not in opcoes:
        st.session_state.tipo_ano = opcoes[0] if previsao is not None else (
            fase_hoje if fase_hoje in opcoes else NORMAL)
    modo_ano = st.radio("Tipo de ano", opcoes, format_func=ROTULOS_ANO.get, key="tipo_ano",
                        help="Previsão: modelo europeu ECMWF para os próximos ~6 meses. El Niño / La Niña: "
                             "média dos anos com essa fase desde 1981 (NOAA + NASA).")

if historico is not None:
    normal, _ = clima_na_fase(historico, oni, None)
else:
    try:
        with st.spinner("Buscando dados da NASA..."):
            normal = clima_ponto(lat, lon)
    except Exception:
        st.error("Não foi possível falar com a NASA agora. Tente de novo em alguns minutos.")
        st.stop()

anos, meses_prev = [0] * 12, []
if modo_ano == PREVISAO:
    clima, meses_prev = aplicar_previsao(normal, previsao)
elif modo_ano in (EL_NINO, LA_NINA):
    clima, anos = clima_na_fase(historico, oni, modo_ano)
else:
    clima = normal
normal12 = lista12(normal)
clima12 = lista12(clima, normal)
comparando = (modo_ano == PREVISAO and mes in meses_prev) or (modo_ano in (EL_NINO, LA_NINA) and anos[mes] > 0)
if modo_ano == PREVISAO:
    tipo_ano_txt = "previsão ECMWF" if mes in meses_prev else "ano normal (fora da previsão)"
elif modo_ano in (EL_NINO, LA_NINA):
    tipo_ano_txt = f"anos de {modo_ano}"
else:
    tipo_ano_txt = "ano normal"

temp, umid, chuva = clima12[mes]
d_temp, d_umid = temp - normal12[mes][0], umid - normal12[mes][1]
fator_chuva = chuva / normal12[mes][2] if normal12[mes][2] > 0 else 1.0
geada = chance_geada(historico)

# ---------- Solo (SoilGrids) + água no solo (NASA) ----------
falhas_solo = st.session_state.setdefault("solo_falhou", set())  # não insiste a cada clique
dados_solo = st.session_state.get("analise_solo")  # análise digitada vale mais que o mapa
if dados_solo is None and (lat, lon) not in falhas_solo:
    try:
        with st.spinner("Buscando o tipo de solo (SoilGrids)..."):
            dados_solo = solos.solo_ponto(lat, lon)
    except Exception:
        falhas_solo.add((lat, lon))
try:
    agua = solos.agua_ponto(lat, lon)
except Exception:
    agua = None
tipo_solo = dados_solo["textura"] if dados_solo else "Médio"
guardadas = ([solos.agua_guardada(u, tipo_solo) for u in agua["umidade_solo"]]
             if agua is not None else [0] * 12)
guardada = guardadas[mes]
falta = solos.falta_agua(chuva, agua["et0"][mes], guardada) if agua is not None else None

# ---------- Município + ZARC ----------
try:
    geocodigo, nome_mun, uf = zarc.municipio_do_ponto(lat, lon)
except Exception:
    geocodigo, nome_mun, uf = None, None, None

tabela_zarc = zarc.carregar()
if tabela_zarc is not None and geocodigo:
    oficial = tabela_zarc.loc[tabela_zarc["geocodigo"] == geocodigo, ["municipio", "UF"]].head(1)
    if not oficial.empty:  # nome oficial do município (o OpenStreetMap às vezes dá o bairro/região)
        nome_mun, uf = oficial.iloc[0]
if nome_mun and st.session_state.nome_local.startswith("Ponto"):
    st.session_state.nome_local = f"{nome_mun} - {uf}"
manejo = st.session_state.get("zarc_manejo", "Sequeiro")
# o ZARC já abre com o solo encontrado (refaz só quando muda o local ou o solo encontrado/digitado)
textura_achada = dados_solo["textura"] if dados_solo else "Não sei"
if st.session_state.get("solo_auto_para") != (lat, lon, textura_achada):
    st.session_state.zarc_solo = textura_achada
    st.session_state.solo_auto_para = (lat, lon, textura_achada)
solo = st.session_state.get("zarc_solo", "Não sei")
riscos = (zarc.riscos_municipio(tabela_zarc, geocodigo, manejo, solo)
          if tabela_zarc is not None and geocodigo else {})


def risco_zarc_painel(cultura, mes_):
    """Melhor risco do ZARC no mês para uma cultura do painel (None se não há dado)."""
    nomes = [x for x in zarc.EQUIVALENTES.get(cultura, []) if x in riscos]
    if not nomes:
        return None
    return min((zarc.risco_no_mes(riscos[x], mes_) or 99) for x in nomes) % 99


def rendimento_ibge(cultura):
    """(ano, kg/ha) mais recente do IBGE no município, ou None."""
    try:
        serie = ibge.serie_cultura(geocodigo, CULTURAS[cultura]["ibge"])
    except Exception:
        return None
    if serie is None:
        return None
    ultima = serie.iloc[-1]
    return int(ultima["ano"]), float(ultima["rendimento"])


# ---------- Recomendação ----------
lista_ranking = ranking(mes, clima12, dados_solo, guardadas, geada)
if geocodigo:
    with st.spinner("Buscando a produtividade do município (IBGE)..."):
        ibge_top = {nome: rendimento_ibge(nome) for nome, _, _ in lista_ranking[:5]}
else:
    ibge_top = {}

# ======================= Cabeçalho =======================
chips = [f"📅 {NOMES_MESES[mes]}", f"🌊 {tipo_ano_txt[0].upper() + tipo_ano_txt[1:]}"]
if dados_solo:
    chips.append(f"🟫 Solo {dados_solo['textura'].lower()}")
if geada and max(geada) >= 0.05:
    m_geada = max(range(12), key=lambda i: geada[i])
    chips.append(f"❄️ Geada em {NOMES_MESES[m_geada][:3].lower()} ({geada[m_geada]:.0%} dos anos)")
if st.session_state.propriedade:
    chips.append(f"🏡 {formatar_area(area_m2(st.session_state.propriedade)).split(' (')[0]}")

aviso = ""
if texto_hoje:
    if fase_hoje == NEUTRO:
        aviso = f"<div class='aviso neutro'>{negrito(texto_hoje)}</div>"
    elif previsao is not None:
        aviso = (f"<div class='aviso alerta'>{negrito(texto_hoje)} O painel abre com a <b>previsão do modelo "
                 "europeu (ECMWF)</b>, que já leva isso em conta. Você pode trocar em <b>Tipo de ano</b>.</div>")
    else:
        aviso = (f"<div class='aviso alerta'>{negrito(texto_hoje)} Veja como o clima muda escolhendo "
                 f"<b>{fase_hoje}</b> em <b>Tipo de ano</b>, na barra lateral.</div>")
topo.markdown(cabecalho(f"O que plantar em {NOMES_MESES[mes].lower()}, com base no clima, no solo e no "
                        "zoneamento oficial.", chips, aviso), unsafe_allow_html=True)

# ======================= Indicadores =======================
with st.container(key="kpis"):
    k = st.columns(6)
    k[0].metric(":material/device_thermostat: Temperatura", f"{br(temp)} °C",
                f"{d_temp:+.1f} °C".replace(".", ",") if comparando else None, delta_color="off", border=True,
                height="stretch", chart_data=[x[0] for x in clima12])
    k[1].metric(":material/humidity_percentage: Umidade", f"{br(umid)} %",
                f"{d_umid:+.1f} pts".replace(".", ",") if comparando else None, delta_color="off", border=True,
                height="stretch", chart_data=[x[1] for x in clima12])
    k[2].metric(":material/rainy: Chuva", f"{chuva:.0f} mm",
                f"{(fator_chuva - 1) * 100:+.0f}%" if comparando else None, delta_color="off", border=True,
                height="stretch", chart_data=[x[2] for x in clima12], chart_type="bar")
    neutro = {"delta_color": "off", "delta_arrow": "off", "border": True, "height": "stretch"}
    if dados_solo:
        k[3].metric(":material/landscape: Solo", dados_solo["textura"], f"{dados_solo['argila']}% de argila",
                    **neutro)
        k[4].metric(":material/science: pH do solo", br(dados_solo["ph"]), solos.descrever_ph(dados_solo["ph"]),
                    **neutro)
    else:
        k[3].metric(":material/landscape: Solo", "—", "sem dado", **neutro)
        k[4].metric(":material/science: pH do solo", "—", "sem dado", **neutro)
    if falta is not None:
        k[5].metric(":material/water_drop: Falta d'água", f"{falta} mm" if falta else "Não falta",
                    f"solo: {guardada} mm", **neutro)
    else:
        k[5].metric(":material/water_drop: Falta d'água", "—", **neutro)

nota_kpi = "Mini-gráficos: os 12 meses do ano. Falta d'água = evaporação − chuva − água guardada no solo."
if modo_ano == PREVISAO:
    if mes in meses_prev:
        nota_kpi = (f"📡 Previsão do modelo europeu ECMWF para {NOMES_MESES[mes].lower()}, comparada com um ano "
                    "normal. " + nota_kpi)
    else:
        nota_kpi = (f"📡 A previsão cobre de {NOMES_MESES[meses_prev[0]].lower()} a "
                    f"{NOMES_MESES[meses_prev[-1]].lower()}; para {NOMES_MESES[mes].lower()} usamos o ano normal. "
                    + nota_kpi)
elif comparando:
    nota_kpi = (f"{ICONES[modo_ano]} Valores de {NOMES_MESES[mes].lower()} em anos de **{modo_ano}** "
                f"(média de {anos[mes]} anos), comparados com um ano normal. " + nota_kpi)
st.caption(nota_kpi)

# ======================= Mapa + Recomendações =======================
col_mapa, col_info = st.columns([3, 2], gap="medium")

with col_mapa:
    with st.container(border=True):
        html("<div class='secao'>Mapa da região</div>")
        modo = st.segmented_control("O que fazer no mapa", MODOS, default=MODOS[0], key="modo", required=True,
                                    label_visibility="collapsed")
        t2, t3 = st.columns(2)
        with t2:
            camada = st.selectbox("Cores do mapa", CAMADAS, key="camada", label_visibility="collapsed")
        with t3:
            opcoes_mapa = list(zarc.EQUIVALENTES) if camada == CAMADAS[2] else list(CULTURAS)
            if st.session_state.get("cultura_mapa") not in opcoes_mapa:
                st.session_state.cultura_mapa = lista_ranking[0][0] if lista_ranking[0][0] in opcoes_mapa \
                    else opcoes_mapa[0]
            cultura_mapa = st.selectbox("Cultura do mapa", opcoes_mapa, key="cultura_mapa",
                                        format_func=lambda c: f"{CULTURAS[c]['emoji']} {c}",
                                        label_visibility="collapsed", disabled=camada == CAMADAS[0])

        if modo == MODOS[1]:
            st.info("Use os botões ⬟ (forma livre) ou ⬛ (retângulo) no canto esquerdo do mapa. "
                    "Clique nos cantos da propriedade e, para fechar, clique de novo no primeiro ponto.",
                    icon=":material/draw:")
        elif modo == MODOS[2]:
            with st.form("medidas", border=True):
                unidade = st.radio("Medidas em", ["Metros", "Hectares"], horizontal=True)
                u1, u2, u3 = st.columns(3)
                largura = u1.number_input("Largura (m)", min_value=1.0, value=500.0, step=10.0)
                comprimento = u2.number_input("Comprimento (m)", min_value=1.0, value=500.0, step=10.0)
                hectares = u3.number_input("Ou área total (ha)", min_value=0.01, value=25.0, step=1.0)
                st.caption("Em **metros** usamos largura × comprimento. Em **hectares** desenhamos um "
                           "quadrado com essa área, centrado no ponto marcado.")
                if st.form_submit_button(":material/crop_square: Colocar no mapa"):
                    if unidade == "Hectares":
                        largura = comprimento = math.sqrt(hectares * 10_000)
                    st.session_state.propriedade = retangulo(*st.session_state.ponto, largura, comprimento)
                    st.rerun()

        prop = st.session_state.propriedade
        usar_satelite = modo != MODOS[0] or prop
        zoom = 15 if usar_satelite else (6 if camada == CAMADAS[2] else 7)
        mapa = folium.Map(location=list(st.session_state.ponto), zoom_start=zoom, tiles=None, control_scale=True)
        folium.TileLayer("OpenStreetMap", name="Mapa", show=not usar_satelite).add_to(mapa)
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri", name="Satélite", show=bool(usar_satelite)).add_to(mapa)

        legenda = ""
        if camada == CAMADAS[1]:
            try:
                with st.spinner("Buscando dados da região na NASA (pode levar alguns segundos)..."):
                    regiao = clima_regiao(lat, lon)
                # aplica à região a mesma diferença do tipo de ano vista no ponto, mês a mês
                ajuste = [(clima12[i][0] - normal12[i][0], clima12[i][1] - normal12[i][1],
                           clima12[i][2] / normal12[i][2] if normal12[i][2] > 0 else 1.0) for i in range(12)]
                camada_fg = folium.FeatureGroup(name=f"Aptidão: {cultura_mapa}")
                for (la, lo), grupo in regiao.groupby(["lat", "lon"]):
                    g = grupo.sort_values("mes")
                    clima_celula = [(r.temp + ajuste[r.mes][0], r.umid + ajuste[r.mes][1], r.chuva * ajuste[r.mes][2])
                                    for r in g.itertuples()]
                    if len(clima_celula) != 12:
                        continue
                    nota, _ = avaliar_cultura(cultura_mapa, mes, clima_celula)
                    folium.Rectangle(
                        bounds=[[la - 0.25, lo - 0.3125], [la + 0.25, lo + 0.3125]],
                        color=None, weight=0, fill=True, fill_color=cor(nota), fill_opacity=0.45,
                        tooltip=f"{cultura_mapa}: {rotulo(nota)} ({nota}%)",
                    ).add_to(camada_fg)
                camada_fg.add_to(mapa)
                legenda = ("<span><i style='background:#2e9e44'></i>Ótima</span>"
                           "<span><i style='background:#f2c230'></i>Boa</span>"
                           "<span><i style='background:#d64541'></i>Evitar</span>"
                           f"<span>{cultura_mapa} plantado em {NOMES_MESES[mes].lower()} (ciclo todo), "
                           f"{tipo_ano_txt} · só clima</span>")
            except Exception:
                st.warning("Não foi possível carregar os dados da região agora.")
        elif camada == CAMADAS[2]:
            if tabela_zarc is None or not uf:
                st.warning("O mapa do ZARC precisa do arquivo do ZARC e de um local no Brasil.")
            else:
                try:
                    with st.spinner(f"Buscando os municípios de {uf} (IBGE)..."):
                        malha = ibge.malha_estado(uf)
                    rs = zarc.riscos_estado(tabela_zarc, uf, cultura_mapa, manejo, solo, mes)
                    for f in malha["features"]:
                        nome_f, risco_f = rs.get(f["properties"]["codarea"], ("", 0))
                        f["properties"].update(nome=nome_f, risco=risco_f, texto=zarc.rotulo_risco(risco_f))
                    folium.GeoJson(
                        malha, name=f"ZARC: {cultura_mapa}",
                        style_function=lambda f: {"fillColor": zarc.cor_risco(f["properties"]["risco"]),
                                                  "color": "#ffffff", "weight": 0.6,
                                                  "fillOpacity": 0.6 if f["properties"]["risco"] else 0.25},
                        highlight_function=lambda f: {"weight": 2, "color": "#1F2A1F"},
                        tooltip=folium.GeoJsonTooltip(fields=["nome", "texto"], aliases=["Município", "ZARC"]),
                    ).add_to(mapa)
                    legenda = ("<span><i style='background:#2e9e44'></i>Risco 20%</span>"
                               "<span><i style='background:#f2c230'></i>30%</span>"
                               "<span><i style='background:#e8833a'></i>40%</span>"
                               "<span><i style='background:#d64541;opacity:.45'></i>Não indicado</span>"
                               f"<span>{cultura_mapa} em {NOMES_MESES[mes].lower()} · {MANEJOS[manejo].lower()} · "
                               f"solo {solo.lower()}</span>")
                except Exception:
                    st.warning("Não foi possível carregar os municípios do IBGE agora.")

        if prop:
            folium.Polygon(prop, color="#FFD400", weight=3, fill=True, fill_opacity=0.15,
                           tooltip=f"Sua propriedade: {formatar_area(area_m2(prop))}").add_to(mapa)
            mapa.fit_bounds([[min(p[0] for p in prop), min(p[1] for p in prop)],
                             [max(p[0] for p in prop), max(p[1] for p in prop)]], max_zoom=17)
        else:
            folium.Marker([lat, lon], tooltip="Sua plantação",
                          icon=folium.Icon(color="green", icon="leaf")).add_to(mapa)
        if marca_gps and tuple(marca_gps[:2]) == tuple(st.session_state.ponto) and marca_gps[2] <= 5000:
            folium.Circle(marca_gps[:2], radius=marca_gps[2], color="#1A73E8", weight=1, fill=True,
                          fill_opacity=0.12, tooltip="Margem de erro do GPS").add_to(mapa)
            folium.CircleMarker(marca_gps[:2], radius=7, color="#fff", weight=2, fill=True, fill_color="#1A73E8",
                                fill_opacity=1, tooltip="Você está aqui").add_to(mapa)

        if modo == MODOS[1]:
            Draw(draw_options={"polyline": False, "circle": False, "marker": False, "circlemarker": False,
                               "polygon": {"showArea": True, "metric": True}, "rectangle": {"showArea": True}},
                 edit_options={"edit": False, "remove": False}).add_to(mapa)
        folium.LayerControl().add_to(mapa)

        # no modo desenho, os cliques servem para desenhar (não mudam o local)
        retorno = st_folium(mapa, height=500, use_container_width=True, key=f"mapa_{MODOS.index(modo)}",
                            returned_objects=["all_drawings"] if modo == MODOS[1] else ["last_clicked"])

        if modo == MODOS[1] and retorno and retorno.get("all_drawings"):
            pontos = de_geojson(retorno["all_drawings"][-1])
            if pontos and pontos != st.session_state.propriedade:
                st.session_state.propriedade = pontos
                st.session_state.ponto = centro(pontos)
                st.rerun()
        elif modo == MODOS[0] and retorno and retorno.get("last_clicked"):
            novo = (retorno["last_clicked"]["lat"], retorno["last_clicked"]["lng"])
            if (round(novo[0], 2), round(novo[1], 2)) != (lat, lon):
                mudar_local(*novo, f"Ponto {novo[0]:.2f}, {novo[1]:.2f}")
                st.rerun()

        if legenda:
            html(f"<div class='legenda'>{legenda}</div>")

        if prop:
            p1, p2 = st.columns([4, 1])
            perimetro = f"{perimetro_m(prop):,.0f}".replace(",", ".")
            p1.success(f"**Sua propriedade:** {formatar_area(area_m2(prop))} · perímetro {perimetro} m",
                       icon=":material/home:")
            if p2.button(":material/delete: Apagar", width="stretch"):
                st.session_state.propriedade = None
                st.rerun()

indicadas = []
with col_info:
    with st.container(border=True):
        html("<div class='secao'>Recomendações</div>")
        aba_nasa, aba_zarc = st.tabs([":material/partly_cloudy_day: Clima e solo",
                                      ":material/verified: Zoneamento oficial (ZARC)"])

        with aba_nasa:
            html(f"<div class='subtitulo'>Melhores culturas para plantar em {NOMES_MESES[mes].lower()}</div>")
            cards = []
            for nome, nota, motivos in lista_ranking[:5]:
                tags = []
                oficial = risco_zarc_painel(nome, mes)
                if oficial is not None:
                    tags.append("ZARC: " + RISCO_TEXTO.get(oficial, "não indicado neste mês"))
                if ibge_top.get(nome):
                    ano_i, kg = ibge_top[nome]
                    tags.append(f"IBGE {ano_i}: {ibge.formatar_rendimento(kg, nome in GRAOS)} no município")
                if comparando:
                    nota_normal, _ = avaliar_cultura(nome, mes, normal12, dados_solo, guardadas, geada)
                    if abs(nota - nota_normal) >= 10:
                        tags.append(f"{'▲' if nota > nota_normal else '▼'} ano normal: {nota_normal}%")
                classe = classe_nota(nota)
                cards.append(
                    "<div class='cultura'><div class='cultura-topo'>"
                    f"<span class='cultura-nome'>{CULTURAS[nome]['emoji']} {nome}</span>"
                    f"<span class='selo {classe}'>{rotulo(nota)[2:]} · {nota}%</span></div>"
                    f"<div class='barra'><div style='width:{nota}%;background:{cor(nota)}'></div></div>"
                    f"<div class='cultura-ciclo'>{descrever_ciclo(nome, mes)}</div>"
                    f"<div class='cultura-info'>{escape('; '.join(motivos)).capitalize()}</div>"
                    + ("<div class='tags'>" + "".join(f"<span class='tag'>{escape(t)}</span>" for t in tags)
                       + "</div>" if tags else "") + "</div>")
            html("".join(cards))

            with st.expander(f"Ver todas as {len(CULTURAS)} culturas"):
                st.dataframe(
                    pd.DataFrame([{"Cultura": f"{CULTURAS[c]['emoji']} {c}", "Nota": s, "Situação": rotulo(s),
                                   "Ciclo": descrever_ciclo(c, mes), "Por quê": "; ".join(ms)}
                                  for c, s, ms in lista_ranking]),
                    hide_index=True, width="stretch",
                    column_config={"Nota": st.column_config.ProgressColumn("Nota", format="%d%%",
                                                                           min_value=0, max_value=100)},
                )
            st.caption("A nota olha o **ciclo inteiro** (o mês do plantio vale o dobro), a água guardada no solo "
                       "que vai sendo gasta, o risco de geada e o solo. Com algo fora do ideal a cultura não "
                       "passa de *Boa*; com problema sério, vira *Evitar*.")
            if not dados_solo:
                st.caption("Sem dado de solo para este ponto: a nota usa só o clima e a água. "
                           "Informe a análise de solo na aba **Solo, água e geada**, abaixo.")

        with aba_zarc:
            if tabela_zarc is None:
                st.info("Os dados do ZARC ainda não foram preparados. Rode uma vez no terminal: "
                        "`python preparar_zarc.py`")
            elif not geocodigo:
                st.info("Não conseguimos identificar o município deste ponto. Tente clicar em outro lugar.")
            else:
                z1, z2 = st.columns(2)
                z1.selectbox("Água", list(MANEJOS), format_func=MANEJOS.get, key="zarc_manejo")
                z2.selectbox("Tipo de solo", zarc.SOLOS, key="zarc_solo")
                if not riscos:
                    st.warning("O ZARC não tem indicações para este município com essas opções.")
                else:
                    indicadas = sorted(
                        ((c, zarc.risco_no_mes(r, mes), r) for c, r in riscos.items() if zarc.risco_no_mes(r, mes)),
                        key=lambda x: (x[1], x[0]))
                    html(f"<div class='subtitulo'>Indicadas para plantar em {NOMES_MESES[mes].lower()}</div>")
                    if not indicadas:
                        st.warning(f"Nenhuma cultura tem plantio indicado em {NOMES_MESES[mes].lower()} aqui.")
                    else:
                        st.dataframe(pd.DataFrame([{
                            "Cultura": c, "Risco de perda": zarc.rotulo_risco(rk),
                            f"Datas em {NOMES_MESES[mes].lower()}": zarc.periodos(r, mes),
                            "Janela no ano todo": zarc.periodos(r)} for c, rk, r in indicadas]),
                            hide_index=True, width="stretch", height=min(400, 38 + 35 * len(indicadas)))
                    safras = ", ".join(sorted(tabela_zarc.loc[tabela_zarc["geocodigo"] == geocodigo,
                                                              "safra"].unique(), reverse=True))
                    st.caption(f"Fonte: ZARC – MAPA/Embrapa ({nome_mun}; portarias {safras}). "
                               "**Risco** = chance de perder a lavoura por causa do clima. Plantar dentro da "
                               "janela do ZARC é exigido para o seguro rural (Proagro) e o crédito. Para ver a "
                               "região, escolha *Zoneamento oficial (ZARC)* nas cores do mapa.")

# ======================= Barra lateral: salvar, compartilhar, relatório =======================
base_url = (st.context.url or "").split("?")[0]
parametros = {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}", "mes": str(mes + 1), "nome": st.session_state.nome_local}
if dict(st.query_params) != parametros:
    st.query_params.from_dict(parametros)
link = base_url + "?" + "&".join(f"{k_}={v}" for k_, v in
                                 {**parametros, "nome": st.session_state.nome_local.replace(" ", "+")}.items())

dados_pdf = {
    "local": st.session_state.nome_local, "mes": NOMES_MESES[mes].lower(), "tipo_ano": tipo_ano_txt,
    "coordenadas": f"{br(lat, 2)}, {br(lon, 2)}",
    "area": formatar_area(area_m2(st.session_state.propriedade)) if st.session_state.propriedade else None,
    "enso": re.sub(r"\*\*", "", texto_hoje) if texto_hoje else None,
    "indicadores": [("Temperatura", f"{br(temp)} °C"), ("Umidade do ar", f"{br(umid)} %"),
                    ("Chuva no mês", f"{chuva:.0f} mm"),
                    ("Solo", f"{dados_solo['textura']} ({dados_solo['argila']}% argila)" if dados_solo else "sem dado"),
                    ("pH do solo", f"{br(dados_solo['ph'])} ({solos.descrever_ph(dados_solo['ph'])})"
                     if dados_solo else "sem dado"),
                    ("Falta d'água", ("Não falta" if not falta else f"{falta} mm") if falta is not None else "—")],
    "avisos_solo_agua": ([f"Geada: em {NOMES_MESES[m_geada].lower()}, a mínima ficou abaixo de 2 °C em "
                          f"{geada[m_geada]:.0%} dos anos."] if geada and max(geada) >= 0.05 else [])
                        + (["Solo ácido: a maioria das culturas precisa de calagem (calcário)."]
                           if dados_solo and dados_solo["ph"] < 5.5 else []),
    "culturas": [(n, s, rotulo(s)[2:], "; ".join(ms),
                  ("ZARC: " + RISCO_TEXTO.get(risco_zarc_painel(n, mes), "não indicado"))
                  if risco_zarc_painel(n, mes) is not None else "") for n, s, ms in lista_ranking[:10]],
    "zarc": [(c, zarc.rotulo_risco(rk)[2:], zarc.periodos(r, mes)) for c, rk, r in indicadas[:20]],
    "zarc_titulo": f"{MANEJOS[manejo].lower()}, solo {solo.lower()}", "cor": cor,
}

with st.sidebar:
    html("<div class='secao' style='margin-top:14px'>Ações</div>")
    st.download_button(":material/picture_as_pdf: Baixar relatório (PDF)", data=gerar_relatorio(dados_pdf),
                       file_name=f"recomendacao_{re.sub(r'[^A-Za-z0-9]+', '_', st.session_state.nome_local)}_"
                                 f"{NOMES_MESES[mes].lower()}.pdf",
                       mime="application/pdf", width="stretch", on_click="ignore", type="primary")
    a1, a2 = st.columns(2)
    with a1.popover(":material/bookmark_add: Salvar", width="stretch"):
        nome_salvar = st.text_input("Nome da propriedade", value=st.session_state.nome_local)
        if st.button("Salvar", type="primary", width="stretch") and nome_salvar.strip():
            propriedades.salvar(nome_salvar.strip(), st.session_state.ponto, st.session_state.nome_local,
                                st.session_state.propriedade, st.session_state.get("analise_solo"))
            st.toast(f"Propriedade “{nome_salvar.strip()}” salva neste computador.", icon=":material/check:")
            st.rerun()
        if salvas:
            st.divider()
            excluir = st.selectbox("Excluir uma salva", list(salvas))
            if st.button(":material/delete: Excluir", width="stretch"):
                propriedades.excluir(excluir)
                st.rerun()
    with a2.popover(":material/share: Link", width="stretch"):
        st.caption("Copie o link: ele abre o painel neste local e mês.")
        st.code(link, language=None, wrap_lines=True)
    st.caption(f"Coordenadas: {br(lat, 2)}, {br(lon, 2)}")
    st.divider()
    html("<div class='secao'>Fontes de dados</div>")
    st.caption("NASA POWER · ECMWF (Open-Meteo) · NOAA · ISRIC SoilGrids · ZARC – MAPA/Embrapa · IBGE · "
               "MODIS (NASA) · OpenStreetMap")

# ======================= Abas de baixo =======================
st.write("")
nomes_abas = [":material/calendar_month: Calendário de plantio", ":material/monitoring: Clima ao longo do ano",
              ":material/landscape: Solo, água e geada", ":material/agriculture: Produção no município",
              ":material/satellite_alt: Satélite (NDVI)", ":material/waves: Previsão e El Niño"]
abas = st.tabs(nomes_abas)


def calendario(cores, textos):
    """12 caixas, uma por mês."""
    html("<div class='calendario'>" + "".join(
        f"<div class='mes' style='border-color:{cores[i]};background:{cores[i]}12'>"
        f"<div class='mes-nome'>{NOMES_MESES[i][:3]}</div><div class='mes-valor'>{textos[i]}</div></div>"
        for i in range(12)) + "</div>")


ROTULOS_MES = [f"{i + 1:02d} {x[:3]}" for i, x in enumerate(NOMES_MESES)]  # mantém jan→dez

with abas[0]:
    escolhida = st.selectbox("Cultura", list(CULTURAS), key="cal",
                             format_func=lambda c: f"{CULTURAS[c]['emoji']} {c}")
    notas = [avaliar_cultura(escolhida, i, clima12, dados_solo, guardadas, geada)[0] for i in range(12)]
    bons = [NOMES_MESES[i] for i, x in enumerate(notas) if x >= 85]
    html(f"<div class='secao' style='margin-top:10px'>Pelo clima e solo ({tipo_ano_txt}) · nota de plantar em "
         "cada mês, olhando o ciclo inteiro</div>")
    if bons:
        st.success(f"Melhores meses para plantar **{escolhida}** aqui: " + ", ".join(bons),
                   icon=":material/check_circle:")
    else:
        melhor = max(range(12), key=lambda i: notas[i])
        _, motivos_melhor = avaliar_cultura(escolhida, melhor, clima12, dados_solo, guardadas, geada)
        st.info(f"Nenhum mês é ideal para **{escolhida}** aqui. O melhor é **{NOMES_MESES[melhor]}** "
                f"({'; '.join(motivos_melhor)}).")
    calendario([cor(x) for x in notas], [f"{rotulo(x)[2:]}<small>{x}%</small>" for x in notas])

    oficiais = [risco_zarc_painel(escolhida, i) for i in range(12)]
    if oficiais[0] is not None:
        html(f"<div class='secao'>Zoneamento oficial (ZARC · {MANEJOS[manejo].lower()} · solo {solo.lower()})</div>")
        nomes_z = [x for x in zarc.EQUIVALENTES[escolhida] if x in riscos]
        st.caption("Janela de plantio: " + " · ".join(f"**{x}**: {zarc.periodos(riscos[x])}" for x in nomes_z))
        calendario([zarc.cor_risco(x) for x in oficiais],
                   [(f"{RISCO_TEXTO[x].split()[1].capitalize()}<small>{x}% de risco</small>" if x
                     else "—<small>não indicado</small>") for x in oficiais])
    elif tabela_zarc is not None and geocodigo:
        st.caption(f"O ZARC não tem {escolhida.lower()} zoneado para este município com essas opções.")

with abas[1]:
    ordem = pd.DataFrame(clima12, columns=COLS, index=ROTULOS_MES)
    g1, g2, g3 = st.columns(3)
    with g1.container(border=True):
        html("<div class='secao'>Temperatura (°C)</div>")
        st.line_chart(ordem[COLS[0]], height=220, color=LARANJA)
    with g2.container(border=True):
        html("<div class='secao'>Umidade do ar (%)</div>")
        st.line_chart(ordem[COLS[1]], height=220, color=VERDE)
    with g3.container(border=True):
        html("<div class='secao'>Chuva (mm)</div>")
        st.bar_chart(ordem[COLS[2]], height=220, color=AZUL)
    st.caption(f"Valores de {tipo_ano_txt}. Fonte: NASA POWER" + (" + ECMWF." if modo_ano == PREVISAO else "."))

with abas[2]:
    s1, s2 = st.columns([3, 2], gap="medium")
    with s1:
        if dados_solo:
            d = dados_solo
            linhas_solo = [f"**Fonte:** {d['fonte']}", f"**Argila:** {d['argila']}% → solo {d['textura'].lower()}"]
            if d.get("areia") is not None:
                linhas_solo[-1] += f" · {d['areia']}% areia · {d['silte']}% silte (0 a 30 cm)"
            if d.get("materia_organica"):
                linhas_solo.append(f"**Matéria orgânica:** {br(d['materia_organica'])}%")
            linhas_solo.append(f"**pH:** {br(d['ph'])} ({solos.descrever_ph(d['ph'])})")
            st.markdown("  \n".join(linhas_solo))
            if d["ph"] < 5.5:
                st.info("Solo ácido: a maioria das culturas precisa de **calagem** (calcário). "
                        "Faça uma análise de solo para saber a dose certa.", icon=":material/science:")
        else:
            st.info("Sem dado de solo para este ponto agora (áreas urbanas, água ou o serviço do SoilGrids "
                    "fora do ar). Você pode informar a análise de solo ao lado.", icon=":material/info:")
            if (lat, lon) in falhas_solo and not st.session_state.get("analise_solo"):
                if st.button(":material/refresh: Tentar buscar o solo de novo"):
                    falhas_solo.discard((lat, lon))
                    st.rerun()
        if agua is not None:
            st.markdown(f"**Em {NOMES_MESES[mes].lower()}:** a lavoura perde cerca de "
                        f"**{agua['et0'][mes]} mm** por evaporação, chove **{chuva:.0f} mm** e o solo ainda "
                        f"guarda **{guardada} mm** para as raízes "
                        f"(umidade do solo: {agua['umidade_solo'][mes] * 100:.0f}%).")
            if falta:
                st.warning(f"Faltam cerca de **{falta} mm**: planeje irrigação ou plante em outro mês.",
                           icon=":material/water_drop:")
            else:
                st.success("Chuva + água do solo **dão conta** neste mês.", icon=":material/water_drop:")
            balanco = pd.DataFrame({"Chuva": [x[2] for x in clima12], "Evaporação": agua["et0"].values},
                                   index=ROTULOS_MES)
            html("<div class='secao'>Chuva × evaporação ao longo do ano (mm)</div>")
            st.bar_chart(balanco, stack=False, height=230, color=[AZUL, LARANJA])
        if geada:
            html("<div class='secao'>Chance de geada (% dos anos com mínima ≤ 2 °C, desde 1981)</div>")
            st.bar_chart(pd.Series([g * 100 for g in geada], index=ROTULOS_MES, name="Geada (%)"),
                         height=200, color="#5B8DB8")
            if max(geada) < 0.05:
                st.caption("Praticamente não há geada aqui.")
        st.caption("Fontes: ISRIC SoilGrids (solo, mapa de 250 m) e NASA POWER (umidade do solo, temperatura "
                   "mínima e evaporação pela fórmula de Hargreaves). São estimativas: a análise de solo da "
                   "propriedade é mais precisa.")
    with s2:
        with st.form("analise", border=True):
            html("<div class='subtitulo'>Tenho a análise de solo da minha propriedade</div>")
            f_a1, f_a2 = st.columns(2)
            argila_in = f_a1.number_input("Argila (%)", 0.0, 100.0,
                                          float(dados_solo["argila"]) if dados_solo else 25.0, 1.0)
            ph_in = f_a2.number_input("pH em água", 3.0, 10.0, float(dados_solo["ph"]) if dados_solo else 5.5, 0.1)
            mo_in = st.number_input("Matéria orgânica (%), opcional", 0.0, 20.0, 0.0, 0.1)
            f1, f2 = st.columns(2)
            if f1.form_submit_button(":material/check: Usar minha análise", type="primary", width="stretch"):
                st.session_state.analise_solo = solos.da_analise(argila_in, ph_in, mo_in or None)
                st.rerun()
            if st.session_state.get("analise_solo") and f2.form_submit_button(
                    ":material/undo: Voltar ao mapa", width="stretch"):
                st.session_state.analise_solo = None
                st.rerun()

with abas[3]:
    if not geocodigo:
        st.info("Escolha um local no Brasil para ver a produção do município.", icon=":material/info:")
    else:
        com_ibge = [c for c in CULTURAS if CULTURAS[c]["ibge"]]
        cultura_ibge = st.selectbox("Cultura", com_ibge, key="cultura_ibge",
                                    index=com_ibge.index(lista_ranking[0][0]) if lista_ranking[0][0] in com_ibge else 0,
                                    format_func=lambda c: f"{CULTURAS[c]['emoji']} {c}")
        try:
            with st.spinner("Buscando a Produção Agrícola Municipal (IBGE)..."):
                serie = ibge.serie_cultura(geocodigo, CULTURAS[cultura_ibge]["ibge"])
        except Exception:
            serie = False
        if serie is False:
            st.warning("Não foi possível falar com o IBGE agora. Tente de novo em alguns minutos.")
        elif serie is None:
            st.info(f"O IBGE não registra produção de **{cultura_ibge.lower()}** em {nome_mun} nos últimos 10 anos.",
                    icon=":material/info:")
        else:
            ult = serie.iloc[-1]
            m1, m2, m3 = st.columns(3)
            m1.metric(f"Rendimento em {int(ult['ano'])}", ibge.formatar_rendimento(ult["rendimento"],
                                                                                  cultura_ibge in GRAOS),
                      border=True)
            media = serie["rendimento"].mean()
            m2.metric("Média dos últimos anos", ibge.formatar_rendimento(media, cultura_ibge in GRAOS),
                      f"{(ult['rendimento'] / media - 1) * 100:+.0f}% no último ano", border=True)
            m3.metric(f"Área colhida em {int(ult['ano'])}",
                      f"{ult['area']:,.0f} ha".replace(",", ".") if pd.notna(ult["area"]) else "—", border=True)
            html("<div class='secao'>Rendimento por ano (kg/ha)</div>")
            st.bar_chart(serie.set_index(serie["ano"].astype(str))["rendimento"], height=240, color=VERDE)
            st.caption(f"Fonte: IBGE – Produção Agrícola Municipal ({nome_mun}). Mostra o que os produtores do "
                       "município colheram de fato, em média, em cada ano.")

with abas[4]:
    st.markdown("O **NDVI** mostra o quanto a vegetação está verde e viva, medido por satélite (MODIS, da NASA) "
                "a cada 16 dias. Vai de 0 (solo exposto) a 1 (mata ou lavoura fechada).")
    alvo = centro(st.session_state.propriedade) if st.session_state.propriedade else (lat, lon)
    alvo = (round(alvo[0], 3), round(alvo[1], 3))
    if st.session_state.get("ndvi_para") != alvo:
        st.caption("Ponto analisado: " + ("centro da sua propriedade" if st.session_state.propriedade
                                          else "local marcado no mapa") + ". A busca leva de 1 a 2 minutos (o serviço da NASA é lento).")
        if st.button(":material/satellite_alt: Carregar imagens de satélite (últimos 2 anos)"):
            st.session_state.ndvi_para = alvo
            st.rerun()
    else:
        try:
            with st.spinner("Buscando as imagens do satélite MODIS (pode levar 1 a 2 minutos)..."):
                ndvi = satelite.ndvi_ponto(*alvo)
            atual = ndvi.iloc[-1]
            ano_antes = ndvi[ndvi["data"] <= atual["data"] - pd.Timedelta(days=350)]
            n1, n2, n3 = st.columns(3)
            n1.metric(f"NDVI em {atual['data']:%d/%m/%Y}", br(atual["ndvi"], 2),
                      satelite.descrever_ndvi(atual["ndvi"]), delta_color="off", delta_arrow="off", border=True)
            if not ano_antes.empty:
                antes = ano_antes.iloc[-1]
                n2.metric("Um ano antes", br(antes["ndvi"], 2), f"{atual['ndvi'] - antes['ndvi']:+.2f} agora".replace(
                    ".", ","), border=True)
            n3.metric("Média dos 2 anos", br(ndvi["ndvi"].mean(), 2), border=True)
            st.line_chart(ndvi.set_index("data")["ndvi"], height=260, color=VERDE)
            st.caption("Fonte: NASA MODIS (MOD13Q1/MYD13Q1), pixel de 250 m, via ORNL DAAC. Nuvens podem "
                       "baixar alguns valores. Quedas fortes fora da colheita podem indicar seca, praga ou queimada.")
        except Exception:
            st.warning("O serviço de imagens da NASA não respondeu agora. Tente de novo em alguns minutos.")
            if st.button(":material/refresh: Tentar de novo"):
                satelite.ndvi_ponto.clear()
                st.rerun()

with abas[5]:
    if previsao is not None:
        html("<div class='secao' style='margin-top:6px'>Previsão para os próximos meses (modelo europeu ECMWF)</div>")
        prev_tab, _ = aplicar_previsao(normal, previsao)
        linhas_prev = []
        for r in previsao.itertuples():
            t_n, _, c_n = normal12[r.mes]
            t_p, c_p = prev_tab.iloc[r.mes][COLS[0]], prev_tab.iloc[r.mes][COLS[2]]
            linhas_prev.append({"Mês": f"{NOMES_MESES[r.mes]} {r.ano}",
                                "Temperatura": f"{br(t_p)} °C ({t_p - t_n:+.1f})".replace(".", ",", 1),
                                "Chuva prevista": f"{c_p:.0f} mm",
                                "vs. normal": f"{(c_p / c_n - 1) * 100:+.0f}%" if c_n > 0 else "—",
                                "Tendência": ("🌧️ mais chuva" if c_n and c_p / c_n > 1.15 else
                                              "☀️ menos chuva" if c_n and c_p / c_n < 0.85 else "≈ normal")})
        st.dataframe(pd.DataFrame(linhas_prev), hide_index=True, width="stretch")
        st.caption("Fonte: ECMWF SEAS5 via Open-Meteo (uso não comercial). Previsão sazonal mostra a "
                   "tendência do mês, não o tempo de cada dia.")
    if historico is not None:
        html("<div class='secao' style='margin-top:12px'>Como o clima deste local muda com El Niño e La Niña "
             "(1981 até hoje)</div>")
        tabelas = {"Ano normal": normal}
        for f in (EL_NINO, LA_NINA):
            tabelas[f"{ICONES[f]} {f}"] = clima_na_fase(historico, oni, f)[0]
        linhas = []
        for nome_tipo, tab in tabelas.items():
            x = tab.iloc[mes]
            if pd.isna(x[COLS[0]]):
                continue
            top = ranking(mes, lista12(tab, normal), dados_solo, guardadas, geada)[:3]
            linhas.append({"Tipo de ano": nome_tipo, "Temperatura (°C)": x[COLS[0]],
                           "Umidade (%)": x[COLS[1]], "Chuva (mm)": int(x[COLS[2]]),
                           "Melhores culturas": ", ".join(f"{CULTURAS[c]['emoji']} {c}" for c, _, _ in top)})
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        html("<div class='secao'>Chuva ao longo do ano (mm)</div>")
        comp = pd.DataFrame({k_: v[COLS[2]].values for k_, v in tabelas.items()}, index=ROTULOS_MES)
        st.bar_chart(comp, stack=False, height=260, color=["#8A9A8A", LARANJA, AZUL])
        with st.expander("O que é El Niño e La Niña?"):
            st.markdown("**El Niño** 🔥: o mar do Pacífico fica mais quente que o normal. No Brasil, costuma "
                        "trazer **seca no Norte e Nordeste** e **chuva demais no Sul**.  \n"
                        "**La Niña** ❄️: o mar fica mais frio que o normal. Costuma fazer o contrário: "
                        "**seca no Sul** e **mais chuva no Norte e Nordeste**.  \n"
                        "Fonte do índice: NOAA (índice ONI). Os efeitos variam de um ano para outro, "
                        "então use como alerta, não como certeza.")
    if previsao is None and historico is None:
        st.info("Previsão e histórico indisponíveis agora.", icon=":material/info:")

html("<div class='rodape'><span>Fontes: NASA POWER · ECMWF · NOAA (ONI) · ISRIC SoilGrids · ZARC – MAPA/Embrapa · "
     "IBGE · MODIS · OpenStreetMap</span><span>Orientação geral: consulte também um agrônomo ou a Embrapa da sua "
     "região.</span></div>")
