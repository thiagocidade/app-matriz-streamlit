from __future__ import annotations

from pathlib import Path
import pandas as pd

def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    # Ajuste para divergencias de nome de coluna em alguns microdados.
    rename_map = {}
    if "Nome do Curso" not in df.columns and "Nome de Curso" in df.columns:
        rename_map["Nome de Curso"] = "Nome do Curso"
    if "Unidade de Ensino" not in df.columns and "Unidade_de_Lotação" in df.columns:
        rename_map["Unidade_de_Lotação"] = "Unidade de Ensino"
    if rename_map:
        df = df.rename(columns=rename_map)
    if "Ano" not in df.columns:
        df["Ano"] = pd.NA
    return df

def _filter_df(df: pd.DataFrame, column: str | None, value: str | None) -> pd.DataFrame:
    if not column or not value:
        return df
    if column not in df.columns:
        return df
    target = str(value).strip()
    if not target:
        return df
    col = df[column].astype(str).str.strip()
    return df[col == target]

def read_csv_semicolon(path: str | Path, *, encoding: str | None = None) -> pd.DataFrame:
    p = Path(path)
    encodings = [encoding] if encoding else ["utf-8", "utf-8-sig", "latin1"]
    last_err = None
    for enc in encodings:
        if enc is None:
            continue
        try:
            df = pd.read_csv(p, sep=";", dtype=str, encoding=enc)
            return normalize_columns(df)
        except Exception as e:
            last_err = e
            continue
    # tentativa final sem encoding explícito
    try:
        df = pd.read_csv(p, sep=";", dtype=str)
        return normalize_columns(df)
    except Exception as e:
        raise RuntimeError(f"Falha ao ler CSV: {p}. Erro anterior: {last_err}") from e

def read_csv_semicolon_filtered(
    source,
    filter_column: str | None,
    filter_value: str | None,
    *,
    encoding: str | None = None,
    chunksize: int = 200_000,
) -> pd.DataFrame:
    encodings = [encoding] if encoding else ["utf-8", "utf-8-sig", "latin1"]
    last_err = None
    for enc in encodings:
        if enc is None:
            continue
        try:
            if hasattr(source, "seek"):
                source.seek(0)
            chunks = pd.read_csv(
                source,
                sep=";",
                dtype=str,
                encoding=enc,
                chunksize=chunksize,
            )
            parts = []
            for chunk in chunks:
                chunk = normalize_columns(chunk)
                parts.append(_filter_df(chunk, filter_column, filter_value))
            return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        except Exception as e:
            last_err = e
            continue
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        chunks = pd.read_csv(source, sep=";", dtype=str, chunksize=chunksize)
        parts = []
        for chunk in chunks:
            chunk = normalize_columns(chunk)
            parts.append(_filter_df(chunk, filter_column, filter_value))
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    except Exception as e:
        raise RuntimeError(f"Falha ao ler CSV. Erro anterior: {last_err}") from e
