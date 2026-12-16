# SPDX-License-Identifier: MIT
"""Simetria para IngeTrazo — simetria ao vivo com gizmo: o plano é
arrastado e girado e o resultado aparece na hora.

Selecione faces/arestas soltas, grupos ou componentes e use
Extensões ▸ Simetria ▸ Simetria X / Y / Z (ou o botão direito ▸ Simetria).
Aparece o gizmo: arraste os planos para mover e os anéis para girar a
simetria (passos de 5°, Shift = livre); a prévia acompanha ao vivo.
ENTER aplica: as duas metades viram UMA geometria, com a costura soldada —
geometria solta continua solta, grupo continua grupo e componente vira
grupo. ESC cancela. Tudo é um único passo de desfazer.

Com o gizmo aberto, o botão direito mostra as opções (eixos, corte,
inverter lado por eixo, centralizar, passo, aplicar, cancelar) e a barra
tem os botões Aplicar e Cancelar. «Simetria…» abre a janela de opções
(eixos, posição inicial do plano, corte e lado mantido).
"""
from __future__ import annotations

import logging
import os
from functools import partial
from pathlib import Path

__version__ = "1.2.0"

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


def start(app, axes=None, plane=None, keep_pos=None, slice_=None) -> None:
    """Abre o gizmo na seleção atual."""
    from .gizmo import SimetriaTool
    from .operacao import Targets
    vp = app.viewport
    if not Targets(vp.scene):
        vp.flash_status("Simetria: selecione faces, arestas, grupos ou "
                        "componentes primeiro.", 4000)
        return
    vp.set_active_tool(SimetriaTool(axes, plane, keep_pos, slice_))
    try:
        vp.setFocus()
    except Exception:  # noqa: BLE001
        pass


def finish(app, apply_: bool) -> None:
    """Aplica ou cancela o gizmo aberto (barra / menu)."""
    from . import gizmo
    tool = gizmo.ACTIVE
    if tool is None or not tool.is_open:
        app.viewport.flash_status("Simetria: nenhum gizmo aberto.", 2500)
        _sync_bar()
        return
    if apply_:
        tool.apply(app.viewport)
    else:
        tool.cancel(app.viewport)


def dialog(app) -> None:
    """«Simetria…»: eixos, posição inicial do plano, corte e lado."""
    from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                                   QDialogButtonBox, QFormLayout, QHBoxLayout,
                                   QWidget)
    from . import config
    from .operacao import Targets
    if not Targets(app.viewport.scene):
        app.viewport.flash_status("Simetria: selecione faces, arestas, grupos "
                                  "ou componentes primeiro.", 4000)
        return
    dlg = QDialog(app.window)
    dlg.setWindowTitle("Simetria")
    form = QFormLayout(dlg)
    row = QWidget(dlg)
    hl = QHBoxLayout(row)
    hl.setContentsMargins(0, 0, 0, 0)
    last = config.last_axes()
    boxes = {}
    for ax in "xyz":
        cb = QCheckBox(ax.upper(), row)
        cb.setChecked(ax in last)
        hl.addWidget(cb)
        boxes[ax] = cb
    form.addRow("Eixos:", row)
    plane = QComboBox(dlg)
    plane.addItems(list(config.PLANES))
    plane.setCurrentIndex(config.plane_mode())
    form.addRow("Posição inicial do plano:", plane)
    cut = QCheckBox("Cortar (manter só um lado e espelhar)", dlg)
    cut.setChecked(config.slice_default())
    form.addRow("", cut)
    side = QComboBox(dlg)
    side.addItems(list(config.SIDES))
    side.setCurrentIndex(0 if config.keep_positive() else 1)
    form.addRow("Lado mantido:", side)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    form.addRow(bb)

    def check():
        bb.button(QDialogButtonBox.Ok).setEnabled(
            any(b.isChecked() for b in boxes.values()))
    for b in boxes.values():
        b.toggled.connect(check)
    check()
    if dlg.exec() != QDialog.Accepted:
        return
    axes = "".join(a for a in "xyz" if boxes[a].isChecked())
    config.set_last_axes(axes)
    config.set_plane_mode(plane.currentIndex())
    config.set_slice_default(cut.isChecked())
    config.set_keep_positive(side.currentIndex() == 0)
    _sync_bar()
    start(app, axes, plane.currentIndex(), side.currentIndex() == 0,
          cut.isChecked())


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
        "Simetria ao vivo com gizmo.\n\n"
        "Arraste PLANO = mover · ANEL = girar (Shift = livre)\n"
        "X / Y / Z = eixos · C = corte · F = inverte lado · R = zera rotação\n"
        "Botão direito no gizmo = todas as opções\n"
        "ENTER = aplicar · ESC = cancelar (ou os botões da barra)\n\n"
        f"Pasta: {_HERE}")


def _fill_menu(app, menu) -> None:
    from PySide6.QtCore import QTimer
    from . import config

    def later(fn):
        return lambda *_a: QTimer.singleShot(0, fn)

    menu.addAction("Simetria…", later(partial(dialog, app)))
    for ax in ("x", "y", "z"):
        menu.addAction(f"Simetria {ax.upper()}", later(partial(start, app, ax)))
    menu.addAction("Simetria (últimos eixos)", later(partial(start, app, None)))
    menu.addSeparator()
    ok = menu.addAction("Aplicar simetria (Enter)",
                        later(partial(finish, app, True)))
    no = menu.addAction("Cancelar simetria (Esc)",
                        later(partial(finish, app, False)))

    def sync_done(ok=ok, no=no):
        from . import gizmo
        open_ = gizmo.ACTIVE is not None and gizmo.ACTIVE.is_open
        ok.setEnabled(open_)
        no.setEnabled(open_)
    menu.aboutToShow.connect(sync_done)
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
        _BAR = barra.build(app, start, _set_step, _ask_step, _about,
                           __version__, dialog=dialog, finish=finish)
    except Exception:  # noqa: BLE001 - sem barra, o menu continua
        log.exception("Simetria: não criou a barra de ferramentas")

    def context(menu, selection):
        if not selection:
            return
        from PySide6.QtCore import QTimer
        m = menu.addMenu("Simetria")
        m.addAction("Simetria…",
                    lambda *_a: QTimer.singleShot(0, partial(dialog, app)))
        for ax in ("x", "y", "z"):
            m.addAction(f"Simetria {ax.upper()}",
                        lambda *_a, a=ax: QTimer.singleShot(0, partial(start, app, a)))

    try:
        app.add_context_menu(context)
    except Exception:  # noqa: BLE001
        log.exception("Simetria: menu do botão direito indisponível")
    log.info("Simetria %s carregada de %s", __version__, _HERE)
