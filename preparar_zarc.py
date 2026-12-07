"""Baixa a Tábua de Risco do ZARC (MAPA) e gera um arquivo pequeno para o painel.

Rodar uma vez (e de novo quando sair portaria nova):
    python preparar_zarc.py

Os CSVs oficiais somam ~1 GB. O resultado (dados/zarc.parquet) guarda, para cada
município + cultura + manejo (sequeiro/irrigado) + tipo de solo, o MENOR risco
indicado em cada um dos 36 decêndios do ano (juntando ciclos e climas).
Código por decêndio: "2" = 20% de risco, "3" = 30%, "4" = 40%, "0" = não indicado.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE = "https://dados.agricultura.gov.br/dataset/6d3d141c-885e-41a4-ab7f-dc8ff323b96f/resource/"
# do mais novo para o mais antigo: quando a cultura existe numa safra mais nova, ela vence
FONTES = [
    ("2026/2027", "139e5a60-1f43-4cc8-aeab-a35dbbf816c0/download/dados-abertos-tabua-de-risco-safra-2026-2027.csv"),
    ("2025/2026", "f9d597f9-0fee-47eb-9344-8642274ca9da/download/dados-abertos-tabua-de-risco-safra-2025-2026.csv"),
    ("Perene/Olerícola", "dae65d31-683f-4ac4-ab90-3abd0c1583ba/download/dados-abertos-tabua-de-risco-safra-perene-olericola-sem-safra.csv"),
]
PASTA_BRUTOS = Path(__file__).parent / "dados_brutos"
SAIDA = Path(__file__).parent / "dados" / "zarc.parquet"

DECS = [f"dec{i}" for i in range(1, 37)]
# Textura antiga (1-3) e classes de água no solo novas (AD1-AD6) agrupadas em 3 tipos simples
SOLO = {1: "Arenoso", 11: "Arenoso", 12: "Arenoso",
        2: "Médio", 13: "Médio", 14: "Médio",
        3: "Argiloso", 15: "Argiloso", 16: "Argiloso"}


def baixar(nome, url):
    destino = PASTA_BRUTOS / f"zarc_{nome.replace('/', '-')}.csv"
    if not destino.exists():
        print(f"Baixando {nome}...", flush=True)
        PASTA_BRUTOS.mkdir(exist_ok=True)
        with requests.get(BASE + url, stream=True, timeout=300) as r, open(destino, "wb") as f:
            r.raise_for_status()
            for pedaco in r.iter_content(1 << 20):
                f.write(pedaco)
    return destino


def limpar_nome(nome):
    for sufixo in (" Implantação", " Implatação", "  Implantação"):
        nome = nome.replace(sufixo, "")
    return " ".join(nome.split())


def ler(arquivo, safra, prioridade):
    colunas = ["Nome_cultura", "Cod_Solo", "geocodigo", "UF", "municipio", "Cod_Outros_Manejos"] + DECS
    tipos = {"geocodigo": str, **{d: "float32" for d in DECS}}  # alguns arquivos têm decêndio vazio
    chaves = ["geocodigo", "UF", "municipio", "cultura", "manejo", "solo"]
    partes = []
    for bloco in pd.read_csv(arquivo, sep=";", encoding="utf-8-sig", usecols=colunas,
                             dtype=tipos, chunksize=300_000):
        # "Produção" = risco de pomares já formados; para decidir o plantio usamos "Implantação"
        bloco = bloco[~bloco["Nome_cultura"].str.contains("Produção|consorciado", case=False, na=False)]
        bloco = bloco.assign(
            cultura=bloco["Nome_cultura"].map(limpar_nome),
            manejo=np.where(bloco["Cod_Outros_Manejos"] == 1, "Sequeiro", "Irrigado"),
            solo=bloco["Cod_Solo"].map(SOLO),
        ).dropna(subset=["solo"])
        # vazio ou 0 = não indicado -> 99 para o mínimo ignorar (int8 economiza memória)
        bloco[DECS] = bloco[DECS].fillna(0).astype("int8").replace(0, 99)
        # já reduz cada bloco (junta ciclos e climas) para não estourar a memória
        partes.append(bloco.groupby(chaves, as_index=False)[DECS].min())
    df = pd.concat(partes).groupby(chaves, as_index=False)[DECS].min()
    df["safra"], df["prioridade"] = safra, prioridade
    print(f"  {safra}: {len(df):,} combinações, {df['cultura'].nunique()} culturas", flush=True)
    return df


def main():
    tabelas = [ler(baixar(nome, url), nome, i) for i, (nome, url) in enumerate(FONTES)]
    df = pd.concat(tabelas, ignore_index=True)

    # para cada município + cultura, fica só a safra mais nova disponível
    melhor = df.groupby(["geocodigo", "cultura"])["prioridade"].transform("min")
    agg = df[df["prioridade"] == melhor].drop(columns="prioridade").reset_index(drop=True)
    agg[DECS] = agg[DECS].replace(99, 0)

    # 36 números (20/30/40/0) -> texto de 36 letras ("2"/"3"/"4"/"0")
    codigo = (agg[DECS] // 10).astype(str)
    agg["riscos"] = codigo[DECS[0]].str.cat(codigo[DECS[1:]])
    agg = agg.drop(columns=DECS)
    agg = agg[agg["riscos"] != "0" * 36]  # nenhuma época indicada

    SAIDA.parent.mkdir(exist_ok=True)
    agg.to_parquet(SAIDA, index=False, compression="zstd")
    print(f"Pronto: {SAIDA} ({SAIDA.stat().st_size / 1e6:.1f} MB, {len(agg):,} linhas, "
          f"{agg['geocodigo'].nunique():,} municípios, {agg['cultura'].nunique()} culturas)")


if __name__ == "__main__":
    main()
