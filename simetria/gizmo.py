# SPDX-License-Identifier: MIT
"""A ferramenta interativa: o gizmo da Simetria.

* Planos coloridos (um por eixo ativo): arraste para MOVER a simetria.
* Anéis (vermelho = X, verde = Y, azul = Z): arraste para GIRAR,
  em passos (padrão 5°; Shift = livre).
* Digite um valor e Enter depois de arrastar: distância ou ângulo exato.
* X / Y / Z liga e desliga eixos, C liga/desliga o corte, F inverte o lado,
  R zera a rotação.
* Botão direito: menu com tudo isso, inverter lado por eixo, centralizar
  e mover o plano para o mínimo/máximo, aplicar e cancelar.
* A alinha o plano a uma face clicada; P faz o plano passar por um ponto
  (vértice ou ponto de uma face).
* O gizmo tem tamanho fixo na tela; com o corte ligado, uma seta em cada
  plano mostra o lado que fica.
* Enter aplica: as metades viram UMA geometria, com a costura soldada.
  Esc cancela e devolve o original. A barra também tem Aplicar/Cancelar.

Fica num submódulo de propósito: o IngeTrazo só põe no menu as classes
``Tool`` definidas no próprio arquivo do plugin, e esta ferramenta é
ativada pelo menu da extensão, não como comando de um clique.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import (QColor, QGuiApplication, QPen, QPolygonF,
                           QQuaternion, QVector3D)

from tools.base import Tool

from . import config
from . import geometria as G
from . import operacao as OP

COLORS = {"x": (216, 56, 68), "y": (40, 158, 90), "z": (52, 102, 198)}
HOVER = (255, 185, 0)
RING_SEGS = 72
RING_FACTOR = 1.5
PICK_PX = 8.0
#: Raio do anel na tela, em pixels (o gizmo não muda de tamanho com o zoom).
RING_PX = 115.0
#: Distância, em pixels, para o clique «grudar» num vértice.
SNAP_PX = 12.0
#: Acima disso, a prévia só é recalculada ao soltar o mouse.
HEAVY_FACES = 4000

#: A ferramenta aberta agora (para a barra e o menu: Aplicar/Cancelar).
ACTIVE = None


def _sync_ui() -> None:
    try:
        from . import _sync_bar
        _sync_bar()
    except Exception:  # noqa: BLE001
        pass


def to_select_tool(viewport) -> None:
    win = viewport.window() if hasattr(viewport, "window") else None
    fn = getattr(win, "_activate_tool", None)
    try:
        if callable(fn):
            fn("select")
            return
    except Exception:  # noqa: BLE001
        pass
    viewport.set_active_tool(None)


def _closest_param(ro, rd, lo, ld):
    """Parâmetro, na reta (lo, ld), do ponto mais próximo do raio."""
    w0 = ro - lo
    a = G.dot(rd, rd)
    b = G.dot(rd, ld)
    c = G.dot(ld, ld)
    d = G.dot(rd, w0)
    e = G.dot(ld, w0)
    den = a * c - b * b
    if abs(den) < 1e-12:
        return None
    return (a * e - b * d) / den


def _ray_plane(ro, rd, po, pn):
    den = G.dot(rd, pn)
    if abs(den) < 1e-12:
        return None
    t = G.dot(po - ro, pn) / den
    if t < 0:
        return None
    return ro + rd * t


def _newell(poly):
    n = QVector3D(0, 0, 0)
    k = len(poly)
    for i in range(k):
        a, b = poly[i], poly[(i + 1) % k]
        n += QVector3D((a.y() - b.y()) * (a.z() + b.z()),
                       (a.z() - b.z()) * (a.x() + b.x()),
                       (a.x() - b.x()) * (a.y() + b.y()))
    return n.normalized() if n.length() > 1e-12 else None


def _ray_tri(ro, rd, a, b, c):
    """Möller–Trumbore: distância ao longo do raio, ou None."""
    e1, e2 = b - a, c - a
    pv = QVector3D.crossProduct(rd, e2)
    det = G.dot(e1, pv)
    if abs(det) < 1e-12:
        return None
    inv = 1.0 / det
    tv = ro - a
    u = G.dot(tv, pv) * inv
    if u < -1e-9 or u > 1 + 1e-9:
        return None
    qv = QVector3D.crossProduct(tv, e1)
    v = G.dot(rd, qv) * inv
    if v < -1e-9 or u + v > 1 + 1e-9:
        return None
    t = G.dot(e2, qv) * inv
    return t if t > 1e-9 else None


def _ray_poly(ro, rd, poly):
    """Interseção do raio com um polígono (plano + ponto dentro), ou None."""
    n = _newell(poly)
    if n is None:
        return None
    hit = _ray_plane(ro, rd, poly[0], n)
    if hit is None:
        return None
    # dentro? (projeta no plano dominante e testa par/ímpar)
    ax = max(range(3), key=lambda i: abs((n.x(), n.y(), n.z())[i]))
    def uv(p):
        c = (p.x(), p.y(), p.z())
        return [c[i] for i in range(3) if i != ax]
    hx, hy = uv(hit)
    pts = [uv(p) for p in poly]
    inside = False
    k = len(pts)
    for i in range(k):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % k]
        if (y1 > hy) != (y2 > hy):
            xi = x1 + (hy - y1) * (x2 - x1) / (y2 - y1)
            if xi > hx:
                inside = not inside
    if not inside:
        return None
    return (hit - ro).length(), hit, n


def _seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 <= 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    qx, qy = ax + t * dx - px, ay + t * dy - py
    return math.hypot(qx, qy)


class SimetriaTool(Tool):
    name = "Simetria"
    description = "Simetria ao vivo com gizmo: mova e gire o plano, Enter aplica."
    uses_snap = False
    allow_inferences = False
    vcb_label = "Simetria"
    wireframe_color = (0.12, 0.12, 0.12, 1.0)
    wireframe_depth_tested = True

    def __init__(self, axes: str | None = None, plane: int | None = None,
                 keep_pos: bool | None = None,
                 slice_: bool | None = None) -> None:
        self._init_axes = axes
        self._init_plane = plane
        self._init_keep = keep_pos
        self._init_slice = slice_
        self._lo = self._hi = None
        self._obj_origin = None
        self.pick_mode = None      # None | ("face", eixo) | ("point", None)
        self.pick_hit = None       # (ponto, normal, polígono|None, vértice?)
        self.targets = None
        self.st = None
        self.sources = []
        self._hide = None
        self._faces = []
        self._lines = []
        self._heavy = False
        self._size = 1.0
        self.hover = None
        self.drag = None
        self.last = None
        self._done = False
        self._viewport = None

    # ---- ciclo de vida ------------------------------------------------------
    def on_activate(self, viewport) -> None:
        self._viewport = viewport
        scene = viewport.scene
        t = OP.Targets(scene)
        if not t:
            viewport.flash_status(
                "Simetria: selecione faces, arestas, grupos ou componentes.", 4000)
            self._done = True
            QTimer.singleShot(0, lambda: to_select_tool(viewport))
            return
        self.targets = t
        self.sources = t.sources(scene)          # antes de esconder
        self._heavy = sum(len(s.faces) for s in self.sources) > HEAVY_FACES
        lo, hi = t.bounds(scene)
        if lo is None:
            lo = hi = QVector3D(0, 0, 0)
        self._lo, self._hi = QVector3D(lo), QVector3D(hi)
        self._obj_origin = self._object_origin(t)
        self._size = max((hi - lo).length() * 0.5 * 0.8, 0.3)
        axes = self._init_axes or config.last_axes()
        plane = 0 if self._init_plane is None else self._init_plane
        keep = True if self._init_keep is None else self._init_keep
        cut = (config.slice_default() if self._init_slice is None
               else self._init_slice)
        self.st = G.Settings(self._plane_point(plane), active=axes,
                             flip="" if keep else axes, slice_=cut)
        config.set_last_axes(axes)
        self._hide = t.hide(scene)
        self._rebuild()
        global ACTIVE
        ACTIVE = self
        _sync_ui()
        if t.skipped:
            viewport.flash_status(
                f"Simetria: {t.skipped} objeto(s) ignorado(s) (bloqueados ou "
                "dentro de outro grupo).", 5000)
        self.refresh_hint(viewport)
        viewport.update()

    def on_deactivate(self, viewport) -> None:
        # Trocar de ferramenta também aplica.
        self._finish(viewport, apply=True, switch=False)

    @staticmethod
    def _object_origin(t):
        """A origem do objeto: a da instância, se for UM componente; senão
        a origem do modelo."""
        if len(t.groups) == 1 and not (t.faces or t.edges):
            m = getattr(t.groups[0], "xform", None)
            if m is not None:
                try:
                    return m.map(QVector3D(0, 0, 0))
                except Exception:  # noqa: BLE001
                    pass
        return QVector3D(0, 0, 0)

    def _plane_point(self, mode: int) -> QVector3D:
        lo, hi = self._lo, self._hi
        if lo is None:
            return QVector3D(0, 0, 0)
        if mode == 1:
            return QVector3D(lo)
        if mode == 2:
            return QVector3D(hi)
        if mode == 3:
            return QVector3D(self._obj_origin or QVector3D(0, 0, 0))
        return (lo + hi) * 0.5

    @property
    def is_open(self) -> bool:
        return not self._done and self.st is not None

    def _finish(self, viewport, apply: bool, switch: bool) -> None:
        global ACTIVE
        if self._done:
            return
        self._done = True
        if ACTIVE is self:
            ACTIVE = None
        _sync_ui()
        scene = viewport.scene
        if self._hide is not None:
            self._hide.undo(scene)
            self._hide = None
        self._faces = []
        self._lines = []
        if apply and self.targets:
            ok = viewport.history.execute(OP.make_command(self.targets, self.st))
            viewport.flash_status("Simetria aplicada." if ok else
                                  "Simetria: não foi possível aplicar "
                                  "(veja o log).", 4000)
        else:
            scene.selection = set(self.targets.selection) if self.targets else set()
            viewport.flash_status("Simetria cancelada.", 2500)
        if hasattr(viewport, "notify_scene_changed"):
            viewport.notify_scene_changed()
        if switch:
            QTimer.singleShot(0, lambda: self._leave(viewport))

    def _leave(self, viewport) -> None:
        # Só sai se ainda for a ferramenta ativa: um gizmo novo aberto
        # nesse meio-tempo não pode ser fechado (e aplicado) por este.
        if getattr(viewport, "active_tool", self) is self:
            to_select_tool(viewport)

    # ---- prévia ---------------------------------------------------------------
    def _rebuild(self) -> None:
        if not self.st:
            return
        try:
            mesh = OP.preview_mesh(self.sources, self.st)
        except Exception:  # noqa: BLE001 - a prévia nunca derruba a ferramenta
            import logging
            logging.getLogger("ingetrazo.plugins.simetria").exception("prévia")
            return
        self._faces = list(mesh.faces)
        self._lines = [(QVector3D(e.a), QVector3D(e.b)) for e in mesh.edges
                       if not getattr(e, "soft", False)]

    def preview_faces(self):
        return self._faces

    def rubber_band_lines(self):
        return self._lines

    # ---- tamanho fixo na tela -------------------------------------------------
    def _fit_screen(self, viewport) -> None:
        """Ajusta o tamanho do gizmo para o anel ter RING_PX na tela."""
        if self.drag is not None or not self.st:
            return
        w2p = getattr(viewport, "_world_to_pixel", None)
        ray = getattr(viewport, "_pixel_to_ray", None)
        if w2p is None or ray is None:
            return
        o = self.st.origin
        p0 = w2p(o)
        if p0 is None:
            return
        _ro, rd = ray(*p0)
        if rd is None:
            return
        u = QVector3D.crossProduct(rd, QVector3D(0, 0, 1))
        if u.length() < 1e-6:
            u = QVector3D.crossProduct(rd, QVector3D(1, 0, 0))
        u.normalize()
        # Mede com um passo do tamanho atual (evita erro numérico em
        # cenas muito grandes ou muito pequenas).
        step = max(self._size, 1e-6)
        p1 = w2p(o + u * step)
        if p1 is None:
            return
        px = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / step
        if px > 1e-9:
            self._size = RING_PX / RING_FACTOR / px

    # ---- alças ------------------------------------------------------------------
    def _axes(self):
        return {a: QVector3D(v).normalized() for a, v in self.st.axes.items()}

    def _others(self, a):
        return [b for b in "xyz" if b != a]

    def _quad(self, a):
        ax = self._axes()
        o = self.st.origin
        s = self._size
        b, c = self._others(a)
        return [o + ax[b] * (u * s) + ax[c] * (v * s)
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    def _ring(self, a):
        ax = self._axes()
        o = self.st.origin
        r = self._size * RING_FACTOR
        b, c = self._others(a)
        out = []
        for i in range(RING_SEGS + 1):
            t = 2 * math.pi * i / RING_SEGS
            out.append(o + ax[b] * (math.cos(t) * r) + ax[c] * (math.sin(t) * r))
        return out

    def _pick(self, viewport, x, y):
        w2p = getattr(viewport, "_world_to_pixel", None)
        if w2p is None or not self.st:
            return None
        best, bestd = None, PICK_PX
        for a in "xyz":
            pts = [w2p(p) for p in self._ring(a)]
            for p, q in zip(pts, pts[1:]):
                if p is None or q is None:
                    continue
                d = _seg_dist(x, y, p, q)
                if d < bestd:
                    best, bestd = ("ring", a), d
        ring, ring_d = best, bestd
        cands = []
        for a in self.st.active:
            pts = [w2p(p) for p in self._quad(a)]
            if any(p is None for p in pts):
                continue
            poly = QPolygonF([QPointF(*p) for p in pts])
            if poly.containsPoint(QPointF(x, y), Qt.OddEvenFill):
                mx = sum(p[0] for p in pts) / 4.0
                my = sum(p[1] for p in pts) / 4.0
                cands.append(((mx - x) ** 2 + (my - y) ** 2, a))
        # Dentro de um plano, o anel só ganha bem em cima da linha.
        if ring is not None and (not cands or ring_d <= 3.5):
            return ring
        if cands:
            return ("plane", min(cands)[1])
        return None

    # ---- mouse --------------------------------------------------------------------
    def on_screen_hover(self, viewport, pos) -> bool:
        if self._done or not self.st:
            return False
        if self.pick_mode:
            self.pick_hit = self._geometry_hit(viewport, pos.x(), pos.y())
            viewport.update()
            return True
        self._fit_screen(viewport)
        h = self._pick(viewport, pos.x(), pos.y())
        if h != self.hover:
            self.hover = h
            viewport.update()
        return h is not None

    def on_screen_press(self, viewport, pos) -> bool:
        if self._done or not self.st:
            return False
        if self.pick_mode:
            self._pick_click(viewport, pos.x(), pos.y())
            return True
        self._fit_screen(viewport)
        h = self._pick(viewport, pos.x(), pos.y())
        if h is None:
            return False
        ro, rd = viewport._pixel_to_ray(pos.x(), pos.y())
        if ro is None:
            return False
        kind, a = h
        axis = self._axes()[a]
        o0 = QVector3D(self.st.origin)
        drag = {"type": kind, "axis_name": a, "axis": axis, "o0": o0,
                "st0": self.st.copy(), "value": 0.0}
        if kind == "plane":
            t0 = _closest_param(ro, rd, o0, axis)
            if t0 is None:
                return False
            drag["t0"] = t0
        else:
            hit = _ray_plane(ro, rd, o0, axis)
            if hit is None or (hit - o0).length() < 1e-9:
                return False
            drag["v0"] = (hit - o0).normalized()
        self.drag = drag
        return True

    def on_screen_drag(self, viewport, pos) -> None:
        d = self.drag
        if d is None:
            return
        ro, rd = viewport._pixel_to_ray(pos.x(), pos.y())
        if ro is None:
            return
        if d["type"] == "plane":
            t = _closest_param(ro, rd, d["o0"], d["axis"])
            if t is None:
                return
            d["value"] = t - d["t0"]
        else:
            hit = _ray_plane(ro, rd, d["o0"], d["axis"])
            if hit is None:
                return
            v = hit - d["o0"]
            if v.length() < 1e-9:
                return
            v0 = d["v0"]
            ang = math.degrees(math.atan2(
                G.dot(QVector3D.crossProduct(v0, v), d["axis"]), G.dot(v0, v)))
            step = config.rotation_step()
            free = bool(QGuiApplication.keyboardModifiers() & Qt.ShiftModifier)
            if step > 0 and not free:
                ang = round(ang / step) * step
            d["value"] = ang
        self._set_value(d, d["value"], rebuild=not self._heavy)
        viewport.update()

    def on_screen_release(self, viewport, pos) -> None:
        if self.drag is None:
            return
        self.last = self.drag
        self.drag = None
        if self._heavy:
            self._rebuild()
        self.refresh_hint(viewport)
        viewport.update()

    def _set_value(self, d, value, rebuild=True) -> None:
        st = d["st0"].copy()
        if d["type"] == "plane":
            st.origin = d["o0"] + d["axis"] * value
        else:
            q = QQuaternion.fromAxisAndAngle(d["axis"], value)
            st.axes = {a: q.rotatedVector(v) for a, v in st.axes.items()}
        st.active, st.flip, st.slice = self.st.active, self.st.flip, self.st.slice
        self.st = st
        if rebuild:
            self._rebuild()

    # ---- valor digitado ------------------------------------------------------
    def _current(self):
        return self.drag or self.last

    def value_is_unitless(self) -> bool:
        cur = self._current()
        return bool(cur and cur["type"] == "ring")

    def on_value(self, viewport, value) -> bool:
        if isinstance(value, tuple) or self.last is None:
            return False
        d = self.last
        d["value"] = float(value)
        self._set_value(d, d["value"])
        viewport.update()
        return True

    def value_label(self):
        cur = self._current()
        if cur is None or not self.st:
            return None
        if cur["type"] == "ring":
            return (f"{cur['value']:.1f}°", self.st.origin)
        try:
            from core.units import fmt_len
            text = fmt_len(cur["value"])
        except Exception:  # noqa: BLE001
            text = f"{cur['value']:.3f} m"
        return (text, self.st.origin)

    # ---- teclado ---------------------------------------------------------------
    _KEYS = (Qt.Key_X, Qt.Key_Y, Qt.Key_Z, Qt.Key_C, Qt.Key_F, Qt.Key_R,
             Qt.Key_A, Qt.Key_P)

    def claims_key(self, key, modifiers) -> bool:
        """Toma X/Y/Z/C/F/R/A/P dos atalhos da janela enquanto o gizmo está
        aberto (senão a letra trocaria de ferramenta) — exceto quando se
        está digitando um valor ("20cm")."""
        if self._done or not self.st or key not in self._KEYS:
            return False
        if modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return False
        vp = getattr(self, "_viewport", None)
        return not (vp is not None and getattr(vp, "_value_buffer", ""))

    def on_key(self, viewport, key, modifiers) -> bool:
        if self._done or not self.st:
            return False
        if key in (Qt.Key_Return, Qt.Key_Enter):
            if getattr(viewport, "_value_buffer", ""):
                return False
            self.apply(viewport)
            return True
        if getattr(viewport, "_value_buffer", ""):
            return False             # digitando um valor ("20cm"…)
        if modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return False
        letters = {Qt.Key_X: "x", Qt.Key_Y: "y", Qt.Key_Z: "z"}
        if key in letters:
            self.toggle_axis(viewport, letters[key])
        elif key == Qt.Key_C:
            self.toggle_slice(viewport)
        elif key == Qt.Key_F:
            self.flip_all(viewport)
        elif key == Qt.Key_R:
            self.reset_rotation(viewport)
        elif key == Qt.Key_A:
            self.start_pick(viewport, "face", self.st.active[0])
        elif key == Qt.Key_P:
            self.start_pick(viewport, "point")
        else:
            return False
        return True

    # ---- ações (teclas, menu do botão direito e barra) ------------------------
    def _changed(self, viewport) -> None:
        self._rebuild()
        self.refresh_hint(viewport)
        viewport.update()

    def toggle_axis(self, viewport, a: str) -> None:
        act = self.st.active
        new = "".join(b for b in "xyz" if (b != a and b in act) or
                      (b == a and a not in act))
        if not new:
            viewport.flash_status("Simetria: pelo menos um eixo.", 2000)
            return
        self.st.active = new
        self.st.flip = "".join(b for b in self.st.flip if b in new)
        config.set_last_axes(new)
        self._changed(viewport)

    def toggle_slice(self, viewport) -> None:
        self.st.slice = not self.st.slice
        config.set_slice_default(self.st.slice)
        _sync_ui()
        viewport.flash_status("Corte: ligado" if self.st.slice
                              else "Corte: desligado", 2000)
        self._changed(viewport)

    def flip_axis(self, viewport, a: str) -> None:
        if a not in self.st.active:
            return
        if a in self.st.flip:
            self.st.flip = self.st.flip.replace(a, "")
        else:
            self.st.flip = "".join(b for b in "xyz"
                                   if b in self.st.flip or b == a)
        lado = "negativo (−)" if a in self.st.flip else "positivo (+)"
        viewport.flash_status(f"Lado {a.upper()} mantido: {lado}.", 2000)
        self._changed(viewport)

    def flip_all(self, viewport) -> None:
        self.st.flip = "" if self.st.flip else self.st.active
        viewport.flash_status("Lado mantido invertido.", 2000)
        self._changed(viewport)

    def reset_rotation(self, viewport) -> None:
        self.st.axes = {"x": QVector3D(1, 0, 0), "y": QVector3D(0, 1, 0),
                        "z": QVector3D(0, 0, 1)}
        viewport.flash_status("Rotação zerada.", 2000)
        self._changed(viewport)

    def move_plane(self, viewport, mode: int) -> None:
        """Leva o plano ao centro / mínimo / máximo / origem do objeto."""
        self.st.origin = self._plane_point(mode)
        self.last = None
        viewport.flash_status(f"Plano: {config.PLANES[mode]}.", 2000)
        self._changed(viewport)

    def set_step(self, viewport, value: float) -> None:
        config.set_rotation_step(value)
        _sync_ui()
        self.refresh_hint(viewport)

    def apply(self, viewport) -> None:
        self._finish(viewport, apply=True, switch=True)

    def cancel(self, viewport) -> None:
        self._finish(viewport, apply=False, switch=True)

    # ---- alinhar a uma face / passar por um ponto ---------------------------
    def start_pick(self, viewport, kind: str, axis: str | None = None) -> None:
        self.pick_mode = (kind, axis)
        self.pick_hit = None
        self.hover = None
        if kind == "face":
            viewport.flash_status(f"Clique numa face para alinhar o plano "
                                  f"{axis.upper()} (Esc volta).", 4000)
        else:
            viewport.flash_status("Clique num vértice ou numa face: o plano "
                                  "passa por ali (Esc volta).", 4000)
        self.refresh_hint(viewport)
        viewport.update()

    def stop_pick(self, viewport) -> None:
        self.pick_mode = None
        self.pick_hit = None
        self.refresh_hint(viewport)
        viewport.update()

    def _polys(self):
        """Polígonos (em coordenadas do mundo) onde dá para clicar: os
        originais (escondidos durante a prévia) e a prévia."""
        for src in self.sources:
            for outer, _h, _a in src.faces:
                yield outer
        for f in self._faces:
            vs = getattr(f, "vertices", None)
            if vs:
                yield [QVector3D(p) for p in vs]

    def _scene_face(self, viewport, x, y):
        """Uma face do resto do modelo (fora da seleção), pelo viewport."""
        fn = getattr(viewport, "pick_face_any", None)
        if not callable(fn):
            return None
        try:
            res = fn(x, y)
        except Exception:  # noqa: BLE001
            return None
        face, group = res if isinstance(res, tuple) else (res, None)
        if face is None:
            return None
        poly = [QVector3D(p) for p in getattr(face, "vertices", [])]
        m = getattr(group, "xform", None) if group is not None else None
        if m is not None:
            poly = [m.map(p) for p in poly]
        return poly or None

    def _geometry_hit(self, viewport, x, y):
        ray = getattr(viewport, "_pixel_to_ray", None)
        if ray is None:
            return None
        ro, rd = ray(x, y)
        if ro is None or rd is None:
            return None
        rd = rd.normalized()
        best = None
        polys = list(self._polys())
        extra = self._scene_face(viewport, x, y)
        if extra:
            polys.append(extra)
        for poly in polys:
            if len(poly) < 3:
                continue
            r = _ray_poly(ro, rd, poly)
            if r is not None and (best is None or r[0] < best[0]):
                best = (r[0], r[1], r[2], poly)
        if self.pick_mode and self.pick_mode[0] == "point":
            w2p = getattr(viewport, "_world_to_pixel", None)
            if w2p is not None:
                near, nd = None, SNAP_PX
                # Só vértices reais (a peça original e o resto do modelo):
                # os da cópia espelhada mudam de lugar quando o plano anda.
                cands = [p for src in self.sources
                         for outer, _h, _a in src.faces for p in outer]
                if extra:
                    cands += extra
                for src in self.sources:
                    for a, b in src.edges:
                        cands += [a, b]
                for p in cands:
                    sp = w2p(p)
                    if sp is None:
                        continue
                    d = math.hypot(sp[0] - x, sp[1] - y)
                    if d < nd:
                        near, nd = p, d
                if near is not None:
                    return (QVector3D(near), None, None, True)
        if best is None:
            return None
        _t, hit, n, poly = best
        # normal virada para a câmera
        if G.dot(n, rd) > 0:
            n = -n
        return (hit, n, poly, False)

    def _pick_click(self, viewport, x, y) -> None:
        hit = self._geometry_hit(viewport, x, y)
        kind, axis = self.pick_mode
        if hit is None:
            viewport.flash_status("Simetria: nada aqui — clique numa face "
                                  "ou num vértice (Esc volta).", 2500)
            return
        point, n, _poly, _vert = hit
        if kind == "face":
            if n is None:
                viewport.flash_status("Simetria: clique numa face.", 2500)
                return
            cur = QVector3D(self.st.axes[axis]).normalized()
            out = QVector3D(n)            # para fora da face (para a câmera)
            if G.dot(cur, n) < 0:
                n = -n
            q = QQuaternion.rotationTo(cur, n)
            self.st.axes = {a: q.rotatedVector(v)
                            for a, v in self.st.axes.items()}
            self.st.origin = QVector3D(point)
            # Fica o lado de DENTRO da peça: a face vira o espelho e a cópia
            # nasce do outro lado (senão o corte deixaria tudo vazio).
            inward = G.dot(self.st.axes[axis], out) < 0
            flip = self.st.flip.replace(axis, "")
            if not inward:
                flip = "".join(b for b in "xyz" if b in flip or b == axis)
            self.st.flip = flip
            msg = (f"Plano {axis.upper()} alinhado à face (espelha através "
                   "dela; F ou botão direito troca o lado).")
        else:
            self.st.origin = QVector3D(point)
            msg = "Plano passa pelo ponto."
        self.last = None
        self.pick_mode = None
        self.pick_hit = None
        viewport.flash_status(msg, 2500)
        self._changed(viewport)

    # ---- menu do botão direito -------------------------------------------------
    def context_menu(self, viewport, global_pos) -> bool:
        """O menu da própria ferramenta (como o do gizmo no SketchUp)."""
        if not self.is_open or self.drag is not None:
            return False
        from PySide6.QtWidgets import QMenu, QWidget
        menu = QMenu(viewport) if isinstance(viewport, QWidget) else QMenu()
        self.fill_menu(menu, viewport)
        menu.exec(global_pos)
        return True

    def fill_menu(self, menu, viewport) -> None:
        def later(fn, *args):
            return lambda *_a: QTimer.singleShot(0, lambda: fn(viewport, *args)
                                                 if self.is_open else None)

        for a in "xyz":
            act = menu.addAction(f"Eixo {a.upper()}\t{a.upper()}",
                                 later(self.toggle_axis, a))
            act.setCheckable(True)
            act.setChecked(a in self.st.active)
        cut = menu.addAction("Cortar (manter só um lado)\tC",
                             later(self.toggle_slice))
        cut.setCheckable(True)
        cut.setChecked(bool(self.st.slice))
        menu.addSeparator()
        for a in "xyz":
            lado = "−" if a in self.st.flip else "+"
            act = menu.addAction(f"Inverter lado {a.upper()} (mantido: {lado})",
                                 later(self.flip_axis, a))
            act.setEnabled(a in self.st.active)
        menu.addAction("Inverter todos os lados\tF", later(self.flip_all))
        menu.addSeparator()
        if len(self.st.active) == 1:
            a0 = self.st.active
            menu.addAction(f"Alinhar plano {a0.upper()} a uma face…\tA",
                           later(self.start_pick, "face", a0))
        else:
            al = menu.addMenu("Alinhar plano a uma face…")
            for a in self.st.active:
                al.addAction(f"Plano {a.upper()}" +
                             ("\tA" if a == self.st.active[0] else ""),
                             later(self.start_pick, "face", a))
        menu.addAction("Passar plano por um ponto…\tP",
                       later(self.start_pick, "point"))
        menu.addAction("Centralizar gizmo no objeto", later(self.move_plane, 0))
        pos = menu.addMenu("Mover plano para")
        for i, label in enumerate(config.PLANES):
            pos.addAction(label, later(self.move_plane, i))
        steps = menu.addMenu(f"Passo de rotação ({config.step_label()})")
        for v in (1, 5, 10, 15, 30, 45, 90, 0):
            act = steps.addAction("Livre" if v == 0 else f"{v}°",
                                  later(self.set_step, float(v)))
            act.setCheckable(True)
            act.setChecked(abs(config.rotation_step() - v) < 1e-6)
        menu.addAction("Zerar rotação do gizmo\tR", later(self.reset_rotation))
        menu.addSeparator()
        menu.addAction("✔ Aplicar simetria (unir em geometria)\tEnter",
                       later(self.apply))
        menu.addAction("✖ Cancelar simetria (voltar ao original)\tEsc",
                       later(self.cancel))

    def on_cancel(self, viewport) -> None:
        if self.pick_mode:
            self.stop_pick(viewport)
            return
        if self.drag is not None:
            self.st = self.drag["st0"].copy()
            self.drag = None
            self._rebuild()
            viewport.update()
            return
        self.cancel(viewport)

    def status_clause(self) -> str:
        if not self.st:
            return ""
        if self.pick_mode:
            kind, axis = self.pick_mode
            if kind == "face":
                return (f"Simetria · clique numa FACE para alinhar o plano "
                        f"{axis.upper()} · ESC volta")
            return ("Simetria · clique num VÉRTICE ou numa face: o plano passa "
                    "por ali · ESC volta")
        eixos = "".join(a.upper() for a in self.st.active)
        corte = "ligado" if self.st.slice else "desligado"
        return (f"Simetria {eixos} · arraste PLANO = mover, ANEL = girar "
                f"(passo {config.step_label()}, Shift livre) · X/Y/Z eixos · "
                f"C corte ({corte}) · F inverte lado · R zera rotação · "
                "A alinha à face · P passa por ponto · "
                "botão direito = opções · ENTER aplica · ESC cancela")

    # ---- desenho -----------------------------------------------------------------
    def draw_overlay(self, viewport, painter) -> None:
        if self._done or not self.st:
            return
        w2p = getattr(viewport, "_world_to_pixel", None)
        if w2p is None:
            return
        self._fit_screen(viewport)
        cur = self.drag
        active_handle = (cur["type"], cur["axis_name"]) if cur else self.hover

        for a in self.st.active:
            pts = [w2p(p) for p in self._quad(a)]
            if any(p is None for p in pts):
                continue
            hot = active_handle == ("plane", a)
            r, g, b = HOVER if hot else COLORS[a]
            painter.setPen(QPen(QColor(r, g, b), 2.4 if hot else 1.3))
            painter.setBrush(QColor(r, g, b, 95 if hot else 40))
            painter.drawPolygon(QPolygonF([QPointF(*p) for p in pts]))
        painter.setBrush(Qt.NoBrush)

        for a in "xyz":
            pts = [w2p(p) for p in self._ring(a)]
            hot = active_handle == ("ring", a)
            r, g, b = HOVER if hot else COLORS[a]
            painter.setPen(QPen(QColor(r, g, b), 3.5 if hot else 1.8))
            for p, q in zip(pts, pts[1:]):
                if p is not None and q is not None:
                    painter.drawLine(QPointF(*p), QPointF(*q))

        o = self.st.origin
        ax = self._axes()
        po = w2p(o)
        for a in "xyz":
            tip = w2p(o + ax[a] * (self._size * RING_FACTOR))
            if po is None or tip is None:
                continue
            r, g, b = COLORS[a]
            pen = QPen(QColor(r, g, b), 2.0)
            if a not in self.st.active:
                pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.drawLine(QPointF(*po), QPointF(*tip))
            painter.drawText(QPointF(tip[0] + 4, tip[1] - 4), a.upper())
        if po is not None:
            painter.setPen(QPen(QColor(30, 30, 30), 1))
            painter.setBrush(QColor(255, 255, 255))
            painter.drawEllipse(QPointF(*po), 4, 4)
            painter.setBrush(Qt.NoBrush)

        if self.st.slice:
            self._draw_keep_arrows(viewport, painter)
        if cur and cur["type"] == "ring":
            self._draw_ticks(viewport, painter, cur)
        if self.pick_mode:
            self._draw_pick(viewport, painter)

    def _draw_keep_arrows(self, viewport, painter) -> None:
        """Uma seta por plano ativo, apontando para o lado que FICA."""
        w2p = viewport._world_to_pixel
        ax = self._axes()
        s = self._size
        for a in self.st.active:
            b, c = self._others(a)
            base = self.st.origin + ax[b] * (s * 0.55) + ax[c] * (s * 0.55)
            tip = base + self.st.keep_normal(a) * (s * 0.6)
            p0, p1 = w2p(base), w2p(tip)
            if p0 is None or p1 is None:
                continue
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dy)
            r, g, b_ = COLORS[a]
            col = QColor(r, g, b_)
            pen = QPen(col, 4)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            if ln < 6:          # seta de frente para a câmera: só um alvo
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QPointF(*p0), 6, 6)
                painter.setBrush(col)
                painter.drawEllipse(QPointF(*p0), 2.5, 2.5)
                painter.setBrush(Qt.NoBrush)
                continue
            ux, uy = dx / ln, dy / ln
            head = min(14.0, ln * 0.6)
            back = (p1[0] - ux * head, p1[1] - uy * head)
            painter.drawLine(QPointF(*p0), QPointF(*back))
            painter.setPen(QPen(col.darker(130), 1))
            painter.setBrush(col)
            painter.drawPolygon(QPolygonF([
                QPointF(*p1),
                QPointF(back[0] - uy * head * 0.55, back[1] + ux * head * 0.55),
                QPointF(back[0] + uy * head * 0.55, back[1] - ux * head * 0.55)]))
            # rótulo com fundo claro, legível sobre os anéis
            fm = painter.fontMetrics()
            tw, th = fm.horizontalAdvance("fica"), fm.height()
            tx, ty = p1[0] + 7, p1[1] + 4
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 210))
            painter.drawRoundedRect(tx - 3, ty - fm.ascent() - 1,
                                    tw + 6, th + 2, 3, 3)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(col.darker(150), 1))
            painter.drawText(QPointF(tx, ty), "fica")

    def _draw_pick(self, viewport, painter) -> None:
        hit = self.pick_hit
        if hit is None:
            return
        w2p = viewport._world_to_pixel
        point, n, poly, vert = hit
        col = QColor(*HOVER)
        if poly and not vert:
            pts = [w2p(p) for p in poly]
            if all(p is not None for p in pts):
                painter.setPen(QPen(col, 3))
                c = QColor(col)
                c.setAlpha(70)
                painter.setBrush(c)
                painter.drawPolygon(QPolygonF([QPointF(*p) for p in pts]))
                painter.setBrush(Qt.NoBrush)
        pp = w2p(point)
        if pp is None:
            return
        if n is not None and self.pick_mode and self.pick_mode[0] == "face":
            tip = w2p(point + n * (self._size * 0.6))
            if tip is not None:
                painter.setPen(QPen(QColor(*COLORS[self.pick_mode[1]]), 3))
                painter.drawLine(QPointF(*pp), QPointF(*tip))
        painter.setPen(QPen(QColor(30, 30, 30), 1.5))
        painter.setBrush(col if vert else QColor(255, 255, 255))
        painter.drawEllipse(QPointF(*pp), 6 if vert else 4, 6 if vert else 4)
        painter.setBrush(Qt.NoBrush)

    def _draw_ticks(self, viewport, painter, d) -> None:
        w2p = viewport._world_to_pixel
        step = config.rotation_step()
        if step < 2:
            step = 15.0
        o = d["o0"]
        axis = d["axis"]
        v0 = d["v0"]
        r = self._size * RING_FACTOR
        r_, g_, b_ = COLORS[d["axis_name"]]
        painter.setPen(QPen(QColor(r_, g_, b_), 1.2))
        n = int(360 // step)
        for k in range(n):
            deg = k * step
            q = QQuaternion.fromAxisAndAngle(axis, deg)
            v = q.rotatedVector(v0)
            big = abs(deg % 45) < 1e-6
            p1 = w2p(o + v * (r * (0.86 if big else 0.93)))
            p2 = w2p(o + v * r)
            if p1 and p2:
                painter.drawLine(QPointF(*p1), QPointF(*p2))
        cur = QQuaternion.fromAxisAndAngle(axis, d["value"]).rotatedVector(v0)
        a0, a1 = w2p(o), w2p(o + v0 * r)
        c1 = w2p(o + cur * r)
        painter.setPen(QPen(QColor(*HOVER), 2.2))
        if a0 and a1:
            painter.drawLine(QPointF(*a0), QPointF(*a1))
        if a0 and c1:
            painter.drawLine(QPointF(*a0), QPointF(*c1))
            painter.setPen(QPen(QColor(20, 20, 20), 1))
            painter.drawText(QPointF(c1[0] + 6, c1[1] - 6), f"{d['value']:.1f}°")
