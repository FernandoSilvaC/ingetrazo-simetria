# SPDX-License-Identifier: MIT
"""Preferências da Simetria (lembradas entre sessões)."""
from __future__ import annotations

from PySide6.QtCore import QSettings

_PREFIX = "extensions/simetria/"


def _get(name, default):
    try:
        v = QSettings().value(_PREFIX + name, default)
    except Exception:  # noqa: BLE001
        return default
    if isinstance(default, bool):
        if isinstance(v, str):
            return v.lower() in ("1", "true", "yes")
        return bool(v)
    if isinstance(default, float):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default
    return v if v is not None else default


def _set(name, value):
    try:
        QSettings().setValue(_PREFIX + name, value)
    except Exception:  # noqa: BLE001
        pass


def rotation_step() -> float:
    v = _get("rot_step", 5.0)
    return max(0.0, min(360.0, v))


def set_rotation_step(v: float) -> None:
    _set("rot_step", float(v))


def slice_default() -> bool:
    return _get("slice", True)


def set_slice_default(v: bool) -> None:
    _set("slice", bool(v))


def last_axes() -> str:
    v = str(_get("axes", "x") or "x").lower()
    v = "".join(a for a in "xyz" if a in v)
    return v or "x"


def set_last_axes(v: str) -> None:
    _set("axes", v)


def step_label(v=None) -> str:
    v = rotation_step() if v is None else v
    if v <= 0:
        return "livre"
    return f"{v:g}°"


#: Posição inicial do plano (janela «Simetria…»).
PLANES = ("Centro", "Mínimo (−)", "Máximo (+)", "Origem do objeto")
#: Lado que fica (o outro é o espelho).
SIDES = ("Positivo (+)", "Negativo (−)")


def plane_mode() -> int:
    try:
        v = int(_get("plane", 0))
    except (TypeError, ValueError):
        v = 0
    return v if 0 <= v < len(PLANES) else 0


def set_plane_mode(v: int) -> None:
    _set("plane", int(v))


def keep_positive() -> bool:
    return _get("keep_pos", True)


def set_keep_positive(v: bool) -> None:
    _set("keep_pos", bool(v))
