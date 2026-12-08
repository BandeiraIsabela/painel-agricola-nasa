"""Painel do Agricultor — clima da NASA, previsão sazonal, El Niño/La Niña, solo, geada,
zoneamento oficial (ZARC), produtividade do IBGE, NDVI por satélite e contorno da propriedade.

Rodar:  streamlit run app.py
"""
import math
import re
from html import escape
from pathlib import Path
from urllib.parse import urlencode

import folium
import pandas as pd
import streamlit as st
from folium.plugins import Draw
from streamlit_folium import st_folium

import economia
import fertilidade
import ibge
import privacidade
import propriedades
import satelite
import seguranca
import solo as solos
import tempo
import zarc
from culturas import (CULTURAS, avaliar_cultura, cor, descrever_ciclo, mes_da_colheita, ranking, rotulo,
                      segunda_safra, testar_anos)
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
    # tudo que vem do link é validado: coordenada dentro do globo, nome sem código/links, mês de 1 a 12
    q = st.query_params
    try:
        if "lat" in q and "lon" in q:
            st.session_state.ponto = seguranca.coordenada(q["lat"], q["lon"])
            st.session_state.nome_local = (seguranca.texto_seguro(q.get("nome", ""))
                                           or f"Ponto {st.session_state.ponto[0]:.2f}, {st.session_state.ponto[1]:.2f}")
        if "mes" in q and 1 <= int(q["mes"]) <= 12:
            st.session_state.mes = int(q["mes"]) - 1
    except (ValueError, TypeError):
        pass


def mudar_local(lat_, lon_, nome):
    st.session_state.ponto = seguranca.coordenada(lat_, lon_)
    st.session_state.nome_local = seguranca.texto_seguro(nome) or f"Ponto {lat_:.2f}, {lon_:.2f}"
    st.session_state.propriedade = None  # local novo: apaga o contorno antigo
    st.session_state.analise_solo = None  # e a análise de solo da propriedade antiga


def abrir_salva():
    """Callback do seletor 'Minhas propriedades'."""
    nome = st.session_state.get("abrir")
    p = st.session_state.get("salvas_aparelho", {}).get(nome) if nome else None
    if p:
        # o que vem do navegador é conferido antes de usar (pode estar corrompido ou ter sido alterado)
        try:
            ponto = seguranca.coordenada(*p["ponto"])
            contorno = ([seguranca.coordenada(*x) for x in p["contorno"]][:500]
                        if p.get("contorno") else None)
            solo_salvo = p.get("analise_solo")
            if solo_salvo:
                solo_salvo = solos.da_analise(float(solo_salvo["argila"]), float(solo_salvo["ph"]),
                                              float(solo_salvo["materia_organica"])
                                              if solo_salvo.get("materia_organica") else None)
        except (KeyError, TypeError, ValueError):
            st.session_state.abrir = ""
            return
        st.session_state.ponto = ponto
        st.session_state.nome_local = seguranca.texto_seguro(p.get("nome_local", "")) or seguranca.texto_seguro(nome)
        st.session_state.propriedade = contorno
        st.session_state.analise_solo = solo_salvo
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
        st.session_state.mostrar_mapa = True  # mesmo no modo leve: a pessoa quer desenhar a área
        st.rerun()
    elif gps.erro:
        st.warning(ERROS_GPS.get(gps.erro, ERROS_GPS["indisponivel"]))

    st.caption(f":material/lock: {privacidade.GPS_AVISO}")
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

    salvas = propriedades.sincronizar()  # guardadas só neste aparelho (navegador)
    if salvas:
        st.selectbox("Minhas propriedades", [""] + list(salvas), key="abrir", on_change=abrir_salva,
                     format_func=lambda x: x or "Abrir uma propriedade salva…", label_visibility="collapsed")

    html("<div class='secao' style='margin-top:14px'>Período</div>")
    if "mes" not in st.session_state:
        st.session_state.mes = pd.Timestamp.today().month - 1
    mes = st.selectbox("Mês do plantio", range(12), format_func=lambda i: NOMES_MESES[i], key="mes")

# Modo leve: no celular (ou com internet fraca) o painel não carrega o mapa nem os mini-gráficos até
# a pessoa pedir, e as abas de baixo só montam a que estiver aberta.
if "leve" not in st.session_state:
    agente = (st.context.headers or {}).get("User-Agent", "")
    st.session_state.leve = bool(re.search(r"Mobi|Android|iPhone", agente))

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
    st.toggle(":material/signal_cellular_alt_1_bar: Modo leve (internet fraca)", key="leve",
              help="Abre primeiro o essencial (notas e zoneamento) e só carrega o mapa e os gráficos "
                   "quando você pedir. Liga sozinho no celular.")
leve = st.session_state.leve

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
                height="stretch", chart_data=None if leve else [x[0] for x in clima12])
    k[1].metric(":material/humidity_percentage: Umidade", f"{br(umid)} %",
                f"{d_umid:+.1f} pts".replace(".", ",") if comparando else None, delta_color="off", border=True,
                height="stretch", chart_data=None if leve else [x[1] for x in clima12])
    k[2].metric(":material/rainy: Chuva", f"{chuva:.0f} mm",
                f"{(fator_chuva - 1) * 100:+.0f}%" if comparando else None, delta_color="off", border=True,
                height="stretch", chart_data=None if leve else [x[2] for x in clima12], chart_type="bar")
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

nota_kpi = ("" if leve else "Mini-gráficos: os 12 meses do ano. ") + "Falta d'água = evaporação − chuva − água guardada no solo."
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

mapa_visivel = not leve or st.session_state.get("mostrar_mapa")
with col_mapa:
    if not mapa_visivel:
        with st.container(border=True):
            html("<div class='secao'>Mapa da região</div>")
            st.caption("Modo leve: o mapa só carrega quando você pedir (ele gasta bastante internet). "
                       "O local já está marcado pela busca, pelo GPS ou pelo link.")
            if st.button(":material/map: Mostrar o mapa", width="stretch"):
                st.session_state.mostrar_mapa = True
                st.rerun()
            if st.session_state.propriedade:
                st.success(f"**Sua propriedade:** {formatar_area(area_m2(st.session_state.propriedade))}",
                           icon=":material/home:")
    else:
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
                selo = zarc.selo_seguro(oficial)
                html_selo = (f"<span class='tag {selo[0]}' title='{escape(selo[2])}'>🛡️ {escape(selo[1])}</span>"
                             if selo else "")
                cards.append(
                    "<div class='cultura'><div class='cultura-topo'>"
                    f"<span class='cultura-nome'>{CULTURAS[nome]['emoji']} {nome}</span>"
                    f"<span class='selo {classe}'>{rotulo(nota)[2:]} · {nota}%</span></div>"
                    f"<div class='barra'><div style='width:{nota}%;background:{cor(nota)}'></div></div>"
                    f"<div class='cultura-ciclo'>{descrever_ciclo(nome, mes)}</div>"
                    f"<div class='cultura-info'>{escape('; '.join(motivos)).capitalize()}</div>"
                    + ("<div class='tags'>" + html_selo
                       + "".join(f"<span class='tag'>{escape(t)}</span>" for t in tags)
                       + "</div>" if tags or html_selo else "") + "</div>")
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
                       "passa de *Boa*; com problema sério, vira *Evitar*. 🛡️ = se plantar neste mês dá "
                       "direito a **Proagro e seguro com subsídio** (está dentro da janela do ZARC).")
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
# no endereço vai só a posição aproximada (~1 km), nunca o ponto exato do GPS
parametros = {"lat": seguranca.para_link(lat), "lon": seguranca.para_link(lon), "mes": str(mes + 1),
              "nome": seguranca.texto_seguro(st.session_state.nome_local)}
if dict(st.query_params) != parametros:
    st.query_params.from_dict(parametros)
link = base_url + "?" + urlencode(parametros)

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
                  (f"ZARC {risco_zarc_painel(n, mes)}% - com seguro" if risco_zarc_painel(n, mes)
                   else "Fora do ZARC - sem seguro")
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
        nome_salvar = st.text_input("Nome da propriedade", value=st.session_state.nome_local,
                                    max_chars=seguranca.LIMITE_NOME)
        st.caption(":material/lock: Fica salva só neste aparelho, no seu navegador. Ninguém mais vê.")
        if st.button("Salvar", type="primary", width="stretch") and seguranca.texto_seguro(nome_salvar):
            nome_ok = seguranca.texto_seguro(nome_salvar)
            if nome_ok not in salvas and len(salvas) >= propriedades.LIMITE:
                st.warning(f"Limite de {propriedades.LIMITE} propriedades neste aparelho. Exclua uma antes.")
            else:
                propriedades.salvar(nome_ok, st.session_state.ponto, st.session_state.nome_local,
                                    st.session_state.propriedade, st.session_state.get("analise_solo"))
                st.toast(f"Propriedade “{nome_ok}” salva neste aparelho.", icon=":material/check:")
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
    with st.popover(":material/shield_lock: Privacidade e seus dados", width="stretch"):
        st.markdown(privacidade.aviso())
        if st.button(":material/delete_forever: Apagar meus dados deste aparelho", width="stretch"):
            propriedades.apagar_tudo()
            for chave_ in ("posicao_gps", "analise_solo", "calagem"):
                st.session_state.pop(chave_, None)
            st.session_state.propriedade = None
            st.toast("Dados apagados deste aparelho.", icon=":material/check:")
            st.rerun()
    st.divider()
    html("<div class='secao'>Fontes de dados</div>")
    st.caption("NASA POWER · ECMWF e previsão do tempo (Open-Meteo) · NOAA · ISRIC SoilGrids · "
               "ZARC – MAPA/Embrapa · IBGE · Conab · MODIS (NASA) · OpenStreetMap")

# ======================= Abas de baixo =======================
st.write("")
if st.session_state.get("foco") not in CULTURAS:
    st.session_state.foco = lista_ranking[0][0]
cf1, cf2 = st.columns([2, 3], vertical_alignment="bottom")
foco = cf1.selectbox("Cultura em foco", list(CULTURAS), key="foco",
                     format_func=lambda c: f"{CULTURAS[c]['emoji']} {c}",
                     help="Usada em todas as abas abaixo. Começa com a mais recomendada para o local e o mês.")
cf2.caption(f"Planejamento de **{foco.lower()}** em {st.session_state.nome_local}. Troque a cultura ao lado "
            "para ver as outras.")

nomes_abas = [":material/today: Plantar esta semana", ":material/calendar_month: Calendário e anos passados",
              ":material/autorenew: Safra e safrinha", ":material/payments: Produção e lucro",
              ":material/landscape: Solo, água e geada", ":material/science: Calagem e adubação",
              ":material/waves: Clima e previsão", ":material/satellite_alt: Satélite (NDVI)"]
# on_change="rerun": só a aba aberta é montada (mais rápido e gasta menos internet)
abas = st.tabs(nomes_abas, key="aba", on_change="rerun")


def calendario(cores, textos, dicas=None):
    """12 caixas, uma por mês."""
    html("<div class='calendario'>" + "".join(
        f"<div class='mes' style='border-color:{cores[i]};background:{cores[i]}12'"
        + (f" title='{escape(dicas[i])}'" if dicas else "") + ">"
        f"<div class='mes-nome'>{NOMES_MESES[i][:3]}</div><div class='mes-valor'>{textos[i]}</div></div>"
        for i in range(12)) + "</div>")


ROTULOS_MES = [f"{i + 1:02d} {x[:3]}" for i, x in enumerate(NOMES_MESES)]  # mantém jan→dez
DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
COR_SITUACAO = {"Bom": "#2e9e44", "Atenção": "#f2c230", "Ruim": "#d64541"}
riscos_foco = [riscos[x] for x in zarc.EQUIVALENTES.get(foco, []) if x in riscos]
area_prop = area_m2(st.session_state.propriedade) / 10_000 if st.session_state.propriedade else None
sacas = foco in GRAOS


def dia_curto(data):
    return f"{DIAS_SEMANA[data.weekday()]} {data:%d/%m}"


def risco_foco_na_data(data):
    """Menor risco do ZARC da cultura em foco na data; 0 = fora da janela; None = não zoneada aqui."""
    if not riscos_foco:
        return None
    valores = [v for v in (zarc.risco_na_data(r, data) for r in riscos_foco) if v]
    return min(valores) if valores else 0


def serie_foco():
    """Série do IBGE da cultura em foco no município (None se não houver; False se o IBGE falhou)."""
    if not geocodigo or not CULTURAS[foco]["ibge"]:
        return None
    try:
        with st.spinner("Buscando a Produção Agrícola Municipal (IBGE)..."):
            return ibge.serie_cultura(geocodigo, CULTURAS[foco]["ibge"])
    except Exception:
        return False


# ---------- 1. Plantar esta semana ----------
with abas[0]:
    if abas[0].open:
        try:
            with st.spinner("Buscando a previsão do tempo dos próximos 16 dias..."):
                diaria = tempo.previsao_diaria(lat, lon)
            dias = tempo.dias_de_plantio(diaria, foco)
        except Exception:
            diaria = dias = None
            st.warning("A previsão do tempo não respondeu agora. Tente de novo em alguns minutos.",
                       icon=":material/cloud_off:")
        if dias is not None and not dias.empty:
            # fora da janela do ZARC não tem Proagro nem seguro com subsídio: vira "Atenção"
            for i, r in dias.iterrows():
                if risco_foco_na_data(r["data"]) == 0:
                    texto_z = "fora da janela do ZARC (sem Proagro/seguro)"
                    if r["situacao"] == "Bom":
                        dias.at[i, "situacao"], dias.at[i, "motivo"] = "Atenção", texto_z
                    else:
                        dias.at[i, "motivo"] = f"{r['motivo']}; {texto_z}"
            bons = dias[dias["situacao"] == "Bom"]
            atencao = dias[dias["situacao"] == "Atenção"]
            alvo_txt = "plantar as mudas de" if CULTURAS[foco]["perene"] else "semear"
            if not bons.empty:
                st.success(f"**Dias bons para {alvo_txt} {foco.lower()}:** "
                           + ", ".join(dia_curto(d) for d in bons["data"].head(8)),
                           icon=":material/check_circle:")
            elif not atencao.empty:
                st.info(f"Nenhum dia ideal para {alvo_txt} {foco.lower()} nos próximos 16 dias. Os menos "
                        "arriscados: " + ", ".join(dia_curto(d) for d in atencao["data"].head(6)),
                        icon=":material/info:")
            else:
                motivo_comum = dias["motivo"].str.split("; ").explode().value_counts().index[0]
                st.warning(f"Não é hora de {alvo_txt} {foco.lower()}: {motivo_comum}.", icon=":material/block:")
            html("<div class='dias'>" + "".join(
                f"<div class='mes' style='border-color:{COR_SITUACAO[r.situacao]};"
                f"background:{COR_SITUACAO[r.situacao]}12' title='{escape(r.motivo)}'>"
                f"<div class='mes-nome'>{dia_curto(r.data)}</div>"
                f"<div class='mes-valor'>{r.situacao}<small>{r.chuva:.0f} mm · {r.tmin:.0f}–{r.tmax:.0f} °C</small>"
                "</div></div>" for r in dias.itertuples()) + "</div>")
            if not leve:
                html("<div class='secao'>Chuva por dia (mm): 7 dias atrás e 16 à frente</div>")
                chuva_dia = diaria.assign(dia=[f"{d:%d/%m}" for d in diaria["data"]],
                                          Choveu=diaria["chuva"].where(diaria["passado"]),
                                          Previsto=diaria["chuva"].where(~diaria["passado"]))
                st.bar_chart(chuva_dia.set_index("dia")[["Choveu", "Previsto"]], height=200, color=["#8A9A8A", AZUL])
            with st.expander("Ver o porquê de cada dia"):
                st.dataframe(pd.DataFrame({
                    "Dia": [dia_curto(d) for d in dias["data"]], "Situação": dias["situacao"],
                    "Chuva (mm)": dias["chuva"].round(1), "Chance de chuva": dias["prob_chuva"].map(
                        lambda x: f"{x:.0f}%" if pd.notna(x) else "—"),
                    "Mín–máx": [f"{a:.0f}–{b:.0f} °C" for a, b in zip(dias["tmin"], dias["tmax"])],
                    "Por quê": dias["motivo"]}), hide_index=True, width="stretch")
            st.caption(f"Regras: **bom** = choveu pelo menos {tempo.CHUVA_ANTES_MIN} mm nos 5 dias antes (solo "
                       f"úmido), sem chuva forte (≥ {tempo.CHUVA_FORTE} mm) no dia e no seguinte, pelo menos "
                       f"{tempo.CHUVA_DEPOIS_MIN} mm na semana seguinte, sem geada e com temperatura na faixa da "
                       "cultura" + (" e dentro da janela do ZARC" if riscos_foco else "") + ". Esta aba vale "
                       "para os próximos dias, seja qual for o mês escolhido na barra lateral. Fonte: Open-Meteo "
                       "(previsão do tempo, uso não comercial).")

# ---------- 2. Calendário e anos passados ----------
with abas[1]:
    if abas[1].open:
        notas = [avaliar_cultura(foco, i, clima12, dados_solo, guardadas, geada)[0] for i in range(12)]
        bons_meses = [NOMES_MESES[i] for i, x in enumerate(notas) if x >= 85]
        html(f"<div class='secao' style='margin-top:10px'>Pelo clima e solo ({tipo_ano_txt}) · nota de plantar em "
             "cada mês, olhando o ciclo inteiro</div>")
        if bons_meses:
            st.success(f"Melhores meses para plantar **{foco}** aqui: " + ", ".join(bons_meses),
                       icon=":material/check_circle:")
        else:
            melhor = max(range(12), key=lambda i: notas[i])
            _, motivos_melhor = avaliar_cultura(foco, melhor, clima12, dados_solo, guardadas, geada)
            st.info(f"Nenhum mês é ideal para **{foco}** aqui. O melhor é **{NOMES_MESES[melhor]}** "
                    f"({'; '.join(motivos_melhor)}).")
        calendario([cor(x) for x in notas], [f"{rotulo(x)[2:]}<small>{x}%</small>" for x in notas])

        if historico is not None:
            html("<div class='secao'>Nos anos passados (1981 até hoje) · em quantos anos teria dado certo "
                 "plantar em cada mês</div>")
            testes = {m: testar_anos(foco, m, historico, normal12, dados_solo, guardadas) for m in range(12)}
            taxa = [sum(n >= 60 for _, n, _ in t) / len(t) if t else 0 for t in testes.values()]
            calendario(["#2e9e44" if x >= 0.8 else "#f2c230" if x >= 0.6 else "#d64541" for x in taxa],
                       [f"{x:.0%}<small>dos anos</small>" for x in taxa])

            t = testes[mes]
            if t:
                vira_ano = mes + CULTURAS[foco]["ciclo"] > 12 and not CULTURAS[foco]["perene"]

                def safra_txt(ano):
                    return f"{ano}/{(ano + 1) % 100:02d}" if vira_ano else str(ano)

                otimos = sum(n >= 85 for _, n, _ in t)
                boas = sum(60 <= n < 85 for _, n, _ in t)
                ruins = [(a, n, m) for a, n, m in t if n < 60]
                st.markdown(f"Plantando **{foco.lower()}** em **{NOMES_MESES[mes].lower()}**, nos **{len(t)} "
                            f"anos** de {safra_txt(t[0][0])} a {safra_txt(t[-1][0])}: ✅ **{otimos}** ótimos · "
                            f"🟡 **{boas}** bons · ❌ **{len(ruins)}** ruins → daria certo em "
                            f"**{(otimos + boas) / len(t):.0%} dos anos**.")
                html("<div class='anos'>" + "".join(
                    f"<span style='background:{cor(n)}' title='{escape(safra_txt(a))}: {n}% · "
                    f"{escape('; '.join(m))}'>{safra_txt(a)[2:] if vira_ano else str(a)[2:]}</span>"
                    for a, n, m in t) + "</div>")
                if ruins:
                    with st.expander(f"Por que deu errado nos {len(ruins)} anos ruins"):
                        st.dataframe(pd.DataFrame([{"Safra": safra_txt(a), "Nota": n, "O que aconteceu": "; ".join(m)}
                                                   for a, n, m in reversed(ruins)]),
                                     hide_index=True, width="stretch",
                                     column_config={"Nota": st.column_config.ProgressColumn(
                                         "Nota", format="%d%%", min_value=0, max_value=100)})
                st.caption("Usa o clima de verdade de cada mês de cada ano (NASA POWER) e a geada que realmente "
                           "aconteceu naquele ano (mínima ≤ 2 °C). A água guardada no solo e o solo são os de um "
                           "ano médio. Passe o mouse sobre um ano para ver o motivo.")

        oficiais = [risco_zarc_painel(foco, i) for i in range(12)]
        if oficiais[0] is not None:
            html(f"<div class='secao'>Zoneamento oficial (ZARC · {MANEJOS[manejo].lower()} · solo {solo.lower()}) "
                 "· 🛡️ dentro da janela = Proagro e seguro com subsídio</div>")
            nomes_z = [x for x in zarc.EQUIVALENTES[foco] if x in riscos]
            st.caption("Janela de plantio: " + " · ".join(f"**{x}**: {zarc.periodos(riscos[x])}" for x in nomes_z))
            calendario([zarc.cor_risco(x) for x in oficiais],
                       [(f"{RISCO_TEXTO[x].split()[1].capitalize()}<small>{x}% de risco</small>" if x
                         else "—<small>sem seguro</small>") for x in oficiais])
        elif tabela_zarc is not None and geocodigo:
            st.caption(f"O ZARC não tem {foco.lower()} zoneado para este município com essas opções.")

# ---------- 3. Safra e safrinha ----------
with abas[2]:
    if abas[2].open:
        if CULTURAS[foco]["perene"]:
            st.info(f"**{foco}** é perene: fica anos no campo, então não tem segunda safra. Escolha uma cultura "
                    "anual em *Cultura em foco*, acima.", icon=":material/info:")
        else:
            nota1, motivos1 = avaliar_cultura(foco, mes, clima12, dados_solo, guardadas, geada)
            m2, lista2 = segunda_safra(foco, mes, clima12, dados_solo, guardadas, geada)
            colheita1 = NOMES_MESES[(m2 - 1) % 12].lower()
            st.markdown(f"**1ª safra:** {CULTURAS[foco]['emoji']} {foco} plantado em **{NOMES_MESES[mes].lower()}** "
                        f"— {rotulo(nota1)[2:]} ({nota1}%) · colheita por volta de **{colheita1}**. "
                        f"A área fica livre para a **2ª safra em {NOMES_MESES[m2].lower()}**.")
            cabem = [x for x in lista2 if x[3]]
            if not cabem:
                st.info(f"O ciclo de {foco.lower()} é longo: não sobra tempo no ano para uma 2ª safra de grãos. "
                        "Uma planta de cobertura (milheto, braquiária) protege o solo até a próxima safra.",
                        icon=":material/info:")
            else:
                html(f"<div class='subtitulo'>Melhores culturas para a 2ª safra (plantio em "
                     f"{NOMES_MESES[m2].lower()})</div>")
                cards2 = []
                for nome, nota, motivos, _ in cabem[:5]:
                    risco2 = risco_zarc_painel(nome, m2)
                    selo2 = zarc.selo_seguro(risco2)
                    tags2 = ([f"<span class='tag {selo2[0]}' title='{escape(selo2[2])}'>🛡️ {escape(selo2[1])}</span>"]
                             if selo2 else [])
                    if risco2:
                        tags2.append(f"<span class='tag'>ZARC: {RISCO_TEXTO[risco2]}</span>")
                    cards2.append(
                        "<div class='cultura'><div class='cultura-topo'>"
                        f"<span class='cultura-nome'>{CULTURAS[nome]['emoji']} {nome}</span>"
                        f"<span class='selo {classe_nota(nota)}'>{rotulo(nota)[2:]} · {nota}%</span></div>"
                        f"<div class='barra'><div style='width:{nota}%;background:{cor(nota)}'></div></div>"
                        f"<div class='cultura-ciclo'>{descrever_ciclo(nome, m2)}</div>"
                        f"<div class='cultura-info'>{escape('; '.join(motivos)).capitalize()}</div>"
                        + (f"<div class='tags'>{''.join(tags2)}</div>" if tags2 else "") + "</div>")
                html("".join(cards2))

                melhor2 = cabem[0][0]
                ciclo1, ciclo2 = CULTURAS[foco]["ciclo"], CULTURAS[melhor2]["ciclo"]
                celulas = []
                for k in range(12):
                    m = (mes + k) % 12
                    if k < ciclo1:
                        estilo, texto = VERDE, CULTURAS[foco]["emoji"]
                    elif k < ciclo1 + ciclo2:
                        estilo, texto = AZUL, CULTURAS[melhor2]["emoji"]
                    else:
                        estilo, texto = "#B9C4B5", "·"
                    celulas.append(f"<div style='background:{estilo}'><b>{NOMES_MESES[m][:3]}</b>{texto}</div>")
                html(f"<div class='secao'>O ano da área: {foco} + {melhor2}</div>"
                     "<div class='linha-tempo'>" + "".join(celulas) + "</div>"
                     f"<div class='legenda'><span><i style='background:{VERDE}'></i>1ª safra: {foco}</span>"
                     f"<span><i style='background:{AZUL}'></i>2ª safra: {melhor2}</span>"
                     "<span><i style='background:#B9C4B5'></i>Livre (planta de cobertura)</span></div>")
            st.caption("A 2ª cultura começa com a água que sobrou no solo depois da 1ª e é avaliada no ciclo inteiro, "
                       "como na recomendação principal. Só entram as que cabem no ano junto com a 1ª safra. Milho e "
                       "feijão usam a janela de **2ª safra** do ZARC quando o município tem.")

# ---------- 4. Produção e lucro ----------
with abas[3]:
    if abas[3].open:
        serie = serie_foco()
        if serie is False:
            st.warning("Não foi possível falar com o IBGE agora. Tente de novo em alguns minutos.")
        elif not geocodigo:
            st.info("Escolha um local no Brasil para ver a produção do município.", icon=":material/info:")
        elif serie is None:
            st.info(f"O IBGE não registra produção de **{foco.lower()}** em {nome_mun} nos últimos 10 anos. "
                    "Você ainda pode fazer a conta abaixo com os seus números.", icon=":material/info:")
        else:
            ult = serie.iloc[-1]
            m1, m2_, m3 = st.columns(3)
            m1.metric(f"Rendimento em {int(ult['ano'])}", ibge.formatar_rendimento(ult["rendimento"], sacas),
                      border=True)
            media = serie["rendimento"].mean()
            m2_.metric("Média dos últimos anos", ibge.formatar_rendimento(media, sacas),
                       f"{(ult['rendimento'] / media - 1) * 100:+.0f}% no último ano", border=True)
            m3.metric(f"Área colhida em {int(ult['ano'])}",
                      f"{ult['area']:,.0f} ha".replace(",", ".") if pd.notna(ult["area"]) else "—", border=True)
            if not leve:
                html("<div class='secao'>Rendimento por ano (kg/ha)</div>")
                st.bar_chart(serie.set_index(serie["ano"].astype(str))["rendimento"], height=220, color=VERDE)

        # ----- estimativa da safra -----
        html("<div class='subtitulo' style='margin-top:14px'>Quanto a safra pode render</div>")
        un, fator_un = ("sc", 60) if sacas else ("t", 1000)
        tem_serie = isinstance(serie, pd.DataFrame)
        rend_padrao = float(serie["rendimento"].tail(5).mean()) if tem_serie else 3000.0
        precos = serie["preco"].dropna() if tem_serie else pd.Series(dtype=float)
        preco_padrao = float(precos.iloc[-1]) if not precos.empty else 1.0
        try:
            custo = economia.custo_hectare(foco, uf) if uf else None
        except Exception:
            custo = None
        with st.form("lucro", border=True):
            e1, e2, e3 = st.columns(3)
            area_in = e1.number_input("Área (ha)", 0.1, 100_000.0, round(area_prop or 10.0, 1), 1.0,
                                      help="Vem do contorno da propriedade, se você marcou no mapa.")
            rend_in = e2.number_input(f"Produtividade ({un}/ha)", 0.0, 100_000.0,
                                      round(rend_padrao / fator_un, 1 if sacas else 2), 1.0 if sacas else 0.1,
                                      help="Começa com a média dos últimos 5 anos do município (IBGE).")
            preco_in = e3.number_input(f"Preço (R$/{un})", 0.0, 1_000_000.0, round(preco_padrao * fator_un, 2), 1.0,
                                       help="Começa com o preço médio recebido no município no último ano do IBGE.")
            e4, e5 = st.columns(2)
            cv_in = e4.number_input("Custo da safra (R$/ha)", 0.0, 1_000_000.0,
                                    float(round(custo["variavel"])) if custo else 0.0, 100.0,
                                    help="Custo variável: sementes, adubo, defensivos, operações, colheita...")
            ct_in = e5.number_input("Custo total (R$/ha)", 0.0, 1_000_000.0,
                                    float(round(custo["total"])) if custo else 0.0, 100.0,
                                    help="Custo variável + máquinas e benfeitorias (depreciação) + "
                                         "remuneração da terra e do capital.")
            st.form_submit_button(":material/calculate: Calcular", type="primary")
        custo_in = {"variavel": cv_in, "total": ct_in} if ct_in > 0 else None
        conta = economia.estimar(area_in, rend_in * fator_un, preco_in / fator_un if fator_un else 0, custo_in)
        r1, r2 = st.columns(2)
        r3, r4 = st.columns(2)
        producao_un = conta["producao_kg"] / fator_un
        r1.metric("Produção", f"{producao_un:,.0f} {un}".replace(",", "."), border=True)
        r2.metric("Receita", economia.reais(conta["receita"]), f"{economia.reais(conta['receita_ha'])}/ha",
                  delta_color="off", delta_arrow="off", border=True)
        if custo_in:
            r3.metric("Sobra da safra", economia.reais(conta["margem_bruta"]),
                      "receita − custo da safra", delta_color="off", delta_arrow="off", border=True)
            r4.metric("Lucro", economia.reais(conta["lucro"]), "receita − custo total",
                      delta_color="normal" if conta["lucro"] >= 0 else "inverse", delta_arrow="off", border=True)
            if conta["ponto_equilibrio_kg_ha"]:
                pe = conta["ponto_equilibrio_kg_ha"] / fator_un
                folga = rend_in / pe - 1 if pe else 0
                (st.success if folga >= 0.1 else st.warning)(
                    f"**Ponto de equilíbrio:** {br(pe)} {un}/ha. Abaixo disso a safra dá prejuízo "
                    f"(você está {abs(folga):.0%} {'acima' if folga >= 0 else 'abaixo'}).",
                    icon=":material/balance:")
            if tem_serie and len(serie) >= 3:
                pior = serie.loc[serie["rendimento"].idxmin()]
                ruim = economia.estimar(area_in, float(pior["rendimento"]), preco_in / fator_un, custo_in)
                st.caption(f"📉 **Num ano ruim** como {int(pior['ano'])} ({br(pior['rendimento'] / fator_un)} {un}/ha no "
                           f"município), o lucro seria **{economia.reais(ruim['lucro'])}**.")
        else:
            r3.info("Informe o custo para ver a sobra e o lucro.", icon=":material/info:")
        fontes_lucro = []
        if tem_serie and not precos.empty:
            fontes_lucro.append(f"produtividade e preço: IBGE, Produção Agrícola Municipal de {nome_mun} (preço = "
                                f"valor da produção ÷ quantidade, {int(serie.loc[precos.index[-1], 'ano'])})")
        if custo:
            fontes_lucro.append(f"custo: Conab, levantamento de {custo['data']} ({custo['local']}; "
                                f"{custo['empreendimento'].lower()})")
        st.caption("Fontes: " + ("; ".join(fontes_lucro) if fontes_lucro else "os números que você digitou")
                   + ". Troque pelos seus números: preço e custo mudam muito de uma fazenda para outra.")

# ---------- 5. Solo, água e geada ----------
with abas[4]:
    if abas[4].open:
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

# ---------- 6. Calagem e adubação ----------
with abas[5]:
    if abas[5].open:
        st.markdown("Use os números do **laudo da análise de solo** (camada de 0 a 20 cm). Sem análise, faça uma: "
                    "é barata e é o que garante a dose certa.")
        area_fert = st.number_input("Área a corrigir/adubar (ha)", 0.1, 100_000.0, round(area_prop or 10.0, 1), 1.0,
                                    key="area_fert")
        cal_col, adu_col = st.columns(2, gap="medium")
        with cal_col, st.container(border=True):
            html("<div class='subtitulo'>🪨 Calagem (calcário)</div>")
            metodo = st.radio("Método", ["Saturação por bases (V%)", "Alumínio e Ca + Mg (Cerrado)"],
                              horizontal=True, key="metodo_cal")
            salvo = st.session_state.get("calagem") or {}
            with st.form("form_calagem", border=False):
                if metodo.startswith("Saturação"):
                    u_ctc = st.radio("A CTC do laudo está em", ["cmolc/dm³", "mmolc/dm³"], horizontal=True)
                    k1, k2 = st.columns(2)
                    ctc_in = k1.number_input("CTC a pH 7 (T)", 0.0, 500.0, float(salvo.get("ctc", 0.0)), 0.1)
                    v1_in = k2.number_input("V% atual", 0.0, 100.0, float(salvo.get("v1", 0.0)), 1.0)
                else:
                    k1, k2 = st.columns(2)
                    al_in = k1.number_input("Alumínio (Al), cmolc/dm³", 0.0, 10.0, float(salvo.get("al", 0.0)), 0.1)
                    camg_in = k2.number_input("Cálcio + Magnésio, cmolc/dm³", 0.0, 30.0,
                                              float(salvo.get("camg", 0.0)), 0.1)
                k3, k4, k5 = st.columns(3)
                v2_in = k3.number_input(f"V% ideal ({foco})", 30.0, 90.0, float(fertilidade.V2_CULTURA.get(foco, 60)),
                                        5.0, disabled=not metodo.startswith("Saturação"))
                prnt_in = k4.number_input("PRNT do calcário (%)", 30.0, 150.0, float(salvo.get("prnt", 80.0)), 1.0)
                prof_in = k5.selectbox("Profundidade", [20, 40], format_func=lambda x: f"0 a {x} cm")
                calcular_cal = st.form_submit_button(":material/calculate: Calcular calagem", type="primary")
            if calcular_cal:
                if metodo.startswith("Saturação"):
                    ctc_cmol = ctc_in / 10 if u_ctc.startswith("mmol") else ctc_in
                    salvo = {"metodo": "V", "ctc": ctc_in, "ctc_cmol": ctc_cmol, "v1": v1_in, "v2": v2_in,
                             "prnt": prnt_in, "prof": prof_in}
                else:
                    salvo = {"metodo": "Al", "al": al_in, "camg": camg_in, "prnt": prnt_in, "prof": prof_in}
                st.session_state.calagem = salvo
            if salvo.get("metodo") == ("V" if metodo.startswith("Saturação") else "Al"):
                if salvo["metodo"] == "V":
                    nc = fertilidade.calagem_saturacao(salvo["ctc_cmol"], salvo["v1"], salvo["v2"], salvo["prnt"],
                                                       salvo["prof"])
                    formula = (f"{br(salvo['ctc_cmol'])} × ({salvo['v2']:.0f} − {salvo['v1']:.0f}) ÷ "
                               f"{salvo['prnt']:.0f}")
                else:
                    nc = fertilidade.calagem_aluminio(salvo["al"], salvo["camg"], tipo_solo, salvo["prnt"],
                                                      salvo["prof"], cafe=foco == "Café")
                    formula = f"Y × Al + (X − Ca − Mg), solo {tipo_solo.lower()}, PRNT {salvo['prnt']:.0f}%"
                if salvo["prof"] == 40:
                    formula += " × 2 (0 a 40 cm)"
                if nc < 0.1:
                    st.success("**Não precisa de calcário**: a acidez já está no nível bom para "
                               f"{foco.lower()}.", icon=":material/check_circle:")
                else:
                    q1, q2 = st.columns(2)
                    q1.metric("Calcário por hectare", f"{br(nc)} t/ha", border=True)
                    q2.metric(f"Total para {br(area_fert)} ha", f"{br(nc * area_fert)} t", border=True)
                    st.caption(f"Conta: {formula} = **{br(nc)} t/ha**. Aplique 2 a 3 meses antes do plantio e "
                               "incorpore. Doses acima de 5 t/ha costumam ser divididas em dois anos.")
            else:
                st.caption("Preencha com os números do laudo e clique em **Calcular calagem**.")
                if dados_solo and dados_solo["ph"] < 5.5:
                    st.info(f"Pelo mapa de solo, o pH aqui é **{br(dados_solo['ph'])}** (ácido): é bem provável "
                            "que precise de calcário.", icon=":material/science:")

        with adu_col, st.container(border=True):
            html("<div class='subtitulo'>🌱 Adubação de reposição</div>")
            if foco not in fertilidade.EXPORTACAO:
                st.info(f"Ainda não temos a referência de adubação para **{foco.lower()}**. Temos para: "
                        + ", ".join(sorted(fertilidade.EXPORTACAO)) + ".", icon=":material/info:")
            else:
                serie_a = serie_foco()
                rend_ref = (float(serie_a["rendimento"].tail(5).mean()) if isinstance(serie_a, pd.DataFrame)
                            else 3000.0)
                un_a, fator_a = ("sc", 60) if sacas else ("t", 1000)
                formula_padrao = {"Soja": "02-20-18", "Milho": "08-28-16", "Feijão": "04-14-08",
                                  "Café": "20-05-20", "Cana-de-açúcar": "05-25-25"}.get(foco, "04-14-08")
                with st.form("form_adubo", border=False):
                    a1, a2, a3 = st.columns(3)
                    meta = a1.number_input(f"Produtividade esperada ({un_a}/ha)", 0.1, 100_000.0,
                                           round(rend_ref / fator_a, 1 if sacas else 2), 1.0 if sacas else 0.1)
                    teor_p = a2.selectbox("Fósforo (P) no laudo", list(fertilidade.CLASSES_TEOR), index=2)
                    teor_k = a3.selectbox("Potássio (K) no laudo", list(fertilidade.CLASSES_TEOR), index=2)
                    formula_txt = st.text_input("Fórmula NPK que você usa no plantio", formula_padrao,
                                                help="Ex.: 04-14-08. O resto do N e do K é completado com ureia "
                                                     "e cloreto de potássio.")
                    st.form_submit_button(":material/calculate: Calcular adubação", type="primary")
                necessidade = fertilidade.reposicao(foco, meta * fator_a / 1000, teor_p, teor_k)
                try:
                    itens = fertilidade.produtos(necessidade, fertilidade.ler_formula(formula_txt))
                except ValueError as erro:
                    itens = None
                    st.warning(str(erro), icon=":material/error:")
                st.markdown(f"Para colher **{br(meta)} {un_a}/ha**, a lavoura precisa de "
                            f"**{necessidade['N']:.0f} kg de N**, **{necessidade['P2O5']:.0f} kg de P₂O₅** e "
                            f"**{necessidade['K2O']:.0f} kg de K₂O** por hectare."
                            + (" O nitrogênio da soja vem da **inoculação**." if foco == "Soja" else ""))
                if itens:
                    st.dataframe(pd.DataFrame([{
                        "Adubo": nome_p, "Quando": quando, "kg/ha": round(kg),
                        f"Total ({br(area_fert)} ha)": f"{kg * area_fert:,.0f} kg".replace(",", "."),
                        "Sacos de 50 kg": f"{kg * area_fert / fertilidade.SACO:,.0f}".replace(",", ".")}
                        for nome_p, kg, quando in itens]), hide_index=True, width="stretch")
                n_e, p_e, k_e = fertilidade.EXPORTACAO[foco]
                st.caption(f"Conta: a colheita de 1 t de {foco.lower()} leva cerca de {br(n_e, 0)} kg de N, "
                           f"{br(p_e, 0)} kg de P₂O₅ e {br(k_e, 0)} kg de K₂O (médias Embrapa/IPNI). Com teor "
                           "*baixo* no solo a dose sobe 50%; *médio*, 20%; *alto*, cai pela metade.")
        st.caption("⚠️ São contas de referência para planejar a compra. A recomendação final depende da tabela "
                   "oficial do seu estado e de um agrônomo, que olha o laudo inteiro.")

# ---------- 7. Clima e previsão ----------
with abas[6]:
    if abas[6].open:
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

# ---------- 8. Satélite (NDVI) ----------
with abas[7]:
    if abas[7].open:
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


html("<div class='rodape'><span>Fontes: NASA POWER · ECMWF · Open-Meteo · NOAA (ONI) · ISRIC SoilGrids · ZARC – MAPA/Embrapa · "
     "IBGE · Conab · MODIS · OpenStreetMap</span><span>Orientação geral: consulte também um agrônomo ou a Embrapa da sua "
     "região.</span></div>")
