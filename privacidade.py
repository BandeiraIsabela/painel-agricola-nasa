"""Aviso de privacidade (LGPD, Lei 13.709/2018, art. 9) e contato do responsável.

O contato vem de st.secrets["contato_privacidade"] (no Streamlit Cloud: Manage app → Settings →
Secrets), para não deixar e-mail pessoal no código público. Sem ele, aponta para o repositório.
"""
import streamlit as st

REPOSITORIO = "https://github.com/BandeiraIsabela/painel-agricola-nasa"
ATUALIZADO_EM = "dezembro de 2026"


def contato():
    try:
        valor = st.secrets.get("contato_privacidade")
    except Exception:  # sem arquivo de segredos
        valor = None
    return valor or f"pelo repositório do projeto: {REPOSITORIO}"


GPS_AVISO = ("Sua posição é usada só para mostrar os dados deste ponto. Ela não é guardada no servidor, "
             "e o link da página leva só a posição aproximada (~1 km).")


def aviso():
    """Texto completo do aviso, em markdown."""
    return f"""
**Quem é o responsável.** O Painel do Agricultor é um projeto de código aberto. Contato para
dúvidas e pedidos sobre seus dados: {contato()}.

**Quais dados usamos e para quê.**
- **Local** (cidade buscada, ponto clicado no mapa ou posição do GPS): só para buscar o clima, o
  solo, o zoneamento e a produção daquele lugar. O GPS só é usado quando você toca em
  *Usar minha localização* e o navegador pede a sua permissão (consentimento, LGPD art. 7º, I).
- **Contorno da propriedade e análise de solo** que você digitar: só para as contas da tela.
- Não pedimos nome, CPF, e-mail, telefone nem senha. Não há cadastro nem login.

**Onde ficam.**
- **No servidor: nada é gravado.** Os dados da sua visita ficam na memória enquanto a página está
  aberta e somem quando você fecha.
- **Propriedades salvas** ficam **só no seu aparelho** (armazenamento do navegador). Outra pessoa
  que abrir o painel não vê. Para apagar, use *Apagar meus dados deste aparelho*, aqui embaixo.
- As respostas dos serviços públicos (clima, solo etc.) ficam em cache na memória do servidor por
  até 30 dias, ligadas só às **coordenadas aproximadas** do ponto, sem dizer quem pediu.
- O endereço da página e o link compartilhável levam a posição **arredondada (~1 km)**.

**Com quem compartilhamos.** Para mostrar os dados, as **coordenadas aproximadas** do ponto são
enviadas a serviços públicos de dados: NASA (POWER e MODIS), Open-Meteo (previsões), ISRIC
(SoilGrids), IBGE, OpenStreetMap (busca de cidade e município), NOAA e Conab. O mapa é carregado
dos servidores do OpenStreetMap e da Esri (imagens de satélite), que recebem o endereço IP do seu
navegador, como em qualquer site com mapa. O site é hospedado no Streamlit Community Cloud
(Snowflake), que mantém registros técnicos de acesso. Alguns desses serviços ficam fora do Brasil
(transferência internacional, LGPD art. 33). Não vendemos nem usamos dados para propaganda.

**Cookies.** O painel não usa cookies de propaganda nem de rastreamento, e a coleta de estatísticas
de uso do Streamlit está desligada.

**Seus direitos (LGPD art. 18).** Você pode pedir confirmação, acesso, correção ou eliminação dos
seus dados e revogar o consentimento do GPS a qualquer momento: no navegador (cadeado ao lado do
endereço → Localização) e com o botão abaixo. Como nada fica guardado no servidor, apagar os dados do
aparelho já remove tudo. Você também pode reclamar à ANPD (Autoridade Nacional de Proteção de Dados).

**Segurança.** Conexão sempre criptografada (https), textos vindos de links passam por limpeza
antes de aparecer na tela e o painel não guarda senha nem documento.

*Atualizado em {ATUALIZADO_EM}.*
"""
