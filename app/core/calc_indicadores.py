from __future__ import annotations

from datetime import datetime
from dateutil.parser import parse
import pandas as pd
import numpy as np

def _to_date(s: str):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    s = str(s).strip()
    if not s:
        return None
    try:
        return datetime.strptime(s[:10], "%d/%m/%Y").date()
    except Exception:
        try:
            return parse(s, dayfirst=True).date()
        except Exception:
            return None

def _to_float(s: str) -> float:
    if s is None:
        return 0.0
    s = str(s).strip()
    if not s:
        return 0.0
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0

def calc_taxa_evasao(df_matriculas: pd.DataFrame) -> dict:
    # Definição simples alinhada ao painel: Ev = Evadidos / Matrículas
    cat = df_matriculas["Categoria da Situação"].astype(str).str.strip().str.lower()
    evadidos = (cat == "evadidos").sum()
    total = len(df_matriculas)
    return {
        "evadidos": int(evadidos),
        "matriculas": int(total),
        "taxa": (evadidos / total) if total else None
    }

def calc_taxa_ocupacao(df_matriculas: pd.DataFrame) -> dict:
    # Proxy transparente (microdados):
    # Ocupação = Matrículas (por ciclo) / Vagas ofertadas (por ciclo)
    df = df_matriculas.copy()
    df["VAGAS"] = df["Vagas Ofertadas"].map(_to_float)

    ciclo = (df.groupby(["Código do Ciclo Matricula","Unidade de Ensino","Nome do Curso"], as_index=False)
               .agg(
                   matriculas=("Código da Matricula","count"),
                   vagas=("VAGAS","first"),
               ))
    ciclo["ocupacao"] = ciclo.apply(lambda r: (r["matriculas"]/r["vagas"]) if r["vagas"] else None, axis=1)

    total_m = ciclo["matriculas"].sum()
    total_v = ciclo["vagas"].sum()
    ocup_total = (total_m/total_v) if total_v else None

    return {"ocupacao_total": ocup_total, "por_ciclo": ciclo.sort_values("ocupacao", ascending=False)}

def _nivel_verticalizacao(tipo_curso: str) -> str:
    t = (tipo_curso or "").lower()
    # Heurística por tipo de curso (ajustável futuramente)
    if "qualificação" in t or "fic" in t or "formação inicial" in t:
        return "QP"
    if "técnic" in t:
        return "CT"
    if "graduação" in t or "bacharel" in t or "licenci" in t or "tecnolog" in t:
        return "CG"
    if "pós" in t or "especial" in t or "mestrad" in t or "doutor" in t:
        return "PG"
    # fallback: considera CT para não zerar
    return "CT"

def calc_indice_verticalizacao(df_matriculas: pd.DataFrame) -> dict:
    # Proxy transparente (microdados):
    # Para cada (campus, eixo), verificamos presença de níveis {QP,CT,CG,PG}.
    # Score = (qtd_niveis - 1) / 3  => 0..1
    df = df_matriculas.copy()
    df["NIVEL"] = df["Tipo de Curso"].map(_nivel_verticalizacao)

    g = (df.groupby(["Unidade de Ensino","Eixo Tecnológico"], as_index=False)
           .agg(niveis=("NIVEL", lambda s: sorted(set(s)))))

    g["qtd_niveis"] = g["niveis"].map(len)
    g["indice"] = g["qtd_niveis"].map(lambda n: (n-1)/3 if n and n>0 else None)

    # média simples por campus-eixo
    ind_total = g["indice"].mean()

    return {"verticalizacao_total": ind_total, "por_campus_eixo": g.sort_values("indice", ascending=False)}

def calc_eficiencia_academica(df_eff: pd.DataFrame, ano_ref_ciclo: int) -> dict:
    # Implementação baseada na hierarquia do Guia PNP (versão disponível no projeto):
    # Conclusão Ciclo = (IFE + Formados) / Ingressantes
    # Retenção Ciclo = Retidos / Ingressantes
    # Evasão Ciclo = Evadidos / Ingressantes
    # Eficiência Acadêmica = Conclusão + Retenção * Conclusão / (Conclusão + Evasão)
    #
    # Observação (MVP): usamos o microdado em nível de matrícula; ingressantes = matrículas cujo ano(Dt Fim Previsto)=ano_ref_ciclo
    df = df_eff.copy()
    df["DTC"] = df["Data de Fim Previsto do Ciclo"].map(_to_date)
    df["ANO_REF_CICLO"] = df["DTC"].map(lambda d: d.year if d else None)

    df_ref = df[df["ANO_REF_CICLO"] == int(ano_ref_ciclo)].copy()

    if df_ref.empty:
        return {"ano_ref_ciclo": ano_ref_ciclo, "iea": None, "detalhe": {}}

    sit = df_ref["Situação de Matrícula"].astype(str).str.upper().str.strip()
    cat = df_ref["Categoria da Situação"].astype(str).str.strip().str.lower()

    ingressantes = len(df_ref)
    ife = (sit == "INTEGRALIZADA").sum()
    formados = (sit == "CONCLUÍDA").sum()
    retidos = (cat == "em curso").sum()
    evadidos = (cat == "evadidos").sum()

    conc = (ife + formados) / ingressantes if ingressantes else 0.0
    ret = retidos / ingressantes if ingressantes else 0.0
    eva = evadidos / ingressantes if ingressantes else 0.0

    denom = (conc + eva)
    iea = conc + (ret * conc / denom) if denom else None

    return {
        "ano_ref_ciclo": int(ano_ref_ciclo),
        "iea": iea,
        "detalhe": {
            "ingressantes": int(ingressantes),
            "ife": int(ife),
            "formados": int(formados),
            "retidos": int(retidos),
            "evadidos": int(evadidos),
            "conclusao": conc,
            "retencao": ret,
            "evasao": eva,
        }
    }

def calc_rap(matricula_equivalente_total: float, df_servidores: pd.DataFrame) -> dict:
    # RAP = Meq / Dp (docentes ponderados)
    df = df_servidores.copy()
    vinc = df["Vinculo_Professor"].astype(str).str.strip().str.upper()
    docentes = df[vinc.isin(["SIM", "S", "TRUE", "1"])].copy()

    # Dp (ponderado) — MVP: 1 por docente (sem ponderação por titulação/jornada)
    dp = docentes["Matrícula"].nunique()

    rap = (matricula_equivalente_total / dp) if dp else None
    return {"dp": int(dp), "rap": rap}
