# SPDX-License-Identifier: MIT
"""Barra de ferramentas «Simetria».

Os ícones são desenhados em código, então não há arquivos de imagem a
instalar. A barra tem um ``objectName`` fixo para que o IngeTrazo lembre
onde o usuário a deixou.
"""
from __future__ import annotations

import logging
from functools import partial

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QMenu, QToolBar, QToolButton

log = logging.getLogger(__name__)

OBJECT_NAME = "simetria_toolbar"

AXIS_COLOR = {"x": QColor(214, 48, 49), "y": QColor(39, 160, 72),
              "z": QColor(40, 110, 220)}
BODY = QColor(225, 140, 70)
EDGE = QColor(70, 70, 70)
RING = QColor(245, 180, 0)
SIZE = 64


def _canvas():
    pm = QPixmap(SIZE, SIZE)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    return pm, p


def _shape(vertical: bool):
    """Meia peça em «L» de um lado do plano, e o seu espelho."""
    pts = [(6, 12), (28, 12), (28, 52), (6, 52), (6, 40), (18, 40), (18, 24), (6, 24)]
    half = [QPointF(x, y) for x, y in pts]
    mirror = [QPointF(SIZE - x, y) for x, y in pts]
    if not vertical:        # plano horizontal: troca x↔y
        half = [QPointF(q.y(), q.x()) for q in half]
        mirror = [QPointF(q.y(), q.x()) for q in mirror]
    return QPolygonF(half), QPolygonF(mirror)


def _halves(p, vertical: bool, ghost: bool = True):
    half, mirror = _shape(vertical)
    p.setPen(QPen(EDGE, 2.5))
    p.setBrush(BODY)
    p.drawPolygon(half)
    if ghost:
        c = QColor(BODY)
        c.setAlpha(110)
        p.setPen(QPen(EDGE, 2, Qt.DotLine))
        p.setBrush(c)
    else:
        p.setPen(QPen(QColor(150, 150, 150), 2, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
    p.drawPolygon(mirror)


def _plane(p, color, vertical: bool):
    pen = QPen(color, 4, Qt.DashLine)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    if vertical:
        p.drawLine(QPointF(32, 3), QPointF(32, 61))
    else:
        p.drawLine(QPointF(3, 32), QPointF(61, 32))


def axis_icon(axis: str) -> QIcon:
    pm, p = _canvas()
    vertical = axis != "z"
    _halves(p, vertical)
    _plane(p, AXIS_COLOR[axis], vertical)
    p.setPen(AXIS_COLOR[axis])
    f = p.font()
    f.setBold(True)
    f.setPixelSize(17)
    p.setFont(f)
    rect = QRectF(36, 44, 26, 20) if vertical else QRectF(42, 0, 22, 20)
    p.drawText(rect, Qt.AlignCenter, axis.upper())
    p.end()
    return QIcon(pm)


def gizmo_icon() -> QIcon:
    """Últimos eixos: plano com o anel de rotação."""
    pm, p = _canvas()
    _halves(p, True)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(RING, 4))
    p.drawEllipse(QRectF(6, 20, 52, 24))
    _plane(p, AXIS_COLOR["x"], True)
    p.setPen(QPen(RING, 4))
    p.drawLine(QPointF(52, 26), QPointF(60, 22))
    p.drawLine(QPointF(52, 26), QPointF(58, 33))
    p.end()
    return QIcon(pm)


def cut_icon() -> QIcon:
    """Cortar: só metade fica; a outra é tracejada e vazia."""
    pm, p = _canvas()
    _halves(p, True, ghost=False)
    _plane(p, QColor(200, 30, 30), True)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(EDGE, 3))
    p.drawEllipse(QRectF(40, 46, 10, 10))
    p.drawEllipse(QRectF(52, 46, 10, 10))
    p.drawLine(QPointF(47, 47), QPointF(60, 30))
    p.drawLine(QPointF(55, 47), QPointF(42, 30))
    p.end()
    return QIcon(pm)


def dialog_icon() -> QIcon:
    """Simetria…: o plano com as três cores e um «…» de opções."""
    pm, p = _canvas()
    _halves(p, True)
    _plane(p, AXIS_COLOR["x"], True)
    p.setPen(Qt.NoPen)
    for i, ax in enumerate("xyz"):
        p.setBrush(AXIS_COLOR[ax])
        p.drawEllipse(QRectF(30 + i * 11, 50, 9, 9))
    p.end()
    return QIcon(pm)


def apply_icon() -> QIcon:
    """Aplicar: as duas metades unidas (losango azul) com um ✓ verde."""
    pm, p = _canvas()
    p.setPen(QPen(QColor(30, 70, 150), 2.5))
    p.setBrush(QColor(70, 130, 230))
    p.drawPolygon(QPolygonF([QPointF(30, 4), QPointF(56, 30),
                             QPointF(30, 56), QPointF(4, 30)]))
    pen = QPen(QColor(255, 255, 255), 3, Qt.DashLine)
    p.setPen(pen)
    p.drawLine(QPointF(30, 8), QPointF(30, 52))
    pen = QPen(QColor(30, 150, 60), 8)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawPolyline(QPolygonF([QPointF(34, 48), QPointF(44, 58), QPointF(60, 36)]))
    p.end()
    return QIcon(pm)


def cancel_icon() -> QIcon:
    """Cancelar: X vermelho."""
    pm, p = _canvas()
    pen = QPen(QColor(205, 35, 35), 11)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(14, 14), QPointF(50, 50))
    p.drawLine(QPointF(50, 14), QPointF(14, 50))
    p.end()
    return QIcon(pm)


def build(app, start, set_step, ask_step, about, version, dialog=None,
          finish=None):
    """Cria a barra na janela do IngeTrazo; ``None`` se não houver janela."""
    from . import config
    window = getattr(app, "window", None)
    if window is None or not hasattr(window, "addToolBar"):
        return None

    def later(fn):
        return lambda *_a: QTimer.singleShot(0, fn)

    bar = QToolBar("Simetria", window)
    bar.setObjectName(OBJECT_NAME)

    if dialog is not None:
        dlg = QAction(dialog_icon(), "Simetria…", bar)
        dlg.setToolTip("Simetria… — escolha eixos, posição do plano, corte "
                       "e lado mantido")
        dlg.setStatusTip(dlg.toolTip())
        dlg.triggered.connect(later(partial(dialog, app)))
        bar.addAction(dlg)

    for ax in ("x", "y", "z"):
        act = QAction(axis_icon(ax), f"Simetria {ax.upper()}", bar)
        act.setToolTip(f"Simetria {ax.upper()} ao vivo — arraste o plano, "
                       "gire o anel, Enter aplica")
        act.setStatusTip(act.toolTip())
        act.triggered.connect(later(partial(start, app, ax)))
        bar.addAction(act)

    last = QAction(gizmo_icon(), "Simetria (últimos eixos)", bar)
    last.setToolTip("Simetria com os últimos eixos usados")
    last.setStatusTip(last.toolTip())
    last.triggered.connect(later(partial(start, app, None)))
    bar.addAction(last)
    bar.addSeparator()

    done_acts = []
    if finish is not None:
        ok = QAction(apply_icon(), "Aplicar simetria", bar)
        ok.setToolTip("Aplicar: une as metades em UMA geometria, com a "
                      "costura soldada (Enter)")
        ok.triggered.connect(later(partial(finish, app, True)))
        no = QAction(cancel_icon(), "Cancelar simetria", bar)
        no.setToolTip("Cancelar: fecha o gizmo e devolve o original (Esc)")
        no.triggered.connect(later(partial(finish, app, False)))
        for a in (ok, no):
            a.setStatusTip(a.toolTip())
            a.setEnabled(False)
            bar.addAction(a)
            done_acts.append(a)
        bar.addSeparator()

    cut = QAction(cut_icon(), "Cortar (manter só um lado)", bar)
    cut.setCheckable(True)
    cut.setChecked(config.slice_default())
    cut.setToolTip("Cortar: ligado = mantém um lado e espelha; desligado = "
                   "espelha a peça inteira (tecla C no gizmo)")
    cut.setStatusTip(cut.toolTip())
    cut.toggled.connect(config.set_slice_default)
    bar.addAction(cut)

    # Passo de rotação: botão com texto («↻ 5°») e menu de valores.
    step_btn = QToolButton(bar)
    step_btn.setPopupMode(QToolButton.InstantPopup)
    step_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
    step_btn.setToolTip("Passo de rotação do gizmo (Shift ao girar = livre)")
    menu = QMenu(step_btn)
    for v in (1, 5, 10, 15, 30, 45, 90, 0):
        a = menu.addAction("Livre" if v == 0 else f"{v}°")
        a.setCheckable(True)
        a.setData(float(v))
        a.triggered.connect(lambda _c=False, val=float(v): set_step(app, val))
    menu.addSeparator()
    menu.addAction("Outro valor…", later(partial(ask_step, app)))
    menu.addSeparator()
    menu.addAction(f"Sobre a Simetria {version}", later(partial(about, app)))
    step_btn.setMenu(menu)

    def sync():
        from . import gizmo
        tool = gizmo.ACTIVE
        open_ = tool is not None and tool.is_open
        for a in done_acts:
            a.setEnabled(open_)
        step_btn.setText(f"↻ {config.step_label()}")
        cut.blockSignals(True)
        cut.setChecked(config.slice_default())
        cut.blockSignals(False)
        for a in menu.actions():
            if a.isCheckable():
                a.setChecked(abs(config.rotation_step() - a.data()) < 1e-6)
    menu.aboutToShow.connect(sync)
    sync()
    bar.addWidget(step_btn)
    bar._simetria_sync = sync

    # Feita em setup(): o IngeTrazo restaura sozinho a posição salva.
    window.addToolBar(Qt.TopToolBarArea, bar)
    bar.show()
    return bar
