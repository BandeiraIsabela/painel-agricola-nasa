"""Calagem e adubação de reposição, com as fórmulas à mostra.

Calagem (t/ha de calcário):
- Saturação por bases:  NC = CTC × (V2 − V1) / PRNT                      (Boletim 100 IAC, Embrapa)
- Alumínio e Ca + Mg:   NC = Y × Al + [X − (Ca + Mg)]  (×100/PRNT)        (Embrapa Cerrados)
  Y = 1 (arenoso), 2 (médio) ou 3 (argiloso); X = 2 (3 para café).
  Os dois são para a camada de 0 a 20 cm; para 0 a 40 cm, a dose dobra.

Adubação de reposição: devolve ao solo o que a colheita leva embora (exportação por tonelada),
aumentada quando o laudo diz que o fósforo/potássio do solo está baixo. São valores médios de
referência — a recomendação oficial do seu estado e um agrônomo continuam sendo a palavra final.
"""

# Saturação por bases desejada (V2, %) — referências usuais (Boletim 100 IAC / Embrapa)
V2_CULTURA = {
    "Milho": 70, "Soja": 60, "Feijão": 70, "Arroz": 50, "Trigo": 70, "Aveia": 60, "Cevada": 70, "Sorgo": 60,
    "Milheto": 50, "Algodão": 70, "Girassol": 70, "Amendoim": 70, "Canola": 70, "Gergelim": 60,
    "Mandioca": 50, "Cana-de-açúcar": 60, "Batata": 60, "Tomate": 80, "Cebola": 70, "Alface": 80,
    "Melancia": 70, "Café": 70, "Banana": 60, "Laranja": 70, "Manga": 80, "Mamão": 80, "Maracujá": 80,
    "Abacaxi": 50, "Uva": 80, "Maçã": 80, "Cacau": 60,
}

# O que sai da lavoura na colheita, em kg por tonelada colhida (N, P2O5, K2O) — médias de referência
# (Embrapa / IPNI). Soja: o nitrogênio vem da inoculação (fixação biológica), por isso N = 0.
EXPORTACAO = {
    "Milho": (16, 8, 6), "Soja": (0, 12, 20), "Feijão": (20, 9, 15), "Arroz": (13, 6, 4), "Trigo": (22, 10, 6),
    "Sorgo": (15, 8, 5), "Algodão": (20, 8, 12), "Café": (30, 5, 40), "Cana-de-açúcar": (1, 0.5, 1.5),
    "Mandioca": (2.5, 1, 4), "Batata": (3.5, 1.5, 6), "Aveia": (20, 8, 6), "Cevada": (20, 9, 6),
}

# Teor no solo (como vem no laudo) -> multiplicador da reposição de P e K
CLASSES_TEOR = {"Baixo": 1.5, "Médio": 1.2, "Adequado": 1.0, "Alto": 0.5}

# Adubos simples
UREIA_N = 0.45      # 45% de N
KCL_K2O = 0.60      # cloreto de potássio: 60% de K2O
SACO = 50           # kg


def calagem_saturacao(ctc, v_atual, v_desejado, prnt=80.0, profundidade_cm=20):
    """t/ha de calcário pelo método da saturação por bases (0 se não precisa)."""
    if ctc <= 0 or prnt <= 0:
        return 0.0
    nc = ctc * (v_desejado - v_atual) / prnt
    return max(nc, 0.0) * profundidade_cm / 20


def calagem_aluminio(al, ca_mg, textura, prnt=80.0, profundidade_cm=20, cafe=False):
    """t/ha de calcário pelo método do alumínio e Ca + Mg (solos do Cerrado)."""
    y = {"Arenoso": 1, "Médio": 2, "Argiloso": 3}.get(textura, 2)
    x = 3 if cafe else 2
    nc = y * al + max(x - ca_mg, 0)
    return max(nc, 0.0) * (100 / prnt) * profundidade_cm / 20


def reposicao(cultura, produtividade_t_ha, teor_p="Adequado", teor_k="Adequado"):
    """kg/ha de N, P2O5 e K2O para repor o que a colheita leva, ou None se a cultura não tem referência."""
    if cultura not in EXPORTACAO:
        return None
    n, p, k = EXPORTACAO[cultura]
    return {"N": n * produtividade_t_ha,
            "P2O5": p * produtividade_t_ha * CLASSES_TEOR[teor_p],
            "K2O": k * produtividade_t_ha * CLASSES_TEOR[teor_k]}


def ler_formula(texto):
    """'04-14-08' -> (4, 14, 8). Aceita '4-14-8', '04 14 08', '4/14/8'."""
    partes = [p for p in texto.replace("/", "-").replace(" ", "-").split("-") if p]
    if len(partes) != 3:
        raise ValueError("Use o formato N-P-K, por exemplo 04-14-08.")
    valores = tuple(float(p.replace(",", ".")) for p in partes)
    if any(v < 0 for v in valores) or sum(valores) > 100 or sum(valores) == 0:
        raise ValueError("Fórmula inválida.")
    return valores


def produtos(necessidade, formula):
    """Quanto de cada adubo por hectare.

    Usa a fórmula NPK no plantio na dose que cobre o fósforo (o P vai todo no plantio), e completa o
    que faltar de N com ureia (em cobertura) e de K2O com cloreto de potássio.
    Retorna [(produto, kg/ha, para quê)].
    """
    n_f, p_f, k_f = formula
    if p_f > 0:
        dose = necessidade["P2O5"] / (p_f / 100)
    else:  # fórmula sem fósforo: dose pelo potássio
        dose = necessidade["K2O"] / (k_f / 100) if k_f else necessidade["N"] / (n_f / 100)
    n_falta = max(necessidade["N"] - dose * n_f / 100, 0)
    k_falta = max(necessidade["K2O"] - dose * k_f / 100, 0)
    itens = [(f"Fórmula {'-'.join(f'{v:02.0f}' for v in formula)}", dose, "no plantio")]
    if n_falta >= 5:  # menos de 5 kg/ha de nutriente não compensa uma aplicação a mais
        itens.append(("Ureia (45% N)", n_falta / UREIA_N, "em cobertura"))
    if k_falta >= 5:
        itens.append(("Cloreto de potássio (60% K2O)", k_falta / KCL_K2O, "no plantio ou a lanço"))
    return itens
