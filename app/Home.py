import streamlit as st
from pathlib import Path
import pandas as pd

from core.data_loader import read_csv_semicolon, read_csv_semicolon_filtered
from core.constants import (
    COLS_MATRICULAS_REQUIRED,
    COLS_EFICIENCIA_REQUIRED,
    COLS_SERVIDORES_REQUIRED,
    COLS_FINANCEIRO_REQUIRED,
)
from core.validations import require_columns
from core.formatters import brl

st.set_page_config(page_title="Matriz Orçamentária IFRR (MVP)", layout="wide")

DATA_RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CONFIG_DIR = Path(__file__).resolve().parents[1] / "data" / "config"

st.title("Matriz Orçamentária IFRR — Transparência da Matrícula Total (Aluno‑Matriz)")
st.caption("Base: Microdados PNP 2024 (IFRR). Objetivo: explicar como se chega na Matrícula Total e nos indicadores, de forma auditável.")

with st.expander("Contexto orçamentário (valores informados)", expanded=True):
    st.markdown("""
Valores recebidos pelo IFRR (ano de referência PNP 2024, base 2023):

- **2020:** Dotação inicial: 124.662.264,00 — Dotação atualizada: 143.810.070,00  
- **2021:** Dotação inicial: 139.847.966,00 — Dotação atualizada: 144.080.540,00  
- **2022:** Dotação inicial: 151.883.169,00 — Dotação atualizada: 150.610.693,00  
- **2023:** Dotação inicial: 150.036.502,00 — Dotação atualizada: 166.288.497,00  
- **2024:** Dotação inicial: 170.175.938,00 — Dotação atualizada: 180.872.938,00  
""")

st.markdown("## Dados carregados")


def _read_upload(uploaded_file, *, filter_column: str | None = None, filter_value: str | None = None) -> pd.DataFrame:
    # tenta utf-8 e latin1
    for enc in (None, "utf-8", "utf-8-sig", "latin1"):
        try:
            if enc:
                return read_csv_semicolon_filtered(
                    uploaded_file,
                    filter_column,
                    filter_value,
                    encoding=enc,
                )
            return read_csv_semicolon_filtered(
                uploaded_file,
                filter_column,
                filter_value,
            )
        except Exception:
            uploaded_file.seek(0)
            continue
    raise RuntimeError("Não foi possível ler o CSV enviado (tente UTF-8 ou Latin-1).")


with st.sidebar:
    st.header("Filtros de leitura")
    inst_filter = st.text_input("Instituição (microdados)", value="IFRR")
    uo_filter = st.text_input("UO (financeiro)", value="26437")
    st.caption("Os filtros são aplicados no carregamento para reduzir o volume lido.")

col1, col2, col3, col4 = st.columns(4)

def load_default(name: str, *, filter_column: str | None = None, filter_value: str | None = None) -> pd.DataFrame:
    if filter_column:
        return read_csv_semicolon_filtered(DATA_RAW / name, filter_column, filter_value)
    return read_csv_semicolon(DATA_RAW / name)

with col1:
    st.subheader("Matrículas (microdados)")
    if st.button("Carregar padrão", key="load_m"):
        st.session_state["df_m"] = load_default(
            "microdados_matriculas_2024.csv",
            filter_column="Instituição",
            filter_value=inst_filter,
        )
    up = st.file_uploader("Substituir arquivo", type=["csv"], key="up_m")
    if up is not None:
        st.session_state["df_m"] = _read_upload(
            up,
            filter_column="Instituição",
            filter_value=inst_filter,
        )

with col2:
    st.subheader("Eficiência acadêmica (microdados)")
    if st.button("Carregar padrão", key="load_e"):
        st.session_state["df_e"] = load_default(
            "microdados_eficiencia_academica_2024.csv",
            filter_column="Instituição",
            filter_value=inst_filter,
        )
    up = st.file_uploader("Substituir arquivo", type=["csv"], key="up_e")
    if up is not None:
        st.session_state["df_e"] = _read_upload(
            up,
            filter_column="Instituição",
            filter_value=inst_filter,
        )

with col3:
    st.subheader("Servidores (microdados)")
    if st.button("Carregar padrão", key="load_s"):
        st.session_state["df_s"] = load_default(
            "microdados_servidores_2024.csv",
            filter_column="Instituição",
            filter_value=inst_filter,
        )
    up = st.file_uploader("Substituir arquivo", type=["csv"], key="up_s")
    if up is not None:
        st.session_state["df_s"] = _read_upload(
            up,
            filter_column="Instituição",
            filter_value=inst_filter,
        )

with col4:
    st.subheader("Financeiro (microdados)")
    if st.button("Carregar padrão", key="load_f"):
        st.session_state["df_f"] = load_default(
            "microdados_financeiro_2024.csv",
            filter_column="UO",
            filter_value=uo_filter,
        )
    up = st.file_uploader("Substituir arquivo", type=["csv"], key="up_f")
    if up is not None:
        st.session_state["df_f"] = _read_upload(
            up,
            filter_column="UO",
            filter_value=uo_filter,
        )

st.divider()

df_m = st.session_state.get("df_m")
df_e = st.session_state.get("df_e")
df_s = st.session_state.get("df_s")
df_f = st.session_state.get("df_f")

def show_status(df, required, label):
    if df is None:
        st.warning(f"{label}: não carregado.")
        return
    res = require_columns(df, required)
    if res.ok:
        st.success(f"{label}: OK ({df.shape[0]} linhas, {df.shape[1]} colunas).")
    else:
        st.error(f"{label}: faltam colunas: {', '.join(res.missing)}")

st.subheader("Validação de colunas esperadas")
c1, c2, c3, c4 = st.columns(4)
with c1:
    show_status(df_m, COLS_MATRICULAS_REQUIRED, "Matrículas")
with c2:
    show_status(df_e, COLS_EFICIENCIA_REQUIRED, "Eficiência Acadêmica")
with c3:
    show_status(df_s, COLS_SERVIDORES_REQUIRED, "Servidores")
with c4:
    show_status(df_f, COLS_FINANCEIRO_REQUIRED, "Financeiro")

st.info("Use o menu lateral para navegar: Matrícula Total (Aluno‑Matriz), Indicadores Acadêmicos, Comparativos e Config.")
