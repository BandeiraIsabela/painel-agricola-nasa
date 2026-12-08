"""Produção, receita e margem: produtividade e preço do IBGE + custo de produção da Conab.

- Preço: valor da produção ÷ quantidade produzida no município (IBGE, PAM) = preço médio
  recebido pelo produtor no último ano publicado.
- Custo: Conab, "Custos de Produção" (dados abertos). Custo por hectare levantado em municípios
  de referência; usamos o mais recente do mesmo estado ou, se não houver, a mediana do Brasil.
"""
import io

import pandas as pd
import requests
import streamlit as st

URL_CONAB = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/CustoProducao.txt"
UM_MES = 60 * 60 * 24 * 30

# cultura do painel -> produto na tabela da Conab
PRODUTO_CONAB = {
    "Milho": "MILHO", "Soja": "SOJA", "Feijão": "FEIJAO COMUM CORES", "Arroz": "ARROZ", "Trigo": "TRIGO",
    "Sorgo": "SORGO GRANIFERO", "Algodão": "ALGODAO EM PLUMA", "Mandioca": "RAIZ DE MANDIOCA",
    "Café": "CAFE", "Banana": "BANANA", "Cacau": "CACAU CULTIVADO", "Abacaxi": "ABACAXI", "Batata": "BATATA",
    "Tomate": "TOMATE", "Maracujá": "MARACUJA", "Laranja": "LARANJA", "Cebola": "CEBOLA", "Maçã": "MACA",
    "Manga": "MANGA", "Cana-de-açúcar": "CANA DE ACUCAR",
}


@st.cache_data(show_spinner=False, ttl=UM_MES)
def custos_conab():
    """Tabela da Conab com o custo por hectare (variável, fixo e renda de fatores) de cada levantamento."""
    resp = requests.get(URL_CONAB, timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.BytesIO(resp.content), sep=";", encoding="latin-1")
    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype).startswith("str"):
            df[col] = df[col].astype(str).str.strip()
    return df


def custo_hectare(cultura, uf, segunda_safra=False):
    """Custo de produção por hectare da Conab para a cultura, ou None.

    Retorna dict: variavel, total (R$/ha), local, data ('03/2026'), empreendimento, abrangencia.
    """
    produto = PRODUTO_CONAB.get(cultura)
    if not produto:
        return None
    df = custos_conab()
    df = df[df["produto"] == produto]
    if df.empty:
        return None
    # milho/feijão têm 1ª e 2ª safra: usa a do tipo certo quando existir
    safra = "2ª SAFRA" if segunda_safra else "1ª SAFRA"
    if (df["safra"] == safra).any():
        df = df[df["safra"].isin([safra, "TODAS"])]
    # agricultura empresarial é o caso mais comum; familiar só se não houver outra
    if (df["empreendimento"] == "AGRICULTURA EMPRESARIAL").any():
        df = df[df["empreendimento"] == "AGRICULTURA EMPRESARIAL"]
    df = df.assign(total=df["vlr_custo_variavel_ha"] + df["vlr_custo_fixo_ha"] + df["vlr_renda_fator_ha"])

    no_estado = df[df["uf"] == uf]
    if not no_estado.empty:
        ultimo = no_estado[no_estado["ano_mes"] == no_estado["ano_mes"].max()]
        linha = ultimo.sort_values("vlr_custo_variavel_ha").iloc[len(ultimo) // 2]  # mediana do estado
        local = ", ".join(sorted(ultimo["municipio"].str.title().unique())[:3])
        abrangencia = "estado"
    else:
        recentes = df[df["ano"] >= df["ano"].max() - 1]
        linha = recentes.sort_values("vlr_custo_variavel_ha").iloc[len(recentes) // 2]  # mediana do Brasil
        local = "mediana do Brasil"
        abrangencia = "brasil"
    return {"variavel": float(linha["vlr_custo_variavel_ha"]), "total": float(linha["total"]),
            "local": local, "data": f"{int(linha['mes']):02d}/{int(linha['ano'])}",
            "empreendimento": linha["empreendimento"].capitalize(), "abrangencia": abrangencia}


def estimar(area_ha, rendimento_kg_ha, preco_kg, custo=None):
    """Contas da safra. Retorna dict com produção (kg), receita (R$), custos e margens (R$)."""
    producao = area_ha * rendimento_kg_ha
    receita = producao * preco_kg
    saida = {"producao_kg": producao, "receita": receita, "receita_ha": rendimento_kg_ha * preco_kg}
    if custo:
        saida["custo_variavel"] = custo["variavel"] * area_ha
        saida["custo_total"] = custo["total"] * area_ha
        saida["margem_bruta"] = receita - saida["custo_variavel"]  # sobra depois do que se gasta na safra
        saida["lucro"] = receita - saida["custo_total"]           # depois de máquinas, terra e capital
        saida["ponto_equilibrio_kg_ha"] = custo["total"] / preco_kg if preco_kg else None
    return saida


def reais(valor, casas=0):
    """R$ 1.234.567 no jeito brasileiro."""
    texto = f"{abs(valor):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'−' if valor < 0 else ''}R$ {texto}"
