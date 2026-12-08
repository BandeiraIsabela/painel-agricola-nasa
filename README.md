# 🌱 Painel do Agricultor

Painel em **Python + Streamlit** com mapa 2D que ajuda o agricultor a decidir **o que plantar e quando**. Ele junta fontes públicas do Brasil e do mundo:

| Fonte | O que traz |
|---|---|
| 🛰️ **NASA POWER** | Temperatura, umidade, chuva e temperatura mínima de qualquer ponto do planeta (médias e histórico mês a mês desde 1981), umidade do solo nas raízes e dados para estimar a evaporação |
| 📡 **ECMWF SEAS5** (via Open-Meteo) | Previsão de chuva e temperatura para os próximos ~6 meses |
| 🌦️ **Open-Meteo** (previsão do tempo) | Chuva, temperatura e umidade do solo dia a dia: 7 dias atrás e 16 à frente |
| 🌊 **NOAA (índice ONI)** | Se o ano é de El Niño, La Niña ou neutro, e a situação atual do Pacífico |
| 🟫 **ISRIC SoilGrids** | Tipo de solo (argila, areia, silte), pH e matéria orgânica, em mapa mundial de 250 m |
| 🏛️ **ZARC – MAPA/Embrapa** | Zoneamento oficial: janelas de plantio e risco de perda por município (exigido para o Proagro e o crédito rural) |
| 📊 **IBGE** | Produtividade, área colhida e valor da produção de cada lavoura por município (Produção Agrícola Municipal) e contornos dos municípios |
| 💰 **Conab** | Custo de produção por hectare (dados abertos, por cultura e estado) |
| 🌿 **NASA MODIS** | NDVI: o quanto a vegetação está verde, medido por satélite a cada 16 dias (pixel de 250 m) |
| 🗺️ **OpenStreetMap** | Busca por cidade, descoberta do município (código IBGE) e mapa de ruas |

Foi feito para ser **simples**: o agricultor marca o local, escolhe o mês e o painel mostra as melhores culturas em linguagem do dia a dia.

---

## ✨ O que o painel faz

1. **Escolher o local**: procure a cidade, clique no mapa, abra uma **propriedade salva** ou toque em **📍 Usar minha localização**. Com o botão, o navegador pede permissão e usa o GPS do celular. O mapa já abre no satélite, pronto para desenhar a área em volta de você.
2. **Marcar a propriedade** (opcional):
   - ✏️ **Desenhar** no mapa de satélite, em forma livre ou retângulo;
   - 📏 **Digitar as medidas**: largura × comprimento em **metros**, ou a área em **hectares**.

   O painel mostra a área em **ha e m²** e o **perímetro**.
3. **Escolher o mês do plantio e o tipo de ano**:
   - 📡 **Previsão** (padrão): o modelo europeu ECMWF para os próximos ~6 meses;
   - **Ano normal**, 🔥 **El Niño** ou ❄️ **La Niña**: média dos anos com essa fase desde 1981.
4. **Ver o resultado**:
   - **Indicadores**: temperatura, umidade, chuva (com mini-gráfico dos 12 meses), tipo de solo, pH e quanta água falta no mês.
   - 🌦️ **Clima e solo**: as 5 melhores entre **31 culturas** (grãos, hortaliças, frutas e perenes). Cada card mostra o ciclo, os motivos ("pouca chuva (irrigar) em jul, ago", "risco de geada (30% dos anos) em jul", "solo ácido (corrigir com calcário)"...), o risco no ZARC e a **produtividade real do município** no IBGE.
   - 🏛️ **Zoneamento oficial (ZARC)**: culturas com plantio indicado no município naquele mês, com o **risco de perda** (20%, 30% ou 40%) e as datas. Dá para filtrar por sequeiro ou irrigado e por tipo de solo, que já vem preenchido com o que o SoilGrids encontrou.
   - 🗺️ **Mapa pintado**, em dois modos: **aptidão pelo clima** (quadrados de ~50 km) ou **ZARC** (cada município do estado pintado pelo risco oficial).
   - 🛡️ **Selo de seguro**: em cada cultura, se plantar naquele mês está **dentro do ZARC** (dá direito a Proagro, seguro rural com subsídio e crédito de custeio) ou fora.
   - Abaixo, uma **cultura em foco** (começa com a mais recomendada) alimenta 8 abas, que só carregam quando abertas:
     - 🗓️ **Plantar esta semana**: os próximos 16 dias, um a um, marcados como bom, atenção ou ruim para semear, com o motivo (solo seco, chuva forte, geada, fora do ZARC...).
     - 📅 **Calendário e anos passados**: a nota de plantar em cada mês; **em quantos dos anos desde 1981 teria dado certo** plantar em cada mês, ano a ano e com o motivo dos anos ruins; e a janela do ZARC.
     - 🔄 **Safra e safrinha**: depois de colher a cultura em foco, as melhores culturas para a **2ª safra**, com o ZARC e uma linha do tempo do ano da área.
     - 💰 **Produção e lucro**: rendimento do município (IBGE) e a conta da safra (produção, receita, sobra, lucro e ponto de equilíbrio), com preço do IBGE e custo da Conab já preenchidos, e o lucro num ano ruim.
     - 🟫 **Solo, água e geada**: composição do solo, balanço de chuva × evaporação, chance de geada em cada mês e um formulário para **digitar a análise de solo** da propriedade.
     - 🧪 **Calagem e adubação**: dose de calcário (saturação por bases ou alumínio) e adubação de reposição convertida em adubos (fórmula NPK, ureia e cloreto de potássio), em kg/ha, total e sacos.
     - 🌊 **Clima e previsão**: gráficos do ano, previsão mês a mês e comparação do clima em anos normais, de El Niño e de La Niña.
     - 🌿 **Satélite (NDVI)**: saúde da vegetação no ponto ou no centro da propriedade nos últimos 2 anos.
5. **Ações**:
   - 📄 **Relatório em PDF** da recomendação, para levar ao agrônomo ou ao banco;
   - 🔖 **Salvar a propriedade** (local, contorno e análise de solo), guardada só neste computador;
   - 🔗 **Link compartilhável**, que abre o painel no mesmo local e mês.

O layout se ajusta ao **celular**: indicadores em 2 colunas e calendário em 4. No celular o painel abre em **modo leve** (dá para ligar ou desligar na barra lateral): o mapa e os mini-gráficos só carregam quando o agricultor pede, para gastar menos internet.

### 📍 Cobertura
- **Clima, previsão, El Niño e geada**: qualquer ponto do mundo (resolução de cerca de 50 km).
- **Solo**: qualquer ponto com terra no mundo (250 m). Em áreas urbanas ou de água pode não haver dado, e o serviço do SoilGrids às vezes fica fora do ar. Nesses casos a nota usa só o clima e a água, e o agricultor pode digitar a análise de solo.
- **NDVI**: qualquer ponto do mundo (250 m). O serviço da NASA é lento (1 a 2 minutos), por isso só carrega quando o agricultor pede.
- **Busca por cidade, ZARC e IBGE**: municípios do Brasil. O ZARC cobre **todos os 5.571 municípios**, com 72 culturas, e cada cultura só aparece onde foi zoneada (maçã no Sul, dendê no Norte etc.).

---

## 📥 Como baixar e rodar

### 1. Pré-requisitos
- **Python 3.10 ou mais novo**: <https://www.python.org/downloads/>. No Windows, marque **"Add Python to PATH"** na instalação.
- **Internet**: o painel consulta NASA, ECMWF, NOAA, SoilGrids, IBGE e OpenStreetMap em tempo real.

### 2. Baixar o projeto

**Opção A, com Git:**
```bash
git clone https://github.com/BandeiraIsabela/painel-agricola-nasa.git
cd painel-agricola-nasa
```

**Opção B, sem Git:** na página do repositório no GitHub, clique em **Code → Download ZIP**, extraia o arquivo e abra a pasta no terminal.

### 3. Instalar as dependências
É recomendado criar um ambiente virtual:

```bash
python -m venv .venv
```
- Windows: `.venv\Scripts\activate`
- Linux/macOS: `source .venv/bin/activate`

```bash
pip install -r requirements.txt
```

### 4. Rodar
Dentro da pasta do projeto (assim o tema de `.streamlit/config.toml` é carregado):
```bash
streamlit run app.py
```
O navegador abre em <http://localhost:8501>.

> **Localização (GPS):** o navegador só libera a localização em endereço **seguro**: `https://` ou `localhost`. No próprio computador funciona. Para usar no celular, publique o painel com https (por exemplo, no Streamlit Community Cloud). Um endereço de rede local como `http://192.168.x.x:8501` não funciona. No computador, a posição vem da internet/Wi-Fi e pode errar por alguns quilômetros.

> O arquivo do ZARC (`dados/zarc.parquet`, cerca de 3 MB) **já vem no repositório**, então não é preciso baixar nada do Ministério para começar.

### 5. (Opcional) Atualizar o ZARC
Quando o Ministério da Agricultura publicar portarias novas:
```bash
python preparar_zarc.py
```
O script baixa a **Tábua de Risco** oficial (cerca de 1 GB, na pasta `dados_brutos/`, que não vai para o Git) e gera de novo o `dados/zarc.parquet`. Para forçar um download novo, apague antes a pasta `dados_brutos/`.

---

## 🗂️ Estrutura do projeto

```
painel-agricola-nasa/
├── app.py              # tela do painel (Streamlit)
├── estilo.css          # visual: cabeçalho, cards, calendário e ajustes para celular
├── .streamlit/config.toml  # tema (cores e fontes)
├── culturas.py         # 31 culturas: faixas, a nota, o teste nos anos passados e a 2ª safra
├── nasa.py             # NASA POWER (ponto, histórico, região, geada), previsão ECMWF e busca de cidades
├── enso.py             # El Niño / La Niña (índice ONI da NOAA)
├── solo.py             # solo (SoilGrids), água no solo e evaporação (NASA)
├── zarc.py             # leitura do ZARC, município do ponto, janelas de plantio e mapa do estado
├── preparar_zarc.py    # baixa e resume a Tábua de Risco do MAPA
├── ibge.py             # produtividade por município (SIDRA) e contornos dos municípios
├── satelite.py         # NDVI do MODIS (NASA)
├── tempo.py            # previsão do tempo de 16 dias e os dias bons para semear
├── economia.py         # custo de produção (Conab), receita, sobra e lucro
├── fertilidade.py      # calagem e adubação de reposição
├── relatorio.py        # relatório em PDF (gerado sem bibliotecas extras)
├── propriedades.py     # propriedades salvas só no navegador de quem usa (localStorage)
├── seguranca.py        # limpeza de textos e validação de coordenadas que vêm de links
├── privacidade.py      # aviso de privacidade (LGPD) mostrado no painel
├── propriedade.py      # área, perímetro e contorno da propriedade
├── dados/zarc.parquet  # ZARC resumido (gerado por preparar_zarc.py)
└── requirements.txt
```

---

## 🔬 Como os cálculos funcionam

**Nota de cada cultura (0 a 100%):**
- **Ciclo inteiro**: a nota olha todos os meses em que a lavoura fica no campo depois do plantio (milho ~5 meses, feijão ~3...). O mês do plantio vale o dobro. Nas **perenes** (café, frutas, cana), metade da nota é o pegamento da muda e metade é o **ano inteiro**, porque a planta passa por todas as estações.
- **Clima**: cada cultura tem uma faixa ideal de temperatura, umidade e água por mês (`culturas.py`). Dentro da faixa a nota é 100%, e ela cai quanto mais longe da faixa. Falta de água pesa na proporção do que falta; chuva acima da faixa pesa a metade disso (solo drenado escoa o excesso).
- **Água no solo**: o solo começa o ciclo com a água guardada no mês do plantio, a lavoura vai gastando e só a chuva repõe (um balanço simples). Assim, a água do solo não é contada duas vezes.
- **Geada**: para culturas sensíveis, a chance de geada é a fração dos anos (desde 1981) em que a temperatura mínima do mês ficou ≤ 2 °C. Ela reduz a nota.
- **Solo**: −10% por ponto de pH fora da faixa (no máximo −20%, porque o calcário corrige) e −10% se o tipo de solo não é o preferido.
- **Escala**: a média dos critérios é puxada para baixo pelo pior deles. Com algo relevante fora do ideal (um critério abaixo de 90%, um mês com seca forte ou geada em ≥ 10% dos anos), a cultura **não passa de "Boa" (84%)**. Com problema sério (abaixo de 60%, seca muito forte ou geada em ≥ 30% dos anos), vira **"Evitar"**. Só aparecem como motivo os desvios que pesam na nota.
- Classificação: ✅ Ótima (≥ 85%), 🟡 Boa (≥ 60%), ❌ Evitar.

**Solo e água:**
- **Textura** (média de 0 a 30 cm do SoilGrids), nos mesmos grupos do ZARC: Arenoso (< 15% de argila), Médio (15–35%) e Argiloso (> 35%).
- **Água guardada no solo** = capacidade do solo (Arenoso 40 mm, Médio 70 mm, Argiloso 100 mm) × umidade do solo nas raízes da NASA (`GWETROOT`, ajustada para descontar a água que a planta não consegue puxar).
- **Falta de água** no mês = evaporação (ET0 de Hargreaves, com temperatura, amplitude do dia e radiação da NASA) − chuva − água guardada.

**Previsão (ECMWF):** a anomalia prevista é aplicada sobre o clima normal da NASA: temperatura normal + anomalia; chuva normal × (chuva prevista ÷ normal do modelo). Meses fora do horizonte da previsão usam o ano normal.

**El Niño e La Niña:** o índice ONI da NOAA classifica cada mês desde 1950, pela regra oficial de 5 trimestres seguidos com anomalia ≥ +0,5 °C (El Niño) ou ≤ −0,5 °C (La Niña). O painel faz a média do histórico da NASA (desde 1981) só nos anos daquela fase.

**Mapa pintado:** na aptidão pelo clima, a diferença do tipo de ano (previsão ou El Niño) calculada no ponto escolhido é aplicada a toda a região, mês a mês, o que é uma aproximação. Ele usa só o clima, sem solo nem geada. No ZARC, cada município do estado recebe o menor risco do mês para a cultura, o manejo e o solo escolhidos.

**ZARC:** os CSVs oficiais trazem, para cada município, cultura, ciclo, solo e manejo, o risco nos 36 decêndios do ano. O painel usa a safra 2026/27, completa com a 2025/26 quando uma cultura ainda não saiu, e inclui perenes e olerícolas. Para cada município, cultura, manejo e solo, guarda o **menor** risco de cada decêndio, juntando os ciclos e os climas. O solo foi simplificado em 3 tipos: Arenoso (textura 1, AD1, AD2), Médio (2, AD3, AD4) e Argiloso (3, AD5, AD6).

**Produtividade (IBGE):** rendimento médio (kg/ha) e área colhida da Produção Agrícola Municipal, tabelas 1612 (lavouras temporárias) e 1613 (permanentes). Para grãos e café, também em sacas de 60 kg.

**Plantar esta semana:** um dia é **bom** para semear quando choveu pelo menos 20 mm nos 5 dias antes (solo úmido), não há chuva forte (≥ 30 mm) no dia nem no seguinte, a previsão traz pelo menos 10 mm na semana seguinte, não há geada nos 3 dias seguintes, a temperatura está na faixa da cultura e a data está na janela do ZARC (por decêndio). Faltando uma condição leve, vira **atenção**; uma grave, **ruim**.

**Anos passados:** para cada ano desde 1981, a nota usa o clima de verdade de cada mês do ciclo daquele ano (virando o ano quando precisa) e a geada que realmente aconteceu (mínima ≤ 2 °C). "Deu certo" = nota ≥ 60% (Boa ou Ótima). A água guardada no solo e o solo são os de um ano médio.

**Safra e safrinha:** a 2ª safra começa no mês seguinte ao fim do ciclo da 1ª e é avaliada como na recomendação principal, mas só entram as culturas anuais cujo ciclo cabe no ano junto com a 1ª.

**Produção e lucro:** produtividade = média dos últimos 5 anos do município (IBGE); preço = valor da produção ÷ quantidade produzida no último ano do IBGE (preço médio recebido pelo produtor); custo = Conab, levantamento mais recente do mesmo estado (ou a mediana do Brasil quando o estado não tem). **Sobra da safra** = receita − custo variável; **lucro** = receita − custo total (que inclui depreciação, terra e capital); **ponto de equilíbrio** = custo total ÷ preço. Todos os números podem ser trocados pelos da fazenda.

**Calagem:** saturação por bases, NC (t/ha) = CTC × (V2 − V1) ÷ PRNT, com V2 de referência por cultura (Boletim 100 IAC / Embrapa); ou alumínio, NC = Y × Al + (X − Ca − Mg), com Y = 1, 2 ou 3 conforme a textura e X = 2 (3 para café), corrigido pelo PRNT. Para 0 a 40 cm, a dose dobra.

**Adubação de reposição:** devolve o que a colheita leva embora (kg de N, P₂O₅ e K₂O por tonelada, médias Embrapa/IPNI) × produtividade esperada; com teor baixo no laudo a dose de P e K sobe 50%, médio 20% e alto cai pela metade. A fórmula NPK cobre o fósforo no plantio; ureia e cloreto de potássio completam o N e o K.

**Área da propriedade:** os pontos são projetados num plano local em metros e a área sai pela fórmula do laço (*shoelace*). O resultado é preciso para o tamanho de fazendas.

---

## 🔒 Privacidade e segurança (LGPD)

O painel segue a Lei Geral de Proteção de Dados (Lei 13.709/2018) e não guarda dados pessoais no servidor.

- **Aviso de privacidade** no próprio painel (botão *Privacidade e seus dados*). Ele diz quais dados são usados e para quê, onde ficam, com quem são compartilhados (incluindo a transferência internacional, art. 33), quais são os direitos do titular (art. 18) e como reclamar à ANPD.
- **Consentimento do GPS**: a posição só é lida quando a pessoa toca em *Usar minha localização*, e o navegador pede permissão antes.
- **Minimização**: não há cadastro, login nem cookies de rastreamento, e as estatísticas de uso do Streamlit estão desligadas. O endereço da página e os links levam a posição arredondada para 2 casas decimais (~1 km).
- **Propriedades salvas só no aparelho** (localStorage do navegador). Ninguém mais vê, e o botão *Apagar meus dados deste aparelho* limpa tudo.
- **Entrada validada**: nomes vindos de links passam por limpeza (sem HTML, links nem formatação), e coordenadas fora do globo são recusadas. O que vem do navegador é conferido antes de ser usado.
- **Configuração** (`.streamlit/config.toml`): erros não mostram detalhes internos, há proteção contra XSRF, upload limitado a 1 MB e mensagens limitadas a 50 MB.
- **Dependências** com versões mínimas que corrigem falhas conhecidas (pyarrow CVE-2023-47248; requests CVE-2024-35195 e CVE-2024-47081).

**Contato do responsável:** no Streamlit Cloud, em *Manage app → Settings → Secrets*, adicione:

```toml
contato_privacidade = "seu-email-de-contato@exemplo.com"
```

Sem isso, o aviso aponta para este repositório. O e-mail fica fora do código público.

---

## ⚠️ Avisos
- As faixas de clima, pH e ciclo de `culturas.py` são **valores de referência gerais** (agronomia brasileira e faixas da FAO/ECOCROP). Consulte um agrônomo ou a Embrapa da sua região.
- O solo do SoilGrids é uma estimativa por satélite e modelos: a **análise de solo** da propriedade é sempre mais precisa.
- Previsão sazonal mostra a **tendência** do mês, não o tempo de cada dia. Média de anos de El Niño ou La Niña **não é previsão**: serve como alerta.
- Para **seguro rural e crédito**, confira a **portaria do ZARC** do seu ciclo e solo exatos.
- A previsão da Open-Meteo é gratuita para **uso não comercial**.
- Calagem e adubação são **contas de referência** para planejar a compra; a recomendação final depende da tabela oficial do seu estado e de um agrônomo.
- Preço e custo mudam muito de uma fazenda para outra: use os do IBGE e da Conab como ponto de partida e troque pelos seus.

## 📚 Fontes
- NASA POWER: <https://power.larc.nasa.gov/>
- ECMWF SEAS5 via Open-Meteo: <https://open-meteo.com/en/docs/seasonal-forecast-api>
- NOAA CPC, índice ONI: <https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt>
- ISRIC SoilGrids: <https://soilgrids.org/> (API: <https://rest.isric.org/>)
- ZARC, Tábua de Risco (MAPA, dados abertos): <https://dados.agricultura.gov.br/dataset/tabua-de-risco-zoneamento-agricola-de-risco-climatico>
- IBGE, Produção Agrícola Municipal (SIDRA): <https://sidra.ibge.gov.br/pesquisa/pam/tabelas> e malhas: <https://servicodados.ibge.gov.br/api/docs/malhas>
- NASA MODIS NDVI (ORNL DAAC): <https://modis.ornl.gov/data/modis_webservice.html>
- Open-Meteo, previsão do tempo: <https://open-meteo.com/en/docs>
- Conab, custos de produção: <https://portaldeinformacoes.conab.gov.br/custos-de-producao.html>
- OpenStreetMap / Nominatim: <https://nominatim.openstreetmap.org/>
- Imagens de satélite: Esri World Imagery
