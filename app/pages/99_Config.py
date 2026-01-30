import streamlit as st
from pathlib import Path
import pandas as pd
from core.data_loader import read_csv_semicolon

st.set_page_config(page_title="Config", layout="wide")

st.title("Configurações")
st.caption("Ajustes de bonificação agro (BA) e outros parâmetros de calibração.")

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
CONFIG_DIR = DATA_ROOT / "config"
override_path = CONFIG_DIR / "agro_override.csv"

df_m = st.session_state.get("df_m")
if df_m is None:
    st.warning("Carregue as matrículas na Home para gerar lista de cursos/campi.")
    st.stop()

try:
    df_ov = read_csv_semicolon(override_path)
except Exception:
    df_ov = pd.DataFrame(columns=["Unidade de Ensino","Nome do Curso","Agro (SIM/NAO)"])

# base de cursos/campi existentes
base = (df_m[["Unidade de Ensino","Nome do Curso"]]
        .dropna()
        .drop_duplicates()
        .sort_values(["Unidade de Ensino","Nome do Curso"])
        .reset_index(drop=True))

# merge com override
if not df_ov.empty:
    df_ov = df_ov.rename(columns={c: c.strip() for c in df_ov.columns})
    merged = base.merge(df_ov, on=["Unidade de Ensino","Nome do Curso"], how="left")
else:
    merged = base.copy()
    merged["Agro (SIM/NAO)"] = ""

st.markdown("### Marque quais cursos/campi devem receber bonificação Agro (BA)")
st.caption("BA = MP × 0,5. Você pode preencher com SIM/NAO. Qualquer valor vazio usa uma heurística por palavra-chave (agro, agronomia, zootec...).")

edited = st.data_editor(
    merged,
    num_rows="dynamic",
    use_container_width=True,
)

if st.button("Salvar override"):
    edited.to_csv(override_path, index=False, sep=";")
    st.success(f"Salvo em: {override_path}")

st.download_button(
    "Baixar agro_override.csv",
    data=edited.to_csv(index=False, sep=";").encode("utf-8"),
    file_name="agro_override.csv",
    mime="text/csv"
)
