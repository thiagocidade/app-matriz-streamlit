import streamlit as st
from pathlib import Path
import pandas as pd
from datetime import date

from core.calc_matricula_total import calcular_matricula_total, periodo_padrao_por_ano_pnp, PeriodoAnalisado
from core.data_loader import read_csv_semicolon
from core.formatters import fnum, pct
from core.constants import COLS_MATRICULAS_REQUIRED
from core.validations import require_columns

st.set_page_config(page_title="Matrícula Total (Aluno‑Matriz)", layout="wide")

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
CONFIG_DIR = DATA_ROOT / "config"

st.title("Bloco 1 — Matrícula Total (Aluno‑Matriz)")
st.caption("Cálculo implementado conforme Portaria MEC nº 646/2022 (etapas e variáveis exibidas).")

siglas_info = {
    "MAP/MP": "Matrículas Ponderadas. Resultado da multiplicação de MECHDA pelo fator de esforço do curso (PC).",
    "FEDA": "Fator de Duração no Período. Mede a proporção de dias ativos do ciclo dentro do período analisado.",
    "MECHDA": "Matrículas Equivalentes com Carga Horária Ajustada. Combina FECH com FEDA.",
    "FECH": "Fator de Esforço por Carga Horária. Ajusta pela carga horária do curso no período.",
    "DACP": "Dias de Atividade no Período. Quantidade de dias do ciclo que caem entre DIP e DFP.",
    "PC": "Fator de esforço do curso.",
    "MT": "Matrícula Total. Soma de MP com o bônus BA e ajuste por FATOR_EAD.",
}

df_m = st.session_state.get("df_m")
if df_m is None:
    st.error("Carregue os microdados de matrículas na página inicial (Home).")
    st.stop()

val = require_columns(df_m, COLS_MATRICULAS_REQUIRED)
if not val.ok:
    st.error(f"Faltam colunas para o cálculo: {', '.join(val.missing)}")
    st.stop()

# Período analisado
ano_pnp = int(str(df_m["Ano"].dropna().iloc[0]).strip())
periodo_default = periodo_padrao_por_ano_pnp(ano_pnp)

with st.sidebar:
    st.header("Parâmetros")
    st.write("Período analisado (DIP1P/DFP1P)")
    dip = st.date_input("Início", value=periodo_default.inicio)
    dfp = st.date_input("Fim", value=periodo_default.fim)
    usar_chm_min = st.checkbox("Usar 'Carga Horaria Mínima' como CHM", value=True)
    st.divider()
    st.write("Bonificação Agro (BA)")
    st.caption("Heurística + override (editável em Config).")

periodo = PeriodoAnalisado(inicio=dip, fim=dfp)

# agro override
override_path = CONFIG_DIR / "agro_override.csv"
try:
    df_ov = read_csv_semicolon(override_path)
except Exception:
    df_ov = pd.DataFrame(columns=["Unidade de Ensino","Nome do Curso","Agro (SIM/NAO)"])

df_calc = calcular_matricula_total(df_m, periodo, agro_override=df_ov, usar_chm_minima=usar_chm_min)

# Métricas principais
total_bruto = len(df_calc)
mt_final = float(pd.to_numeric(df_calc["MT_FINAL"], errors="coerce").fillna(0).sum())
st.session_state["mt_final_cache"] = mt_final
mt_base = float(pd.to_numeric(df_calc["MT_BASE"], errors="coerce").fillna(0).sum())

cols_show = [
    "Unidade de Ensino","Nome do Curso","Modalidade de Ensino","Fonte de Financiamento","Categoria da Situação",
    "DIC","DTC","QTDC","CHC","CHM","CHMD","CHA","FECH",
    "DACP_CASO","DACP","FEDA","FECHDA","MECHDA","MECHDA_AJUST",
    "PC","MP","IS_AGRO","BA","MT_BASE","FATOR_EAD","MT_FINAL"
]

steps = ["Visão geral", "Passo a passo", "Auditoria"]
if "matricula_step" not in st.session_state:
    st.session_state["matricula_step"] = steps[0]
step_cols = st.columns(len(steps))
for idx, label in enumerate(steps):
    if step_cols[idx].button(f"{idx + 1}. {label}", use_container_width=True):
        st.session_state["matricula_step"] = label

step = st.session_state["matricula_step"]

with st.expander("Glossário rápido de siglas"):
    for sigla, desc in siglas_info.items():
        st.markdown(f"**{sigla}**: {desc}")

calc_numeric = (
    df_calc.assign(
        MECHDA_NUM=pd.to_numeric(df_calc["MECHDA_AJUST"], errors="coerce").fillna(0),
        MP_NUM=pd.to_numeric(df_calc["MP"], errors="coerce").fillna(0),
        BA_NUM=pd.to_numeric(df_calc["BA"], errors="coerce").fillna(0),
        MT_NUM=pd.to_numeric(df_calc["MT_FINAL"], errors="coerce").fillna(0),
        QTDC_NUM=pd.to_numeric(df_calc["QTDC"], errors="coerce"),
        CHMD_NUM=pd.to_numeric(df_calc["CHMD"], errors="coerce"),
        CHA_NUM=pd.to_numeric(df_calc["CHA"], errors="coerce"),
        FECH_NUM=pd.to_numeric(df_calc["FECH"], errors="coerce"),
        DACP_NUM=pd.to_numeric(df_calc["DACP"], errors="coerce"),
        FEDA_NUM=pd.to_numeric(df_calc["FEDA"], errors="coerce"),
        CHC_NUM=pd.to_numeric(df_calc["CHC"], errors="coerce"),
        CHM_NUM=pd.to_numeric(df_calc["CHM"], errors="coerce"),
        PC_NUM=pd.to_numeric(df_calc["PC"], errors="coerce"),
        FATOR_EAD_NUM=pd.to_numeric(df_calc["FATOR_EAD"], errors="coerce"),
    )
)
base_calculo = (
    calc_numeric.groupby(["Unidade de Ensino", "Nome do Curso"], as_index=False)
    .agg(
        matriculas_pnp=("Código da Matricula", "count"),
        matriculas_mechda=("MECHDA_NUM", "sum"),
        matriculas_mp=("MP_NUM", "sum"),
        bonus_ba=("BA_NUM", "sum"),
        matriculas_mt=("MT_NUM", "sum"),
    )
    .sort_values(["Unidade de Ensino", "Nome do Curso"])
)
base_calculo = base_calculo.rename(
    columns={
        "Unidade de Ensino": "Unidade de Ensino",
        "Nome do Curso": "Nome do Curso",
        "matriculas_pnp": "Matrículas PNP",
        "matriculas_mechda": "Matrículas MECHDA",
        "matriculas_mp": "Matrículas Ponderadas MP",
        "bonus_ba": "Bônus Agrop. BA",
        "matriculas_mt": "Matrículas Totais MT",
    }
)

calc_ciclos = (
    calc_numeric.assign(
        periodo_ciclo=calc_numeric["Data de Inicio do Ciclo"].astype(str).str.strip()
        + " a "
        + calc_numeric["Data de Fim Previsto do Ciclo"].astype(str).str.strip()
    )
    .groupby(["Unidade de Ensino", "Nome do Curso", "periodo_ciclo"], as_index=False)
    .agg(
        matriculas_pnp=("Código da Matricula", "count"),
        matriculas_mechda=("MECHDA_NUM", "sum"),
        matriculas_mp=("MP_NUM", "sum"),
        bonus_ba=("BA_NUM", "sum"),
        matriculas_mt=("MT_NUM", "sum"),
    )
)

calc_ciclos_detalhes = (
    calc_numeric.assign(
        periodo_ciclo=calc_numeric["Data de Inicio do Ciclo"].astype(str).str.strip()
        + " a "
        + calc_numeric["Data de Fim Previsto do Ciclo"].astype(str).str.strip()
    )
    .groupby(["Unidade de Ensino", "Nome do Curso", "periodo_ciclo"], as_index=False)
    .agg(
        matriculas_pnp=("Código da Matricula", "count"),
        qtdc=("QTDC_NUM", "first"),
        chmd=("CHMD_NUM", "first"),
        cha=("CHA_NUM", "first"),
        fech=("FECH_NUM", "first"),
        dacp=("DACP_NUM", "first"),
        feda=("FEDA_NUM", "first"),
        chm=("CHM_NUM", "first"),
        chc=("CHC_NUM", "first"),
        pc=("PC_NUM", "first"),
        mechda=("MECHDA_NUM", "sum"),
        mp=("MP_NUM", "sum"),
        ba=("BA_NUM", "sum"),
        mt=("MT_NUM", "sum"),
        fator_ead=("FATOR_EAD_NUM", "mean"),
    )
)

c_filter, c_filter2 = st.columns(2)
with c_filter:
    unidades = sorted(base_calculo["Unidade de Ensino"].dropna().astype(str).unique().tolist())
    unidade_sel = st.selectbox("Unidade/Campus", unidades, key="unidade_filter")
with c_filter2:
    cursos = sorted(
        base_calculo[base_calculo["Unidade de Ensino"] == unidade_sel]["Nome do Curso"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )
    curso_sel = st.selectbox("Curso", cursos, key="curso_filter")
    nivel_sel = st.radio("Nível", steps, index=steps.index(step), key="nivel_filter")

if nivel_sel != step:
    st.session_state["matricula_step"] = nivel_sel
    step = nivel_sel

detalhes = calc_ciclos[
    (calc_ciclos["Unidade de Ensino"] == unidade_sel)
    & (calc_ciclos["Nome do Curso"] == curso_sel)
].rename(
    columns={
        "periodo_ciclo": "Período do Ciclo",
        "matriculas_pnp": "Matrículas PNP",
        "matriculas_mechda": "Matrículas MECHDA",
        "matriculas_mp": "Matrículas Ponderadas MP",
        "bonus_ba": "Bônus Agrop. BA",
        "matriculas_mt": "Matrículas Totais MT",
    }
)
total_row = pd.DataFrame(
    [
        {
            "Período do Ciclo": "Total",
            "Matrículas PNP": detalhes["Matrículas PNP"].sum(),
            "Matrículas MECHDA": detalhes["Matrículas MECHDA"].sum(),
            "Matrículas Ponderadas MP": detalhes["Matrículas Ponderadas MP"].sum(),
            "Bônus Agrop. BA": detalhes["Bônus Agrop. BA"].sum(),
            "Matrículas Totais MT": detalhes["Matrículas Totais MT"].sum(),
        }
    ]
)
detalhes = pd.concat([detalhes, total_row], ignore_index=True)

detalhes_periodo = calc_ciclos_detalhes[
    (calc_ciclos_detalhes["Unidade de Ensino"] == unidade_sel)
    & (calc_ciclos_detalhes["Nome do Curso"] == curso_sel)
].sort_values("periodo_ciclo")
periodos = detalhes_periodo["periodo_ciclo"].tolist()
if periodos:
    periodo_sel = st.selectbox(
        "Ciclo/Turma",
        periodos,
        key="periodo_filter",
    )
else:
    periodo_sel = None

def audit_table(rows):
    if not rows:
        return pd.DataFrame(columns=["Variável", "Valor", "Fonte", "Linha/ID", "Observação"])
    return pd.DataFrame(rows)

def render_audit_bloco(titulo, formula, inputs, resultado, filtros, intermediarios):
    st.markdown(f"### {titulo}")
    st.markdown("#### Dados de entrada")
    st.dataframe(audit_table(inputs), use_container_width=True)
    st.markdown("#### Fórmula")
    st.code(formula)
    st.metric("Resultado", resultado)
    with st.expander("Ver passos e filtros"):
        st.write("**Filtros aplicados**")
        st.json(filtros)
        if intermediarios:
            st.write("**Intermediários**")
            st.dataframe(audit_table(intermediarios), use_container_width=True)

linha_ref = None
if periodo_sel:
    linha_ref = detalhes_periodo[detalhes_periodo["periodo_ciclo"] == periodo_sel].iloc[0]

filtros_base = {
    "unidade": unidade_sel,
    "curso": curso_sel,
    "periodo_ciclo": periodo_sel or "Todos",
}
df_filtrado = calc_numeric[
    (calc_numeric["Unidade de Ensino"] == unidade_sel)
    & (calc_numeric["Nome do Curso"] == curso_sel)
]
if periodo_sel:
    df_filtrado = df_filtrado[
        df_filtrado["Data de Inicio do Ciclo"].astype(str).str.strip()
        + " a "
        + df_filtrado["Data de Fim Previsto do Ciclo"].astype(str).str.strip()
        == periodo_sel
    ]

if step == "Visão geral":
    c1, c2, c3 = st.columns(3)
    c1.metric("Matrículas brutas (microdados)", f"{total_bruto:,}".replace(",", "."))
    c2.metric("Matrícula Total (MT) — base", fnum(mt_base))
    c3.metric("Matrícula Total Ajustada (Aluno‑Matriz)", fnum(mt_final))

    st.markdown("### Diferença entre matrícula bruta e aluno‑matriz")
    dif = total_bruto - mt_final
    st.write(f"**Diferença (bruta - aluno‑matriz):** {fnum(dif)}")

    st.markdown("## Etapas e variáveis (amostra)")
    st.caption("Mostramos uma amostra de linhas com todas as variáveis intermediárias calculadas.")

    st.dataframe(df_calc[cols_show].head(30), use_container_width=True)

    st.markdown("## Base para etapa de cálculo das matrículas (por curso)")
    st.caption("Dados reais consolidados por curso para apoiar a conferência das etapas de cálculo.")
    st.dataframe(base_calculo, use_container_width=True)

    st.markdown("### Detalhamento por ciclo (por curso)")
    st.caption("Selecione a unidade e o curso para ver as matrículas por ciclo e seus cálculos.")
    st.dataframe(
        detalhes[
            [
                "Período do Ciclo",
                "Matrículas PNP",
                "Matrículas MECHDA",
                "Matrículas Ponderadas MP",
                "Bônus Agrop. BA",
                "Matrículas Totais MT",
            ]
        ],
        use_container_width=True,
    )

if step == "Passo a passo":
    tabs = st.tabs(["Conceitos", "MAP", "FEDA", "MECHDA", "PC/FBD", "MT final"])
    with tabs[0]:
        inputs = [
            {
                "Variável": "Matrículas PNP",
                "Valor": int(df_filtrado.shape[0]),
                "Fonte": "microdados",
                "Linha/ID": "Código da Matricula",
                "Observação": "Contagem de linhas filtradas",
            }
        ]
        render_audit_bloco(
            "Conceitos",
            "Matrículas PNP = contagem de registros no período",
            inputs,
            f"{int(df_filtrado.shape[0])}",
            filtros_base,
            [],
        )
    with tabs[1]:
        st.caption(f"MAP/MP: {siglas_info['MAP/MP']}")
        intermediarios = []
        if linha_ref is not None:
            intermediarios.append(
                {
                    "Variável": "MECHDA",
                    "Valor": fnum(linha_ref.mechda),
                    "Fonte": "MECHDA_AJUST",
                    "Linha/ID": "agrupamento",
                    "Observação": "Soma por ciclo",
                }
            )
            intermediarios.append(
                {
                    "Variável": "PC",
                    "Valor": fnum(linha_ref.pc),
                    "Fonte": "PC",
                    "Linha/ID": "agrupamento",
                    "Observação": "Fator esforço do curso",
                }
            )
        inputs = [
            {
                "Variável": "MECHDA",
                "Valor": fnum(df_filtrado["MECHDA_NUM"].sum()),
                "Fonte": "MECHDA_AJUST",
                "Linha/ID": "microdados",
                "Observação": "Soma filtrada",
            },
            {
                "Variável": "PC",
                "Valor": fnum(df_filtrado["PC_NUM"].mean()),
                "Fonte": "PC",
                "Linha/ID": "microdados",
                "Observação": "Média no recorte",
            },
        ]
        render_audit_bloco(
            "MAP (MP)",
            "MP = MECHDA × PC",
            inputs,
            fnum(df_filtrado["MP_NUM"].sum()),
            filtros_base,
            intermediarios,
        )
    with tabs[2]:
        st.caption(f"FEDA: {siglas_info['FEDA']}")
        inputs = []
        if linha_ref is not None:
            inputs = [
                {
                    "Variável": "DACP",
                    "Valor": fnum(linha_ref.dacp),
                    "Fonte": "DACP",
                    "Linha/ID": "agrupamento",
                    "Observação": "Dias ativos no período",
                },
                {
                    "Variável": "Período",
                    "Valor": f"{periodo.inicio} a {periodo.fim}",
                    "Fonte": "Parâmetro",
                    "Linha/ID": "-",
                    "Observação": "DIP/DFP",
                },
            ]
        render_audit_bloco(
            "FEDA",
            "FEDA = DACP / (DFP − DIP + 1)",
            inputs,
            fnum(linha_ref.feda) if linha_ref is not None else "—",
            filtros_base,
            [],
        )
    with tabs[3]:
        inputs = []
        if linha_ref is not None:
            inputs = [
                {
                    "Variável": "FECH",
                    "Valor": fnum(linha_ref.fech),
                    "Fonte": "FECH",
                    "Linha/ID": "agrupamento",
                    "Observação": "Fator de esforço por CH",
                },
                {
                    "Variável": "FEDA",
                    "Valor": fnum(linha_ref.feda),
                    "Fonte": "FEDA",
                    "Linha/ID": "agrupamento",
                    "Observação": "Fator temporal",
                },
            ]
        render_audit_bloco(
            "MECHDA",
            "MECHDA = FECH × FEDA",
            inputs,
            fnum(df_filtrado["MECHDA_NUM"].sum()),
            filtros_base,
            [],
        )
    with tabs[4]:
        inputs = [
            {
                "Variável": "PC",
                "Valor": fnum(df_filtrado["PC_NUM"].mean()),
                "Fonte": "PC",
                "Linha/ID": "microdados",
                "Observação": "Média no recorte",
            },
            {
                "Variável": "FATOR_EAD",
                "Valor": fnum(df_filtrado["FATOR_EAD_NUM"].mean()),
                "Fonte": "FATOR_EAD",
                "Linha/ID": "microdados",
                "Observação": "Média no recorte",
            },
        ]
        render_audit_bloco(
            "PC/FBD",
            "PC = fator esforço do curso; FATOR_EAD ajusta o MT",
            inputs,
            fnum(df_filtrado["PC_NUM"].mean()),
            filtros_base,
            [],
        )
    with tabs[5]:
        inputs = [
            {
                "Variável": "MT_BASE",
                "Valor": fnum(df_filtrado["MP_NUM"].sum() + df_filtrado["BA_NUM"].sum()),
                "Fonte": "MP + BA",
                "Linha/ID": "microdados",
                "Observação": "Soma filtrada",
            },
            {
                "Variável": "FATOR_EAD",
                "Valor": fnum(df_filtrado["FATOR_EAD_NUM"].mean()),
                "Fonte": "FATOR_EAD",
                "Linha/ID": "microdados",
                "Observação": "Média no recorte",
            },
        ]
        render_audit_bloco(
            "MT final",
            "MT_FINAL = MT_BASE × FATOR_EAD",
            inputs,
            fnum(df_filtrado["MT_NUM"].sum()),
            filtros_base,
            [],
        )

if step == "Auditoria":
    st.markdown("## Auditoria detalhada")
    st.caption("Selecione o período e veja os dados que originaram o cálculo.")
    if periodos:
        st.dataframe(
            detalhes[
                [
                    "Período do Ciclo",
                    "Matrículas PNP",
                    "Matrículas MECHDA",
                    "Matrículas Ponderadas MP",
                    "Bônus Agrop. BA",
                    "Matrículas Totais MT",
                ]
            ],
            use_container_width=True,
        )
    if periodo_sel:
        linha = detalhes_periodo[detalhes_periodo["periodo_ciclo"] == periodo_sel].iloc[0]
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Período do Ciclo": linha.periodo_ciclo,
                        "Matrículas PNP": linha.matriculas_pnp,
                        "Quantidade de Dias do Ciclo (QTDC)": linha.qtdc,
                        "Carga Horária Média Diária (CHMD)": linha.chmd,
                        "Carga Horária Anualizada (CHA)": linha.cha,
                        "FECH": linha.fech,
                        "DACP": linha.dacp,
                        "FEDA": linha.feda,
                        "Carga Horária Mínima (CHM)": linha.chm,
                        "Carga Horária do Curso (CHC)": linha.chc,
                        "Fator Esforço do Curso (PC)": linha.pc,
                        "Matrículas MECHDA": linha.mechda,
                        "Matrículas Ponderadas MP": linha.mp,
                        "Bônus Agrop. BA": linha.ba,
                        "Matrículas Totais MT": linha.mt,
                    }
                ]
            ),
            use_container_width=True,
        )
        st.markdown("#### Matrículas detalhadas do período")
        linhas_periodo = df_filtrado.copy()
        extras_padrao = [
            "Código da Matricula",
            "Categoria da Situação",
            "Modalidade de Ensino",
            "Fonte de Financiamento",
        ]
        cols_disponiveis = [c for c in df_calc.columns if c not in ("DIC", "DTC")]
        default_cols = []
        seen = set()
        for c in cols_show + extras_padrao:
            if c in cols_disponiveis and c not in seen:
                default_cols.append(c)
                seen.add(c)
        cols_selecionadas = st.multiselect(
            "Colunas para exibir",
            cols_disponiveis,
            default=default_cols,
            key="cols_filter",
        )
        st.dataframe(
            linhas_periodo[cols_selecionadas],
            use_container_width=True,
        )
        st.download_button(
            "Baixar matrículas do período (CSV)",
            data=linhas_periodo[cols_selecionadas].to_csv(index=False, sep=";").encode("utf-8"),
            file_name="matriculas_periodo.csv",
            mime="text/csv",
            key="download_periodo",
        )
    else:
        st.info("Sem períodos de ciclo para este curso.")

st.divider()

st.download_button(
    "Baixar cálculo completo (CSV)",
    data=df_calc.to_csv(index=False, sep=";").encode("utf-8"),
    file_name="matricula_total_calculada.csv",
    mime="text/csv"
)

st.divider()

st.markdown("## Quais cursos mais pesam no cálculo?")
grp = (df_calc.assign(MT_FINAL_NUM=pd.to_numeric(df_calc["MT_FINAL"], errors="coerce").fillna(0))
              .groupby(["Unidade de Ensino","Nome do Curso"], as_index=False)
              .agg(
                  matriculas_brutas=("Código da Matricula","count"),
                  mt_final=("MT_FINAL_NUM","sum"),
              )
      )
grp["participacao"] = grp["mt_final"] / mt_final if mt_final else 0.0
top = grp.sort_values("mt_final", ascending=False).head(20)

st.dataframe(top, use_container_width=True)

st.bar_chart(top.set_index("Nome do Curso")["mt_final"])

st.markdown("## Fórmulas (resumo)")
st.markdown("""
**(1) QTDC** = DTC − DIC (+1 dia)  
**(2) CHMD** = CHM / QTDC  
**(3) CHA** = se QTDC > 365 → CHMD × 365, senão CHM  
**(4) FECH** = se QTDC > 365 → CHA / 800, senão CHC / 800  
**(5) DACP** (5 casos conforme DIP/DFP)  
**(6) FEDA** = DACP / (DFP − DIP + 1)  
**(7) FECHDA** = FECH × FEDA  
**(8) MECHDA** = FECHDA × QTM1P (no microdado: QTM1P = 1 por linha)  
**(9) MP** = MECHDA × PC  
**(10) BA** = MP × 0,5 (quando Agro)  
**(11) MT_BASE** = MP + BA  
**(12) MT_FINAL** = MT_BASE × FATOR_EAD (1, 0,80 ou 0,25)
""")
