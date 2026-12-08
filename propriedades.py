"""Propriedades salvas pelo agricultor — guardadas SÓ no navegador de quem usa (localStorage).

Nada vai para o servidor: no site publicado, cada pessoa vê apenas as propriedades salvas no
próprio aparelho, e "Apagar meus dados" limpa tudo. (LGPD: minimização e segurança dos dados.)

Formato: {nome: {"ponto": [lat, lon], "nome_local": str, "contorno": [[lat, lon], ...] | None,
                 "analise_solo": dict | None}}
"""
import time

import streamlit as st

CHAVE = "painel_agricultor_propriedades"
LIMITE = 50  # propriedades por aparelho

_JS = """
export default function(component) {
    const { data, setStateValue } = component;
    const CHAVE = '%CHAVE%';
    let salvas = {};
    try { salvas = JSON.parse(localStorage.getItem(CHAVE) || '{}') || {}; } catch (e) { salvas = {}; }

    // cada ordem do Python tem um número; a mesma ordem nunca é aplicada duas vezes
    const ordem = data && data.ordem;
    const ultima = sessionStorage.getItem(CHAVE + ':ultima');
    if (ordem && String(ordem.id) !== ultima) {
        if (ordem.acao === 'salvar' && ordem.nome) salvas[ordem.nome] = ordem.dados;
        if (ordem.acao === 'excluir') delete salvas[ordem.nome];
        if (ordem.acao === 'apagar_tudo') salvas = {};
        try {
            if (Object.keys(salvas).length) localStorage.setItem(CHAVE, JSON.stringify(salvas));
            else localStorage.removeItem(CHAVE);
        } catch (e) { /* armazenamento cheio ou bloqueado: segue sem salvar */ }
        sessionStorage.setItem(CHAVE + ':ultima', String(ordem.id));
    }
    // só avisa o Python quando mudou (evita recarregar a página à toa)
    const texto = JSON.stringify(salvas);
    if (window.__painelSalvasEnviadas !== texto) {
        window.__painelSalvasEnviadas = texto;
        setStateValue('salvas', salvas);
    }
}
""".replace("%CHAVE%", CHAVE)

_COMPONENTE = st.components.v2.component("propriedades_no_aparelho", js=_JS)


def sincronizar():
    """Monta o componente (invisível) e devolve as propriedades salvas neste aparelho."""
    resultado = _COMPONENTE(key="props_aparelho", data={"ordem": st.session_state.get("ordem_props")},
                            on_salvas_change=lambda: None, height=0)
    salvas = resultado.salvas if isinstance(resultado.salvas, dict) else {}
    st.session_state.salvas_aparelho = salvas
    return salvas


def _ordem(acao, nome=None, dados=None):
    st.session_state.ordem_props = {"id": time.time_ns(), "acao": acao, "nome": nome, "dados": dados}


def salvar(nome, ponto, nome_local, contorno=None, analise_solo=None):
    _ordem("salvar", nome, {"ponto": [round(ponto[0], 5), round(ponto[1], 5)], "nome_local": nome_local,
                            "contorno": [list(p) for p in contorno] if contorno else None,
                            "analise_solo": analise_solo})


def excluir(nome):
    _ordem("excluir", nome)


def apagar_tudo():
    _ordem("apagar_tudo")
