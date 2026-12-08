"""Culturas: faixas ideais de clima e solo, ciclo e sensibilidade à geada.

Valores de referência gerais (agronomia brasileira e faixas da FAO/ECOCROP), por mês:
temp: temperatura média do ar (°C)   umid: umidade relativa do ar (%)
chuva: água que a cultura precisa no mês (mm)   ph: faixa de pH do solo
solos: tipos de solo preferidos   ciclo: meses no campo depois do plantio
perene: cultura que fica anos no campo (o ciclo é o tempo de pegamento da muda)
geada: True se a geada estraga a lavoura
zarc: nomes da cultura no ZARC   ibge: (tabela SIDRA, código do produto) na Produção Agrícola Municipal
"""

ARENOSO, MEDIO, ARGILOSO = "Arenoso", "Médio", "Argiloso"
MA = (MEDIO, ARGILOSO)
AM = (ARENOSO, MEDIO)
TODOS = (ARENOSO, MEDIO, ARGILOSO)
NOMES_MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _c(emoji, temp, umid, chuva, ph, solos, ciclo, geada, zarc=(), ibge=None, perene=False):
    return {"emoji": emoji, "temp": temp, "umid": umid, "chuva": chuva, "ph": ph, "solos": solos,
            "ciclo": ciclo, "geada": geada, "zarc": list(zarc), "ibge": ibge, "perene": perene}


CULTURAS = {
    # ---- grãos e fibras ----
    "Milho":          _c("🌽", (18, 32), (50, 80), (100, 200), (5.5, 7.5), MA, 5, True,
                         ["Milho 1ª Safra", "Milho 2ª Safra"], (1612, 2711)),
    "Soja":           _c("🫘", (20, 30), (50, 85), (100, 200), (5.8, 7.0), MA, 4, True, ["Soja"], (1612, 2713)),
    "Feijão":         _c("🫘", (18, 28), (50, 80), (60, 150), (5.5, 7.0), MA, 3, True,
                         ["Feijão", "Feijão 2ª Safra", "Feijão Caupi"], (1612, 2702)),
    "Arroz":          _c("🌾", (20, 35), (70, 95), (150, 300), (5.0, 6.5), MA, 4, True, ["Arroz"], (1612, 2692)),
    "Trigo":          _c("🌾", (10, 24), (40, 85), (40, 160), (5.5, 7.5), MA, 4, False, ["Trigo"], (1612, 2716)),
    "Aveia":          _c("🌾", (8, 22), (50, 88), (40, 170), (5.0, 7.0), MA, 4, False, ["Aveia"], (1612, 2693)),
    "Cevada":         _c("🌾", (8, 22), (45, 85), (40, 150), (6.0, 7.5), MA, 4, False,
                         ["Cevada Cervejeira", "Cevada Grãos"], (1612, 2699)),
    "Sorgo":          _c("🌾", (20, 34), (40, 80), (50, 150), (5.5, 7.5), TODOS, 4, True,
                         ["Sorgo Granífero", "Sorgo Granífero 2ª Safra"], (1612, 2714)),
    "Milheto":        _c("🌾", (20, 34), (35, 80), (30, 120), (5.0, 7.5), TODOS, 3, True, ["Milheto"]),
    "Algodão":        _c("☁️", (22, 32), (40, 75), (50, 150), (5.5, 7.5), MA, 6, True,
                         ["Algodão Herbáceo"], (1612, 2689)),
    "Girassol":       _c("🌻", (18, 30), (40, 75), (50, 130), (5.7, 7.5), MA, 4, False, ["Girassol"], (1612, 109179)),
    "Amendoim":       _c("🥜", (20, 32), (50, 80), (60, 150), (5.5, 7.0), AM, 4, True, ["Amendoim"], (1612, 2691)),
    "Canola":         _c("🌼", (10, 22), (50, 88), (40, 160), (5.5, 7.5), MA, 4, False, ["Canola"], (1612, 83384)),
    "Gergelim":       _c("🌱", (22, 33), (40, 75), (40, 120), (5.5, 7.5), MA, 4, True, ["Gergelim"], (1612, 83383)),
    # ---- raízes, cana e hortaliças ----
    "Mandioca":       _c("🥔", (20, 32), (50, 90), (80, 200), (4.5, 7.0), AM, 8, True,
                         ["Mandioca (aipim, macaxeira)"], (1612, 2708)),
    "Cana-de-açúcar": _c("🎋", (22, 34), (60, 90), (100, 250), (5.5, 7.5), MA, 4, True,
                         ["Cana-de-Açúcar (açúcar e álcool)"], (1612, 2696), perene=True),
    "Batata":         _c("🥔", (12, 22), (60, 85), (60, 130), (5.0, 6.5), AM, 4, True,
                         ["Batata Mesa", "Batata Indústria"], (1612, 2695)),
    "Tomate":         _c("🍅", (18, 28), (50, 75), (50, 120), (5.5, 7.0), (MEDIO,), 4, True,
                         ["Tomate industrial"], (1612, 2715)),
    "Cebola":         _c("🧅", (13, 25), (50, 80), (40, 100), (6.0, 7.0), (MEDIO,), 4, False,
                         ["Cebola", "Cebola Plantio com Bulbinho"], (1612, 2697)),
    "Alface":         _c("🥬", (12, 22), (60, 80), (40, 100), (6.0, 7.0), (MEDIO,), 2, False, [], (1612, 83375)),
    "Melancia":       _c("🍉", (21, 32), (50, 75), (40, 120), (5.5, 7.0), AM, 3, True, ["Melancia"], (1612, 2709)),
    # ---- frutas e perenes (o ciclo é o pegamento da muda) ----
    "Café":           _c("☕", (18, 24), (60, 85), (100, 200), (5.0, 6.5), MA, 4, True,
                         ["Café Arábica", "Café Canéfora"], (1613, 2723), perene=True),
    "Banana":         _c("🍌", (22, 32), (60, 90), (100, 220), (5.5, 7.0), MA, 4, True,
                         ["Banana Prata", "Banana Cavendish", "Banana Maçã"], (1613, 2720), perene=True),
    "Laranja":        _c("🍊", (18, 30), (50, 85), (60, 180), (5.5, 7.0), AM, 4, True, ["Laranja"], (1613, 2733),
                         perene=True),
    "Manga":          _c("🥭", (21, 33), (40, 80), (30, 150), (5.5, 7.5), TODOS, 4, True, ["Manga"], (1613, 2737),
                         perene=True),
    "Mamão":          _c("🍈", (22, 33), (60, 90), (80, 200), (5.5, 6.7), AM, 4, True, ["Mamão"], (1613, 2736),
                         perene=True),
    "Maracujá":       _c("🌺", (21, 32), (60, 85), (60, 170), (5.0, 6.5), MA, 4, True, ["Maracujá"], (1613, 2738),
                         perene=True),
    "Abacaxi":        _c("🍍", (22, 32), (60, 90), (60, 150), (4.5, 5.5), AM, 4, True, ["Abacaxi"], (1612, 2688),
                         perene=True),
    "Uva":            _c("🍇", (15, 30), (40, 75), (30, 120), (5.5, 7.0), (MEDIO,), 4, False,
                         ["Uva Mesa", "Uva Industrial"], (1613, 2748), perene=True),
    "Maçã":           _c("🍎", (8, 24), (50, 85), (60, 150), (5.5, 6.5), MA, 4, False, ["Maçã"], (1613, 2735),
                         perene=True),
    "Cacau":          _c("🍫", (22, 32), (70, 95), (120, 250), (5.0, 7.0), MA, 4, True, ["Cacau", "Cacau SAF"],
                         (1613, 2722), perene=True),
}

# O solo pesa menos que o clima: pH dá para corrigir e a textura só atrapalha um pouco
PERDA_POR_PONTO_PH = 0.10   # -10% da nota por ponto de pH fora da faixa...
PERDA_MAXIMA_PH = 0.20      # ...até no máximo -20%
PERDA_TEXTURA = 0.10        # -10% se o tipo de solo não é o preferido
PESO_PLANTIO = 2            # o mês do plantio (germinação/pegamento) vale o dobro dos outros
# Teto da nota: com algo fora do ideal a cultura não pode ser "Ótima"; muito fora, vira "Evitar"
TETO_BOA, TETO_EVITAR = 84, 59


def nota_faixa(valor, faixa):
    """1.0 dentro da faixa; cai aos poucos quanto mais longe dela."""
    minimo, maximo = faixa
    if minimo <= valor <= maximo:
        return 1.0
    largura = maximo - minimo
    distancia = (minimo - valor) if valor < minimo else (valor - maximo)
    return max(0.0, 1 - distancia / largura)


def nota_agua(agua, faixa):
    """Falta de água pesa na proporção do que falta (20 de 40 mm = 0,5); excesso pesa a metade disso,
    porque solo drenado escoa o que sobra (só chuva muito acima do máximo vira problema sério)."""
    minimo, maximo = faixa
    if agua < minimo:
        return max(agua, 0) / minimo
    if agua > maximo:
        return max(0.0, 1 - (agua - maximo) / (2 * maximo))
    return 1.0


def agua_util(nome, chuva, guardada):
    """Chuva + água guardada no solo, sem passar do que a planta usa
    (o solo ajuda quando falta chuva, mas não conta como 'chuva demais')."""
    return min(chuva + guardada, max(chuva, CULTURAS[nome]["chuva"][1]))


def fator_solo(nome, solo):
    """Multiplicador de 0,7 a 1,0 pelo pH e pela textura do solo."""
    if not solo:
        return 1.0
    c = CULTURAS[nome]
    ph_min, ph_max = c["ph"]
    fora = max(ph_min - solo["ph"], solo["ph"] - ph_max, 0)
    fator = 1 - min(fora * PERDA_POR_PONTO_PH, PERDA_MAXIMA_PH)
    if solo["textura"] not in c["solos"]:
        fator -= PERDA_TEXTURA
    return fator


def meses_do_ciclo(nome, mes):
    return [(mes + i) % 12 for i in range(CULTURAS[nome]["ciclo"])]


def _juntar_meses(meses):
    return ", ".join(NOMES_MES[m] for m in meses)


def avaliar_cultura(nome, mes, clima, solo=None, guardadas=None, geada=None):
    """Nota (0-100) e motivos de plantar `nome` no mês `mes`, olhando o ciclo inteiro.

    clima: 12 tuplas (temp, umid, chuva), uma por mês
    guardadas: 12 valores de água guardada no solo (mm)   geada: 12 chances de geada (0 a 1)
    """
    c = CULTURAS[nome]
    guardadas = guardadas or [0] * 12
    meses = meses_do_ciclo(nome, mes)
    pesos = [PESO_PLANTIO] + [1] * (len(meses) - 1)
    if c["perene"]:
        # perene fica anos no campo: os meses de pegamento contam metade, o ano inteiro a outra metade
        pesos = [p * 12 / sum(pesos) for p in pesos] + [1] * 12
        meses = meses + [(mes + len(meses) + i) % 12 for i in range(12)]
    soma = {"temp": 0.0, "umid": 0.0, "agua": 0.0}
    problemas = {}  # texto do problema -> meses em que acontece

    # balanço de água simples: o solo começa com a água do mês do plantio, a planta gasta
    # o que precisa e só a chuva repõe (sem passar do que o solo consegue guardar)
    capacidade = max(guardadas)
    estoque = guardadas[mes]
    consumo = c["chuva"][0]

    agua_por_mes = []  # nota da água em cada mês do ciclo (uma seca forte no meio do ciclo perde a safra)
    for i, (m, peso) in enumerate(zip(meses, pesos)):
        temp, umid, chuva = clima[m]
        agua = agua_util(nome, chuva, estoque)
        estoque = min(max(estoque + chuva - consumo, 0), capacidade)
        s_agua = nota_agua(agua, c["chuva"])
        s_temp, s_umid = nota_faixa(temp, c["temp"]), nota_faixa(umid, c["umid"])
        if i < c["ciclo"]:
            agua_por_mes.append(s_agua)
        soma["temp"] += s_temp * peso
        soma["umid"] += s_umid * peso
        soma["agua"] += s_agua * peso
        # só vira motivo o que pesa na nota (desvios pequenos, abaixo de 10%, não aparecem)
        leve = 0.9
        for cond, texto in ((temp < c["temp"][0] and s_temp < leve, "frio demais"),
                            (temp > c["temp"][1] and s_temp < leve, "quente demais"),
                            (umid < c["umid"][0] and s_umid < leve, "ar seco"),
                            (umid > c["umid"][1] and s_umid < leve, "ar úmido demais"),
                            (agua < c["chuva"][0] and s_agua < leve, "pouca chuva (irrigar)"),
                            (agua >= c["chuva"][0] > chuva and nota_agua(chuva, c["chuva"]) < leve,
                             "pouca chuva, mas o solo guarda água"),
                            (chuva > c["chuva"][1] and s_agua < leve, "chuva demais")):
            if cond and m not in problemas.setdefault(texto, []):
                problemas[texto].append(m)
    problemas = {k: sorted(v, key=lambda m: (m - mes) % 12) for k, v in problemas.items() if v}

    criterios = [v / sum(pesos) for v in soma.values()]
    pior_criterio = min(criterios)
    # a média dos 3 critérios, puxada para baixo pelo pior deles (um problema sério não some na média)
    nota = sum(criterios) / 3 * (0.6 + 0.4 * pior_criterio) * fator_solo(nome, solo)

    # geada: usa a pior chance entre os meses do ciclo (o ano todo, se for perene)
    chance_geada = 0.0
    if geada and c["geada"]:
        pior = max(set(meses), key=lambda m: geada[m])
        chance_geada = geada[pior]
        if chance_geada >= 0.05:
            nota *= 1 - min(chance_geada, 0.6)
            problemas[f"risco de geada ({chance_geada:.0%} dos anos)"] = [pior]

    nota = round(nota * 100)
    # perenes têm raízes fundas e passam pela seca do ano: para elas vale a média; nas anuais, o pior mês
    seca = 1.0 if c["perene"] else min(agua_por_mes)
    if pior_criterio < 0.6 or chance_geada >= 0.3 or seca < 0.35:
        nota = min(nota, TETO_EVITAR)
    elif pior_criterio < 0.9 or chance_geada >= 0.1 or seca < 0.7:
        nota = min(nota, TETO_BOA)

    avisos = [f"{texto} em {_juntar_meses(ms)}" for texto, ms in problemas.items()]
    if solo:
        if solo["ph"] < c["ph"][0]: avisos.append("solo ácido (corrigir com calcário)")
        if solo["ph"] > c["ph"][1]: avisos.append("solo alcalino demais")
        if solo["textura"] not in c["solos"]: avisos.append(f"solo {solo['textura'].lower()} não é o ideal")
    if not avisos:
        avisos.append("clima e solo ideais no ciclo todo" if solo else "clima ideal no ciclo todo")
    return nota, avisos


def ranking(mes, clima, solo=None, guardadas=None, geada=None):
    """[(cultura, nota, motivos)] da melhor para a pior."""
    lista = [(nome, *avaliar_cultura(nome, mes, clima, solo, guardadas, geada)) for nome in CULTURAS]
    return sorted(lista, key=lambda x: x[1], reverse=True)


def descrever_ciclo(nome, mes):
    c = CULTURAS[nome]
    meses = meses_do_ciclo(nome, mes)
    fim = NOMES_MES[meses[-1]]
    if c["perene"]:
        return f"perene · pegamento da muda até {fim}"
    return f"ciclo de ~{c['ciclo']} meses · colheita por volta de {fim}"


def rotulo(nota):
    if nota >= 85:
        return "✅ Ótima"
    if nota >= 60:
        return "🟡 Boa"
    return "❌ Evitar"


def cor(nota):
    if nota >= 85:
        return "#2e9e44"
    if nota >= 60:
        return "#f2c230"
    return "#d64541"


# ---------------------------------------------------------------------------------------------
# Como teria sido nos anos passados
# ---------------------------------------------------------------------------------------------
LIMITE_GEADA_ANO = 2.0  # °C: mínima do mês a 2 m que já costuma dar geada no chão


def testar_anos(nome, mes, historico, normal, solo=None, guardadas=None):
    """Nota de ter plantado `nome` em `mes` em cada ano do histórico da NASA.

    historico: DataFrame (ano, mes 1-12, temp, umid, chuva, tmin)   normal: 12 tuplas do ano normal
    Usa o clima de verdade de cada mês do ciclo (virando o ano quando precisa) e conta como geada
    o mês daquele ano em que a mínima ficou ≤ 2 °C. Retorna [(ano, nota, motivos)].
    """
    c = CULTURAS[nome]
    tabela = {(int(r.ano), int(r.mes) - 1): r for r in historico.itertuples()}
    n_meses = min(c["ciclo"] + (12 if c["perene"] else 0), 12)
    resultados = []
    for ano in sorted({a for a, _ in tabela}):
        clima = list(normal)
        geada = [0.0] * 12
        completo = True
        for k in range(n_meses):
            m = (mes + k) % 12
            r = tabela.get((ano + (mes + k) // 12, m))
            if r is None:
                completo = False
                break
            clima[m] = (float(r.temp), float(r.umid), float(r.chuva))
            if r.tmin is not None and r.tmin == r.tmin and r.tmin <= LIMITE_GEADA_ANO:
                geada[m] = 1.0
        if not completo:
            continue
        nota, motivos = avaliar_cultura(nome, mes, clima, solo, guardadas, geada)
        motivos = [m.replace("risco de geada (100% dos anos)", "geada") for m in motivos]
        resultados.append((ano, nota, motivos))
    return resultados


# ---------------------------------------------------------------------------------------------
# Safra + safrinha
# ---------------------------------------------------------------------------------------------
def mes_da_colheita(nome, mes):
    """Mês (0-11) logo depois do fim do ciclo: quando a área fica livre para a próxima cultura."""
    return (mes + CULTURAS[nome]["ciclo"]) % 12


CICLO_MAX_SAFRINHA = 5  # meses: 2ª safra é de ciclo curto (milho, feijão, sorgo...)


def segunda_safra(principal, mes, clima, solo=None, guardadas=None, geada=None):
    """Culturas anuais de ciclo curto para plantar logo depois de colher a `principal`.

    Retorna (mes_plantio_2, [(cultura, nota, motivos, cabe_no_ano)]) da melhor para a pior;
    cabe_no_ano = as duas safras somadas cabem em 12 meses.
    """
    m2 = mes_da_colheita(principal, mes)
    lista = []
    for nome, c in CULTURAS.items():
        if c["perene"] or nome == principal or c["ciclo"] > CICLO_MAX_SAFRINHA:
            continue
        nota, motivos = avaliar_cultura(nome, m2, clima, solo, guardadas, geada)
        cabe = CULTURAS[principal]["ciclo"] + c["ciclo"] <= 12
        lista.append((nome, nota, motivos, cabe))
    lista.sort(key=lambda x: (x[3], x[1]), reverse=True)
    return m2, lista
