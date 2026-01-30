from __future__ import annotations

from babel.numbers import format_currency

def brl(value: float | int | None) -> str:
    if value is None:
        return "-"
    try:
        return format_currency(value, "BRL", locale="pt_BR")
    except Exception:
        # fallback simples
        return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def pct(value: float | None, decimals: int = 2) -> str:
    if value is None:
        return "-"
    return f"{value*100:.{decimals}f}%"

def fnum(value: float | int | None, decimals: int = 2) -> str:
    if value is None:
        return "-"
    return f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
