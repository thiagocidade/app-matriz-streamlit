import streamlit as st
import pandas as pd
from core.calc_indicadores import (
    calc_taxa_evasao,
    calc_eficiencia_academica,
    calc_rap,
    calc_taxa_ocupacao,
    calc_indice_verticalizacao,
)
from core.formatters import pct, fnum

st.set_page_config(page_title="Indicadores Acadêmicos", layout="wide")

st.title("Bloco 2 — Indicadores Acadêmicos (microdados)")
st.caption("Taxa de evasão, eficiência acadêmica, RAP, taxa de ocupação e índice de verticalização (proxy).")

df_m = st.session_state.get("df_m")
df_e = st.session_state.get("df_e")
df_s = st.session_state.get("df_s")

if df_m is None or df_e is None or df_s is None:
    st.error("Carregue os microdados na página inicial (Home).")
    st.stop()

# Taxa de evasão
evasao = calc_taxa_evasao(df_m)
c1, c2, c3 = st.columns(3)
c1.metric("Evadidos", f"{evasao['evadidos']:,}".replace(",", "."))
c2.metric("Matrículas (microdados)", f"{evasao['matriculas']:,}".replace(",", "."))
c3.metric("Taxa de evasão (Ev)", pct(evasao["taxa"]))

st.divider()

# Eficiência acadêmica (ano ref ciclo)
ano_pnp = int(str(df_m["Ano"].dropna().iloc[0]).strip())
ano_base = ano_pnp - 1

with st.sidebar:
    st.header("Parâmetros")
    ano_ref = st.number_input("Ano de Referência do Ciclo (para IEA)", value=int(ano_base), step=1)

iea = calc_eficiencia_academica(df_e, int(ano_ref))
c1, c2 = st.columns(2)
with c1:
    st.subheader("Eficiência Acadêmica (IEA)")
    st.metric("IEA", pct(iea["iea"]) if iea["iea"] is not None else "-")
with c2:
    st.subheader("Detalhamento (coortes por Dt Fim Previsto)")
    st.json(iea["detalhe"])

st.divider()

# RAP — usa MT_FINAL calculada no Bloco 1 (se existir)
mt_final = st.session_state.get("mt_final_cache")
if mt_final is None:
    mt_final = float(len(df_m))  # fallback transparente
rap = calc_rap(float(mt_final), df_s)
c1, c2 = st.columns(2)
c1.metric("Docentes (Dp) — MVP", f"{rap['dp']:,}".replace(",", "."))
c2.metric("RAP (Meq / Dp)", fnum(rap["rap"]) if rap["rap"] is not None else "-")
st.caption("Obs.: no MVP, Dp não está ponderado por titulação/jornada — apenas contagem de docentes com Vinculo_Professor=SIM.")

st.divider()

# Taxa de ocupação (proxy por ciclo)
st.subheader("Taxa de ocupação (proxy a partir de Vagas Ofertadas)")
oc = calc_taxa_ocupacao(df_m)
st.metric("Ocupação total (Σ matrículas / Σ vagas)", pct(oc["ocupacao_total"]) if oc["ocupacao_total"] is not None else "-")
st.dataframe(oc["por_ciclo"].head(50), use_container_width=True)

st.divider()

# Verticalização (proxy)
st.subheader("Índice de verticalização (proxy por campus e eixo)")
vz = calc_indice_verticalizacao(df_m)
st.metric("Verticalização (média campus-eixo)", pct(vz["verticalizacao_total"]) if vz["verticalizacao_total"] is not None else "-")
st.dataframe(vz["por_campus_eixo"], use_container_width=True)

st.caption("Nota: o índice de verticalização aqui é uma aproximação baseada na presença de níveis QP/CT/CG/PG por Eixo Tecnológico. Se você tiver o CSV de verticalização do PNP, podemos integrar como fonte oficial e fazer a conciliação.")
