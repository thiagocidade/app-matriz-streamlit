from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, date
from dateutil.parser import parse
import pandas as pd
import numpy as np

DATE_FMT_PT = "%d/%m/%Y"

def _to_date(s: str) -> date | None:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    s = str(s).strip()
    if not s:
        return None
    # microdados costumam vir dd/mm/aaaa
    try:
        return datetime.strptime(s[:10], DATE_FMT_PT).date()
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
    # troca decimal pt_BR
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0

@dataclass(frozen=True)
class PeriodoAnalisado:
    inicio: date  # DIP1P
    fim: date     # DFP1P

    @property
    def dias(self) -> int:
        return max(1, (self.fim - self.inicio).days + 1)

def periodo_padrao_por_ano_pnp(ano_pnp: int) -> PeriodoAnalisado:
    # Por padrão: ano-base = ano_pnp - 1
    base = int(ano_pnp) - 1
    return PeriodoAnalisado(
        inicio=date(base, 1, 1),
        fim=date(base, 12, 31),
    )

def classificar_financiamento_externo(fonte: str) -> bool:
    fonte = (fonte or "").strip()
    return fonte != "" and fonte.lower() != "sem programa associado"

def fator_ead(modalidade: str, financiamento_externo: bool) -> float:
    mod = (modalidade or "").lower()
    if "dist" in mod:  # Educação a Distância
        return 0.25 if financiamento_externo else 0.80
    return 1.0

def sugestao_agro(nome_curso: str) -> bool:
    s = (nome_curso or "").lower()
    # heurística inicial — ajustável no app (Config)
    keywords = ["agro", "agric", "zootec", "agroneg", "agropec", "agronom", "agroind"]
    return any(k in s for k in keywords)

def aplicar_override_agro(df: pd.DataFrame, override: pd.DataFrame) -> pd.Series:
    # override: Unidade de Ensino; Nome do Curso; Agro (SIM/NAO)
    if override is None or override.empty:
        return df["Nome do Curso"].map(sugestao_agro)
    ov = override.copy()
    ov.columns = [c.strip() for c in ov.columns]
    ov["key"] = ov["Unidade de Ensino"].astype(str).str.strip() + "||" + ov["Nome do Curso"].astype(str).str.strip()
    ov_map = dict(zip(ov["key"], ov["Agro (SIM/NAO)"].astype(str).str.strip().str.upper()))
    keys = df["Unidade de Ensino"].astype(str).str.strip() + "||" + df["Nome do Curso"].astype(str).str.strip()
    def _val(k, nome):
        v = ov_map.get(k)
        if v in ("SIM", "S", "TRUE", "1"):
            return True
        if v in ("NAO", "NÃO", "N", "FALSE", "0"):
            return False
        return sugestao_agro(nome)
    return [ _val(k, n) for k,n in zip(keys, df["Nome do Curso"].astype(str).tolist()) ]

def calcular_matricula_total(
    df_matriculas: pd.DataFrame,
    periodo: PeriodoAnalisado,
    *,
    agro_override: pd.DataFrame | None = None,
    usar_chm_minima: bool = True,
) -> pd.DataFrame:
    """
    Implementa as etapas do cálculo de MT com base na Portaria MEC nº 646/2022.

    Observação prática do MVP:
    - Cada linha do microdado representa 1 matrícula (QTM1P = 1).
    - A soma final (MT_final) é a Matrícula Total (Aluno‑Matriz) do conjunto filtrado.
    """
    df = df_matriculas.copy()

    # datas
    df["DIC"] = df["Data de Inicio do Ciclo"].map(_to_date)
    df["DTC"] = df["Data de Fim Previsto do Ciclo"].map(_to_date)

    # QTDC (duração do ciclo)
    df["QTDC"] = [
        max(1, (dtc - dic).days + 1) if (dic is not None and dtc is not None) else None
        for dic, dtc in zip(df["DIC"], df["DTC"])
    ]

    # CHM e CHC
    df["CHC"] = df["Carga Horaria"].map(_to_float)
    df["CHM"] = df["Carga Horaria Mínima"].map(_to_float) if usar_chm_minima else df["CHC"]

    # CHMD
    df["CHMD"] = [
        (chm / qtdc) if (qtdc and qtdc > 0) else None
        for chm, qtdc in zip(df["CHM"], df["QTDC"])
    ]

    # CHA
    df["CHA"] = [
        (chmd * 365) if (qtdc and qtdc > 365 and chmd is not None) else chm
        for chmd, qtdc, chm in zip(df["CHMD"], df["QTDC"], df["CHM"])
    ]

    # FECH
    df["FECH"] = [
        (cha / 800) if (qtdc and qtdc > 365 and cha is not None) else (chc / 800)
        for qtdc, cha, chc in zip(df["QTDC"], df["CHA"], df["CHC"])
    ]

    dip, dfp = periodo.inicio, periodo.fim
    period_days = periodo.dias

    # DACP (dias ativos do ciclo no período analisado) conforme 5 casos
    dacp = []
    caso = []
    for dic, dtc in zip(df["DIC"], df["DTC"]):
        if dic is None or dtc is None:
            dacp.append(None); caso.append(None); continue

        # Caso 1: DIC < DIP e DTC > DFP
        if dic < dip and dtc > dfp:
            dacp.append(period_days); caso.append("DACP1"); continue

        # Caso 2: DIC entre [DIP,DFP] e DTC > DFP
        if (dic >= dip and dic <= dfp) and dtc > dfp:
            dacp.append((dfp - dic).days + 1); caso.append("DACP2"); continue

        # Caso 3: DIC < DIP e DTC entre (DIP,DFP]
        if dic < dip and (dtc >= dip and dtc <= dfp):
            dacp.append((dtc - dip).days + 1); caso.append("DACP3"); continue

        # Caso 4: DIC >= DIP e DTC <= DFP
        if dic >= dip and dtc <= dfp:
            dacp.append((dtc - dic).days + 1); caso.append("DACP4"); continue

        # Caso 5: DTC < DIP (ciclo já deveria ter terminado antes do período)
        if dtc < dip:
            dacp.append(period_days / 2); caso.append("DACP5"); continue

        # fallback
        dacp.append(0); caso.append("DACP0")

    df["DACP"] = dacp
    df["DACP_CASO"] = caso

    # FEDA
    df["FEDA"] = [ (d/period_days) if d is not None else None for d in df["DACP"] ]

    # FECHDA
    df["FECHDA"] = [
        (fech * feda) if (fech is not None and feda is not None) else None
        for fech, feda in zip(df["FECH"], df["FEDA"])
    ]

    # QTM1P: por linha = 1
    df["QTM1P"] = 1.0

    # MECHDA
    df["MECHDA"] = [ (fechda * 1.0) if fechda is not None else None for fechda in df["FECHDA"] ]

    # Regra do 5º passo (atrasados): se DTC < DIP e ainda "Em curso", considera 50% até 3 anos; >3 anos zera
    categoria = df["Categoria da Situação"].astype(str).str.strip().str.lower()
    ajust = []
    for mechda, dtc, cat in zip(df["MECHDA"], df["DTC"], categoria):
        if mechda is None or dtc is None:
            ajust.append(mechda); continue
        if dtc < dip and "em curso" in cat:
            anos = (dip - dtc).days / 365.0
            if anos <= 3:
                ajust.append(mechda * 0.5)
            else:
                ajust.append(0.0)
        else:
            ajust.append(mechda)
    df["MECHDA_AJUST"] = ajust

    # PC
    df["PC"] = df["Fator Esforço Curso"].map(_to_float)

    # MP
    df["MP"] = [
        (me * pc) if (me is not None and pc is not None) else None
        for me, pc in zip(df["MECHDA_AJUST"], df["PC"])
    ]

    # Agro (boolean) + BA
    df["IS_AGRO"] = aplicar_override_agro(df, agro_override)
    df["BA"] = [ (mp * 0.5) if (mp is not None and ag) else 0.0 for mp, ag in zip(df["MP"], df["IS_AGRO"]) ]

    # MT base
    df["MT_BASE"] = [ (mp + ba) if (mp is not None and ba is not None) else None for mp, ba in zip(df["MP"], df["BA"]) ]

    # Ajuste EAD
    df["FIN_EXT"] = df["Fonte de Financiamento"].map(classificar_financiamento_externo)
    df["FATOR_EAD"] = [ fator_ead(m, fe) for m, fe in zip(df["Modalidade de Ensino"], df["FIN_EXT"]) ]
    df["MT_FINAL"] = [ (mt * f) if (mt is not None and f is not None) else None for mt, f in zip(df["MT_BASE"], df["FATOR_EAD"]) ]

    return df
