import streamlit as st
import pandas as pd
from core.formatters import brl

st.set_page_config(page_title="Comparativos Orçamentários", layout="wide")

st.title("Comparativos orçamentários (contexto)")
st.caption("Esta página compara as séries informadas pelo usuário e deixa espaço para integrar a fórmula completa de distribuição (blocos da Portaria 646).")

data = [
    {"Ano": 2020, "Dotação inicial": 124_662_264.00, "Dotação atualizada": 143_810_070.00},
    {"Ano": 2021, "Dotação inicial": 139_847_966.00, "Dotação atualizada": 144_080_540.00},
    {"Ano": 2022, "Dotação inicial": 151_883_169.00, "Dotação atualizada": 150_610_693.00},
    {"Ano": 2023, "Dotação inicial": 150_036_502.00, "Dotação atualizada": 166_288_497.00},
    {"Ano": 2024, "Dotação inicial": 170_175_938.00, "Dotação atualizada": 180_872_938.00},
]
df = pd.DataFrame(data)
df["Dotação inicial (BRL)"] = df["Dotação inicial"].map(brl)
df["Dotação atualizada (BRL)"] = df["Dotação atualizada"].map(brl)

st.dataframe(df[["Ano","Dotação inicial (BRL)","Dotação atualizada (BRL)"]], use_container_width=True)

st.line_chart(df.set_index("Ano")[["Dotação inicial","Dotação atualizada"]])

st.info("Próximo passo (quando você quiser): integrar os demais blocos da Portaria 646 (qualidade/eficiência, complexidade, equalizações e repartição por campus).")
