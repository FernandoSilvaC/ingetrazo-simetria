# SPDX-License-Identifier: GPL-3.0-or-later
"""Simetria para IngeTrazo — simetria ao vivo com gizmo, no estilo do
modificador Symmetry do 3ds Max.

Selecione faces/arestas soltas, grupos ou componentes e use
Extensões ▸ Simetria ▸ Simetria X / Y / Z (ou o botão direito ▸ Simetria).
Aparece o gizmo: arraste os planos para mover e os anéis para girar a
simetria (passos de 5°, Shift = livre); a prévia acompanha ao vivo.
ENTER aplica: as duas metades viram UMA geometria, com a costura soldada —
geometria solta continua solta, grupo continua grupo e componente vira
grupo. ESC cancela. Tudo é um único passo de desfazer.
"""
from __future__ import annotations

import logging
import os
from functools import partial
from pathlib import Path

__version__ = "1.1.0"

log = logging.getLogger("ingetrazo.plugins.simetria")
_HERE = Path(__file__).resolve().parent


def _cleanup_old_files() -> None:
    """Apaga arquivos de versões antigas que não fazem parte desta (lista
    em ``manifest.txt``) — para quem atualiza copiando a pasta por cima."""
    manifest = _HERE / "manifest.txt"
    if not manifest.is_file():
        return
    try:
        lines = manifest.read_text(encoding="utf-8").splitlines()
        # Só limpa com o manifesto desta mesma versão (um manifesto velho
        # apagaria arquivos novos).
        if not lines or lines[0].strip() != f"# simetria {__version__}":
            return
        keep = {(_HERE / line.strip()).resolve()
                for line in lines[1:] if line.strip()}
        keep |= {manifest.resolve(), (_HERE / "extension.json").resolve(),
                 (_HERE / ".disabled").resolve()}
        for root, dirs, files in os.walk(_HERE, topdown=False):
            rp = Path(root)
            if "__pycache__" in rp.parts:
                continue
            for name in files:
                f = (rp / name).resolve()
                if f not in keep:
                    try:
                        f.unlink()
                        log.info("Simetria: removido arquivo antigo %s", f)
                    except OSError:
                        pass
            if rp != _HERE and rp.name != "__pycache__":
                try:
                    if not any(rp.iterdir()):
                        rp.rmdir()
                except OSError:
                    pass
    except Exception:  # noqa: BLE001 - limpeza nunca impede o carregamento
        log.exception("Simetria: falha ao limpar arquivos antigos")


def start(app, axes=None) -> None:
    """Abre o gizmo na seleção atual."""
    from .gizmo import SimetriaTool
    from .operacao import Targets
    vp = app.viewport
    if not Targets(vp.scene):
        vp.flash_status("Simetria: selecione faces, arestas, grupos ou "
                        "componentes primeiro.", 4000)
        return
    vp.set_active_tool(SimetriaTool(axes))
    try:
        vp.setFocus()
    except Exception:  # noqa: BLE001
        pass


def _ask_step(app) -> None:
    from PySide6.QtWidgets import QInputDialog
    from . import config
    value, ok = QInputDialog.getDouble(
        app.window, "Simetria", "Passo de rotação do gizmo, em graus\n"
        "(0 = livre; Shift durante o giro também deixa livre):",
        config.rotation_step(), 0.0, 360.0, 1)
    if ok:
        config.set_rotation_step(value)
        _sync_bar()
        tool = getattr(app.viewport, "active_tool", None)
        refresh = getattr(tool, "refresh_hint", None)
        if callable(refresh):
            refresh(app.viewport)


def _set_step(app, value) -> None:
    from . import config
    config.set_rotation_step(value)
    _sync_bar()
    app.viewport.flash_status(
        f"Simetria: passo de rotação {config.step_label()}.", 2500)


def _about(app) -> None:
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.information(
        app.window, "Simetria",
        f"Simetria {__version__}\n\n"
        "Simetria ao vivo com gizmo (estilo Symmetry do 3ds Max).\n\n"
        "Arraste PLANO = mover · ANEL = girar (Shift = livre)\n"
        "X / Y / Z = eixos · C = corte · F = inverte lado · R = zera rotação\n"
        "ENTER = aplicar · ESC = cancelar\n\n"
        f"Pasta: {_HERE}")


def _fill_menu(app, menu) -> None:
    from PySide6.QtCore import QTimer
    from . import config

    def later(fn):
        return lambda *_a: QTimer.singleShot(0, fn)

    for ax in ("x", "y", "z"):
        menu.addAction(f"Simetria {ax.upper()}", later(partial(start, app, ax)))
    menu.addAction("Simetria (últimos eixos)", later(partial(start, app, None)))
    menu.addSeparator()
    steps = menu.addMenu(f"Passo de rotação ({config.step_label()})")
    for v in (1, 5, 10, 15, 30, 45, 90, 0):
        act = steps.addAction("Livre" if v == 0 else f"{v}°",
                              partial(_set_step, app, float(v)))
        act.setCheckable(True)
        act.setChecked(abs(config.rotation_step() - v) < 1e-6)
    steps.addSeparator()
    steps.addAction("Outro valor…", later(partial(_ask_step, app)))
    steps.aboutToShow.connect(lambda m=steps: m.setTitle(
        f"Passo de rotação ({config.step_label()})"))

    def sync_checks(m=steps):
        for a in m.actions():
            txt = a.text().replace("°", "")
            if a.isCheckable():
                val = 0.0 if txt == "Livre" else float(txt)
                a.setChecked(abs(config.rotation_step() - val) < 1e-6)
    steps.aboutToShow.connect(sync_checks)

    cut = menu.addAction("Cortar (manter só um lado) ao iniciar")
    cut.setCheckable(True)
    cut.setChecked(config.slice_default())
    cut.toggled.connect(config.set_slice_default)
    menu.aboutToShow.connect(lambda c=cut: c.setChecked(config.slice_default()))
    menu.addSeparator()
    menu.addAction(f"Sobre a Simetria (versão {__version__})",
                   later(partial(_about, app)))


def _sync_bar() -> None:
    sync = getattr(_BAR, "_simetria_sync", None)
    if callable(sync):
        sync()


_BAR = None


def setup(app) -> None:
    global _BAR
    _cleanup_old_files()
    sub = app.add_menu("Simetria")
    _fill_menu(app, sub)
    from PySide6.QtCore import QTimer
    sub.aboutToHide.connect(lambda: QTimer.singleShot(0, _sync_bar))
    try:
        from . import barra
        _BAR = barra.build(app, start, _set_step, _ask_step, _about, __version__)
    except Exception:  # noqa: BLE001 - sem barra, o menu continua
        log.exception("Simetria: não criou a barra de ferramentas")

    def context(menu, selection):
        if not selection:
            return
        from PySide6.QtCore import QTimer
        m = menu.addMenu("Simetria")
        for ax in ("x", "y", "z"):
            m.addAction(f"Simetria {ax.upper()}",
                        lambda *_a, a=ax: QTimer.singleShot(0, partial(start, app, a)))

    try:
        app.add_context_menu(context)
    except Exception:  # noqa: BLE001
        log.exception("Simetria: menu do botão direito indisponível")
    log.info("Simetria %s carregada de %s", __version__, _HERE)
