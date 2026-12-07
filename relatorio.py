"""Relatório em PDF da recomendação, sem bibliotecas extras.

Gera o PDF "na mão" (texto em Helvetica, retângulos coloridos), suficiente para um relatório
de 1 a 3 páginas que o agricultor leva ao agrônomo ou ao banco.
"""
import unicodedata
from datetime import datetime

LARGURA, ALTURA = 595, 842  # A4 em pontos
MARGEM = 40

# Larguras dos caracteres da Helvetica (milésimos do tamanho da letra), ASCII 32 a 126
_LARG = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_TROCAS = {"≥": ">=", "≤": "<=", "−": "-", "→": "->", "▲": "+", "▼": "-", "’": "'", "“": '"', "”": '"'}


def limpar(texto):
    """Só caracteres que a Helvetica do PDF conhece (sem emojis)."""
    texto = "".join(_TROCAS.get(ch, ch) for ch in str(texto))
    saida = []
    for ch in texto:
        try:
            ch.encode("cp1252")
            saida.append(ch)
        except UnicodeEncodeError:
            pass
    return "".join(saida).strip()


def largura_texto(texto, tamanho, negrito=False):
    total = 0
    for ch in texto:
        base = unicodedata.normalize("NFD", ch)[0]
        o = ord(base)
        total += _LARG[o - 32] if 32 <= o <= 126 else 556
    return total * tamanho / 1000 * (1.06 if negrito else 1)


def _rgb(cor):
    cor = cor.lstrip("#")
    return " ".join(f"{int(cor[i:i + 2], 16) / 255:.3f}" for i in (0, 2, 4))


class PDF:
    def __init__(self):
        self.paginas = []
        self.nova_pagina()

    def nova_pagina(self):
        self.atual = []
        self.paginas.append(self.atual)
        self.y = MARGEM

    def texto(self, x, y, texto, tamanho=10, negrito=False, cor="#1F2A1F"):
        t = limpar(texto).encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        self.atual.append(f"BT {_rgb(cor)} rg /F{2 if negrito else 1} {tamanho} Tf "
                          f"{x:.1f} {ALTURA - y:.1f} Td (".encode() + t + b") Tj ET")

    def retangulo(self, x, y, w, h, cor):
        self.atual.append(f"{_rgb(cor)} rg {x:.1f} {ALTURA - y - h:.1f} {w:.1f} {h:.1f} re f".encode())

    def quebrar(self, texto, largura, tamanho, negrito=False):
        linhas, linha = [], ""
        for palavra in limpar(texto).split():
            teste = f"{linha} {palavra}".strip()
            if largura_texto(teste, tamanho, negrito) <= largura or not linha:
                linha = teste
            else:
                linhas.append(linha)
                linha = palavra
        return linhas + ([linha] if linha else [])

    def espaco(self, altura):
        """Garante espaço na página; se não houver, começa outra."""
        if self.y + altura > ALTURA - MARGEM - 20:
            self.nova_pagina()

    def paragrafo(self, texto, tamanho=10, negrito=False, cor="#1F2A1F", x=MARGEM, largura=None,
                  entre_linhas=1.35):
        largura = largura or (LARGURA - 2 * MARGEM)
        for linha in self.quebrar(texto, largura, tamanho, negrito):
            self.espaco(tamanho * entre_linhas)
            self.texto(x, self.y + tamanho, linha, tamanho, negrito, cor)
            self.y += tamanho * entre_linhas

    def secao(self, titulo):
        self.espaco(40)
        self.y += 10
        self.texto(MARGEM, self.y + 11, titulo.upper(), 9.5, True, "#2E7D32")
        self.retangulo(MARGEM, self.y + 15, LARGURA - 2 * MARGEM, 0.8, "#C9D6C5")
        self.y += 24

    def gerar(self):
        objetos = []

        def obj(conteudo):
            objetos.append(conteudo)
            return len(objetos)

        f1 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        f2 = obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        id_paginas = len(objetos) + 1 + 2 * len(self.paginas)  # o objeto "Pages" vem depois das páginas
        kids = []
        total = len(self.paginas)
        for n, comandos in enumerate(self.paginas, 1):
            rodape = (f"BT 0.45 0.5 0.45 rg /F1 8 Tf {MARGEM} 22 Td (Painel do Agricultor - pagina {n} de {total})"
                      f" Tj ET").encode()
            fluxo = b"\n".join(comandos + [rodape])
            c = obj(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
            kids.append(obj(f"<< /Type /Page /Parent {id_paginas} 0 R /MediaBox [0 0 {LARGURA} {ALTURA}] "
                            f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> /Contents {c} 0 R >>".encode()))
        obj(f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {total} >>".encode())
        catalogo = obj(f"<< /Type /Catalog /Pages {id_paginas} 0 R >>".encode())

        saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        posicoes = []
        for i, conteudo in enumerate(objetos, 1):
            posicoes.append(len(saida))
            saida += f"{i} 0 obj\n".encode() + conteudo + b"\nendobj\n"
        xref = len(saida)
        saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
        saida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posicoes)
        saida += f"trailer\n<< /Size {len(objetos) + 1} /Root {catalogo} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(saida)


def gerar_relatorio(d):
    """d: dicionário montado pelo app.py com local, mês, clima, solo, água, culturas, zarc etc."""
    pdf = PDF()
    # ---- faixa do topo ----
    pdf.retangulo(0, 0, LARGURA, 92, "#1F5E24")
    pdf.texto(MARGEM, 30, "PAINEL DO AGRICULTOR - RECOMENDAÇÃO DE PLANTIO", 8.5, True, "#CFE3CF")
    pdf.texto(MARGEM, 56, d["local"], 20, True, "#FFFFFF")
    pdf.texto(MARGEM, 76, f"Plantio em {d['mes']} · {d['tipo_ano']} · gerado em "
                          f"{datetime.now():%d/%m/%Y %H:%M}", 9.5, False, "#E8F2E8")
    pdf.y = 108
    pdf.paragrafo(f"Coordenadas: {d['coordenadas']}" + (f" · Área: {d['area']}" if d.get("area") else ""),
                  9, cor="#5E6B5E")
    if d.get("enso"):
        pdf.paragrafo(d["enso"], 9, cor="#5E6B5E")

    # ---- clima, solo e água ----
    pdf.secao("Clima, solo e água no mês do plantio")
    colunas = [(MARGEM, d["indicadores"][:3]), (MARGEM + 260, d["indicadores"][3:])]
    y0 = pdf.y
    for x, itens in colunas:
        pdf.y = y0
        for rotulo, valor in itens:
            pdf.texto(x, pdf.y + 10, rotulo, 9.5, False, "#5E6B5E")
            pdf.texto(x + 110, pdf.y + 10, valor, 10, True)
            pdf.y += 16
    pdf.y = y0 + 16 * max(len(c[1]) for c in colunas) + 4
    for aviso in d.get("avisos_solo_agua", []):
        pdf.paragrafo(aviso, 9.5)

    # ---- culturas ----
    pdf.secao("Melhores culturas pelo clima e solo (ciclo inteiro)")
    for nome, nota, situacao, motivos, extra in d["culturas"]:
        linhas_motivo = pdf.quebrar(motivos, LARGURA - 2 * MARGEM - 150, 8.5)
        pdf.espaco(22 + 11 * len(linhas_motivo))
        pdf.texto(MARGEM, pdf.y + 10, nome, 10.5, True)
        pdf.retangulo(MARGEM + 150, pdf.y + 3, 120, 7, "#EDF1EB")
        pdf.retangulo(MARGEM + 150, pdf.y + 3, 120 * nota / 100, 7, d["cor"](nota))
        pdf.texto(MARGEM + 278, pdf.y + 10, f"{nota}%  {situacao}", 9.5, True)
        if extra:
            pdf.texto(MARGEM + 380, pdf.y + 10, extra, 8.5, False, "#5E6B5E")
        pdf.y += 14
        for linha in linhas_motivo:
            pdf.texto(MARGEM + 150, pdf.y + 9, linha, 8.5, False, "#5E6B5E")
            pdf.y += 11
        pdf.y += 5

    # ---- ZARC ----
    if d.get("zarc"):
        pdf.secao(f"Zoneamento oficial (ZARC) - {d['zarc_titulo']}")
        pdf.texto(MARGEM, pdf.y + 9, "Cultura", 8.5, True, "#5E6B5E")
        pdf.texto(MARGEM + 190, pdf.y + 9, "Risco de perda", 8.5, True, "#5E6B5E")
        pdf.texto(MARGEM + 300, pdf.y + 9, "Datas no mês", 8.5, True, "#5E6B5E")
        pdf.y += 15
        for cultura, risco, datas in d["zarc"]:
            pdf.espaco(14)
            pdf.texto(MARGEM, pdf.y + 9, cultura, 9.5)
            pdf.texto(MARGEM + 190, pdf.y + 9, risco, 9.5)
            pdf.texto(MARGEM + 300, pdf.y + 9, datas, 9.5)
            pdf.y += 14
        pdf.paragrafo("Plantar dentro da janela do ZARC é exigido para o seguro rural (Proagro) e o crédito.",
                      8.5, cor="#5E6B5E")

    # ---- avisos ----
    pdf.secao("Fontes e avisos")
    pdf.paragrafo("Fontes: NASA POWER (clima, umidade do solo, geada), ECMWF/Open-Meteo (previsão), NOAA "
                  "(El Niño/La Niña), ISRIC SoilGrids (solo), ZARC - MAPA/Embrapa (zoneamento), IBGE "
                  "(produtividade e municípios).", 8.5, cor="#5E6B5E")
    pdf.paragrafo("Esta é uma orientação geral baseada em médias e modelos. Confirme com um agrônomo, faça a "
                  "análise de solo da propriedade e consulte a portaria do ZARC do seu ciclo e solo.",
                  8.5, cor="#5E6B5E")
    return pdf.gerar()
