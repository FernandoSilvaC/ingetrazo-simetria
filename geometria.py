# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometria da Simetria: cortar no plano, espelhar e soldar a costura.

Tudo aqui é puro (não mexe na cena): recebe polígonos e devolve polígonos,
para servir tanto à prévia ao vivo quanto ao resultado final.
"""
from __future__ import annotations

import math

from PySide6.QtGui import QMatrix4x4, QVector3D

#: Distância (m) abaixo da qual um ponto conta como "no plano".
EPS = 1e-7
#: Tolerância para achar arestas na costura (m).
SEAM_TOL = 1e-5


# ---------------------------------------------------------------------------
# Vetores
# ---------------------------------------------------------------------------

def dot(a: QVector3D, b: QVector3D) -> float:
    return a.x() * b.x() + a.y() * b.y() + a.z() * b.z()


def newell(loop) -> QVector3D:
    """Normal (não normalizada) de Newell de um anel de pontos."""
    nx = ny = nz = 0.0
    n = len(loop)
    for i in range(n):
        a = loop[i]
        b = loop[(i + 1) % n]
        nx += (a.y() - b.y()) * (a.z() + b.z())
        ny += (a.z() - b.z()) * (a.x() + b.x())
        nz += (a.x() - b.x()) * (a.y() + b.y())
    return QVector3D(nx, ny, nz)


def _dedupe(pts, tol=1e-9):
    out = []
    for p in pts:
        if not out or (p - out[-1]).lengthSquared() > tol * tol:
            out.append(QVector3D(p))
    while len(out) > 1 and (out[0] - out[-1]).lengthSquared() <= tol * tol:
        out.pop()
    return out


# ---------------------------------------------------------------------------
# Espelho
# ---------------------------------------------------------------------------

def reflection(origin: QVector3D, normal: QVector3D) -> QMatrix4x4:
    """Reflexão pelo plano (origin, normal), como QMatrix4x4."""
    n = QVector3D(normal).normalized()
    r = QMatrix4x4(
        1 - 2 * n.x() * n.x(), -2 * n.x() * n.y(), -2 * n.x() * n.z(), 0,
        -2 * n.y() * n.x(), 1 - 2 * n.y() * n.y(), -2 * n.y() * n.z(), 0,
        -2 * n.z() * n.x(), -2 * n.z() * n.y(), 1 - 2 * n.z() * n.z(), 0,
        0, 0, 0, 1)
    t_in = QMatrix4x4()
    t_in.translate(-origin)
    t_out = QMatrix4x4()
    t_out.translate(origin)
    return t_out * r * t_in


def combos(axes):
    """Todas as combinações não vazias dos eixos ('x', 'xy', ...)."""
    from itertools import combinations
    axes = list(axes)
    out = []
    for k in range(1, len(axes) + 1):
        out.extend(combinations(axes, k))
    return out


# ---------------------------------------------------------------------------
# Cortar um polígono (com furos) por um plano
# ---------------------------------------------------------------------------

def clip_polygon(outer, holes, origin, keep_normal, eps=EPS):
    """A parte do polígono plano (``outer`` + ``holes``) que fica do lado
    para onde ``keep_normal`` aponta. Devolve ``[(outer, holes), ...]``
    (vazia se nada sobra). Pontos exatamente no plano contam como mantidos.

    Os anéis voltam com o contorno no sentido da normal original e os furos
    no sentido contrário."""
    outer = [QVector3D(p) for p in outer]
    holes = [[QVector3D(p) for p in h] for h in (holes or []) if len(h) >= 3]
    if len(outer) < 3:
        return []
    nf = newell(outer)
    if nf.length() < 1e-14:
        return []
    nf = nf.normalized()
    # Contorno no sentido de nf; furos no contrário.
    rings = [outer]
    for h in holes:
        rings.append(h[::-1] if dot(newell(h), nf) > 0 else h)

    k = QVector3D(keep_normal).normalized()

    def dist(p):
        return dot(p - origin, k)

    dists = [[dist(p) for p in r] for r in rings]
    if all(v >= -eps for ds in dists for v in ds):
        return [(rings[0], rings[1:])]
    if all(v <= eps for v in dists[0]):
        return []

    t = QVector3D.crossProduct(k, nf)
    if t.length() < 1e-12:
        # Face paralela ao plano e ainda assim dos dois lados: impossível
        # além de ruído numérico. Decide pela média.
        avg = sum(dists[0]) / len(dists[0])
        return [(rings[0], rings[1:])] if avg >= 0 else []
    t = t.normalized()

    closed = []          # anéis inteiros mantidos (sem cruzar)
    pieces = []          # trechos [entrada, ..., saída]
    for r, ds in zip(rings, dists):
        ins = [v >= -eps for v in ds]
        if all(ins):
            closed.append(r)
            continue
        if not any(ins):
            continue
        n = len(r)
        start = next(i for i in range(n) if ins[i] and not ins[i - 1])

        def cross(i0, i1):
            a, b = r[i0], r[i1]
            da, db = ds[i0], ds[i1]
            return a + (b - a) * (da / (da - db))

        current = None
        for step in range(n):
            i = (start + step) % n
            prev = (i - 1) % n
            nxt = (i + 1) % n
            if not ins[i]:
                continue
            if not ins[prev]:
                current = [cross(prev, i), QVector3D(r[i])]
            elif current is not None:
                current.append(QVector3D(r[i]))
            if not ins[nxt] and current is not None:
                current.append(cross(i, nxt))
                pts = _dedupe(current)
                if len(pts) >= 2 and any(abs(dist(p)) > eps for p in pts):
                    pieces.append(pts)
                current = None
    if not pieces and not closed:
        return []

    # Liga cada saída à próxima entrada ao longo do plano (sentido +t).
    marks = []
    for idx, pc in enumerate(pieces):
        marks.append((dot(pc[-1], t), 0, idx))   # saída
        marks.append((dot(pc[0], t), 1, idx))    # entrada
    marks.sort()
    link = {}
    used_entries = set()
    exits = [m for m in marks if m[1] == 0]
    entries = [m for m in marks if m[1] == 1]
    for s, _kind, idx in exits:
        best = None
        for se, _k2, jdx in entries:
            if jdx in used_entries:
                continue
            if se >= s - 1e-9:
                best = jdx
                break
        if best is None:
            # numérico: pega a entrada livre mais próxima
            free = [m for m in entries if m[2] not in used_entries]
            if not free:
                continue
            best = min(free, key=lambda m: abs(m[0] - s))[2]
        used_entries.add(best)
        link[idx] = best

    loops = []
    seen = set()
    for idx in range(len(pieces)):
        if idx in seen:
            continue
        loop = []
        cur = idx
        guard = 0
        while cur is not None and cur not in seen and guard <= len(pieces):
            seen.add(cur)
            loop.extend(pieces[cur])
            cur = link.get(cur)
            guard += 1
        loop = _dedupe(loop)
        if len(loop) >= 3:
            loops.append(loop)

    loops.extend(closed)
    outers = []
    hole_list = []
    for lp in loops:
        area = dot(newell(lp), nf)
        if abs(area) < 1e-14:
            continue
        (outers if area > 0 else hole_list).append(lp)
    if not outers:
        return []

    # Distribui os furos para o contorno que os contém.
    u = QVector3D.crossProduct(nf, t).normalized()

    def to2d(p):
        return (dot(p, t), dot(p, u))

    def inside(pt, poly):
        x, y = pt
        c = False
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if xi > x:
                    c = not c
        return c

    outers2d = [[to2d(p) for p in o] for o in outers]
    result = [(o, []) for o in outers]
    for h in hole_list:
        probe = to2d(sum(h, QVector3D()) / len(h))
        # ponto do furo: o centróide pode cair fora em furos côncavos;
        # usa o meio do primeiro lado como alternativa.
        cand = [probe, to2d((h[0] + h[1]) * 0.5)]
        for i, o2 in enumerate(outers2d):
            if any(inside(c, o2) for c in cand):
                result[i][1].append(h)
                break
    return result


def clip_segment(a, b, origin, keep_normal, eps=EPS):
    """A parte do segmento do lado mantido, ou ``None``."""
    k = QVector3D(keep_normal).normalized()
    da = dot(a - origin, k)
    db = dot(b - origin, k)
    if da >= -eps and db >= -eps:
        return QVector3D(a), QVector3D(b)
    if da < -eps and db < -eps:
        return None
    x = a + (b - a) * (da / (da - db))
    out = (x, QVector3D(b)) if da < -eps else (QVector3D(a), x)
    if (out[0] - out[1]).length() < 1e-9:
        return None
    return out


def on_plane(points, origin, normal, eps=1e-6) -> bool:
    n = QVector3D(normal).normalized()
    return all(abs(dot(p - origin, n)) <= eps for p in points)


# ---------------------------------------------------------------------------
# Fonte e resultado
# ---------------------------------------------------------------------------

class Source:
    """O que será espelhado, copiado da cena (posições em coordenadas do
    mundo): faces com furos e atributos, arestas soltas e as marcas das
    arestas (suaves / curvas)."""

    def __init__(self):
        self.faces = []      # [(outer, holes, attrs)]
        self.edges = []      # [(a, b)] arestas soltas
        self.flags = []      # [(a, b, soft, curve)] arestas marcadas

    @classmethod
    def from_mesh_parts(cls, faces, free_edges, flagged_edges):
        s = cls()
        for f in faces:
            attrs = dict(f.attrs or {})
            s.faces.append(([QVector3D(p) for p in f.vertices],
                            [[QVector3D(p) for p in h] for h in f.holes],
                            attrs))
        for e in free_edges:
            s.edges.append((QVector3D(e.a), QVector3D(e.b)))
        for e in flagged_edges:
            soft = bool(getattr(e, "soft", False))
            curve = getattr(e, "curve", None)
            if soft or curve is not None:
                s.flags.append((QVector3D(e.a), QVector3D(e.b), soft, curve))
        return s

    def points(self):
        for outer, _h, _a in self.faces:
            yield from outer
        for a, b in self.edges:
            yield a
            yield b

    def bounds(self):
        pts = list(self.points())
        if not pts:
            return None, None
        lo = QVector3D(min(p.x() for p in pts), min(p.y() for p in pts),
                       min(p.z() for p in pts))
        hi = QVector3D(max(p.x() for p in pts), max(p.y() for p in pts),
                       max(p.z() for p in pts))
        return lo, hi


class Settings:
    """O gizmo: origem, os três eixos (unitários), os eixos ativos, os
    lados invertidos e se corta."""

    def __init__(self, origin, axes=None, active="x", flip="", slice_=True):
        self.origin = QVector3D(origin)
        self.axes = axes or {"x": QVector3D(1, 0, 0), "y": QVector3D(0, 1, 0),
                             "z": QVector3D(0, 0, 1)}
        self.active = active
        self.flip = flip
        self.slice = slice_

    def copy(self):
        return Settings(self.origin, {k: QVector3D(v) for k, v in self.axes.items()},
                        self.active, self.flip, self.slice)

    def keep_normal(self, ax):
        n = QVector3D(self.axes[ax]).normalized()
        return -n if ax in self.flip else n

    def planes(self):
        return [(QVector3D(self.origin), QVector3D(self.axes[a]).normalized())
                for a in self.active]

    def matrices(self):
        """Uma matriz por cópia espelhada (combinações dos eixos ativos)."""
        out = []
        for combo in combos(self.active):
            m = QMatrix4x4()
            for ax in combo:
                m = reflection(self.origin, self.axes[ax]) * m
            out.append((m, len(combo) % 2 == 1))
        return out


class Result:
    def __init__(self):
        self.faces = []      # [(outer, holes, attrs)]
        self.edges = []      # [(a, b)]
        self.flags = []      # [(a, b, soft, curve_key)]


def _map(m, p):
    return m.map(QVector3D(p))


def build(source: Source, st: Settings, transformed_attrs=None) -> Result:
    """Corta (se pedido) e junta as cópias espelhadas."""
    faces = list(source.faces)
    edges = list(source.edges)
    flags = list(source.flags)

    if st.slice:
        for ax in st.active:
            k = st.keep_normal(ax)
            o = st.origin
            nf = []
            for outer, holes, attrs in faces:
                if on_plane(outer, o, k):
                    continue      # face deitada no plano: ficaria por dentro
                for po, ph in clip_polygon(outer, holes, o, k):
                    nf.append((po, ph, attrs))
            faces = nf
            ne = []
            for a, b in edges:
                seg = clip_segment(a, b, o, k)
                if seg:
                    ne.append(seg)
            edges = ne
            nfl = []
            for a, b, soft, curve in flags:
                seg = clip_segment(a, b, o, k)
                if seg:
                    nfl.append((seg[0], seg[1], soft, curve))
            flags = nfl
    else:
        # Sem corte, uma face no plano espelharia sobre ela mesma.
        pass

    res = Result()
    res.faces.extend(faces)
    res.edges.extend(edges)
    res.flags.extend((a, b, s, (0, c) if c is not None else None)
                     for a, b, s, c in flags)
    planes = st.planes()
    for ci, (m, odd) in enumerate(st.matrices(), start=1):
        for outer, holes, attrs in faces:
            if not st.slice and any(on_plane(outer, o, n) for o, n in planes):
                continue
            mo = [_map(m, p) for p in outer]
            mh = [[_map(m, p) for p in h] for h in holes]
            if odd:
                mo = mo[::-1]
                mh = [h[::-1] for h in mh]
            a2 = transformed_attrs(attrs, m) if transformed_attrs else dict(attrs)
            res.faces.append((mo, mh, a2))
        for a, b in edges:
            res.edges.append((_map(m, a), _map(m, b)))
        for a, b, s, c in flags:
            res.flags.append((_map(m, a), _map(m, b), s,
                              (ci, c) if c is not None else None))
    return res


# ---------------------------------------------------------------------------
# Escrever o resultado numa malha do IngeTrazo
# ---------------------------------------------------------------------------

def _point_on_segment(p, a, b, tol=1e-6) -> bool:
    ab = b - a
    L2 = ab.lengthSquared()
    if L2 < 1e-18:
        return False
    t = dot(p - a, ab) / L2
    if t < -1e-6 or t > 1 + 1e-6:
        return False
    return (a + ab * t - p).length() <= tol


def _same_look(fa, fb) -> bool:
    keys = ("color", "mat", "opacity")
    a = fa.attrs or {}
    b = fb.attrs or {}
    if any(a.get(k) != b.get(k) for k in keys):
        return False
    ta, tb = a.get("texture"), b.get("texture")
    if bool(ta) != bool(tb):
        return False
    if ta and tb and ta.get("path") != tb.get("path"):
        return False
    return True


def write(mesh, res: Result, st: Settings, new_curve_id=None):
    """Acrescenta o resultado em ``mesh`` e solda a costura. Devolve as
    faces e arestas criadas (para selecionar)."""
    made_faces = []
    for outer, holes, attrs in res.faces:
        outer = _dedupe(outer)
        if len(outer) < 3 or newell(outer).length() < 1e-12:
            continue
        hs = [_dedupe(h) for h in holes]
        hs = [h for h in hs if len(h) >= 3]
        try:
            f = mesh.add_face(outer, hs or None)
        except ValueError:
            continue
        f.attrs = dict(attrs)
        made_faces.append(f)
    made_edges = []
    for a, b in res.edges:
        if (a - b).length() < 1e-9:
            continue
        try:
            made_edges.append(mesh.add_edge(a, b))
        except ValueError:
            pass

    # Marcas das arestas (suave / curva).
    if res.flags:
        grid = {}

        def key(p):
            return (round(p.x(), 5), round(p.y(), 5), round(p.z(), 5))

        for fl in res.flags:
            for p in (fl[0], fl[1]):
                grid.setdefault(key(p), []).append(fl)
        curve_ids = {}
        touched = set()
        for f in made_faces:
            for lp in (f.loop, *f.hole_loops):
                n = len(lp)
                for i in range(n):
                    e = mesh.find_edge(lp[i], lp[(i + 1) % n])
                    if e is not None:
                        touched.add(e)
        touched.update(made_edges)
        for e in touched:
            a, b = e.a, e.b
            cands = grid.get(key(a), []) + grid.get(key(b), [])
            for fa, fb, soft, ckey in cands:
                if _point_on_segment(a, fa, fb) and _point_on_segment(b, fa, fb):
                    if soft:
                        e.soft = True
                    if ckey is not None:
                        if ckey[0] == 0:
                            e.curve = ckey[1]
                        else:
                            if ckey not in curve_ids:
                                curve_ids[ckey] = (new_curve_id() if new_curve_id
                                                   else None)
                            if curve_ids[ckey] is not None:
                                e.curve = curve_ids[ckey]
                    break

    ours = weld_seam(mesh, st, made_faces)
    return ours, made_edges


def _face_edges(mesh, f):
    out = []
    for lp in (f.loop, *f.hole_loops):
        n = len(lp)
        for i in range(n):
            e = mesh.find_edge(lp[i], lp[(i + 1) % n])
            if e is not None:
                out.append(e)
    return out


def _on_seam(e, planes):
    a, b = e.a, e.b
    return any(abs(dot(a - o, n)) <= SEAM_TOL and abs(dot(b - o, n)) <= SEAM_TOL
               for o, n in planes)


def weld_seam(mesh, st: Settings, faces, smooth_deg=30.0):
    """Funde as faces coplanares (de ``faces``) que se encontram na costura
    — some a linha do meio —, tira os vértices que sobraram no meio das
    arestas retas e suaviza a costura de superfícies curvas. Só mexe nas
    faces dadas (as que a simetria criou). Devolve as faces resultantes."""
    planes = st.planes()
    ours = set(faces)
    for _round in range(20):
        merged = False
        cand = {e for f in ours for e in _face_edges(mesh, f)
                if _on_seam(e, planes)}
        for e in cand:
            if len(e.faces) != 2:
                continue
            fa, fb = e.faces
            if fa is fb or fa not in ours or fb not in ours:
                continue
            if dot(fa.normal(), fb.normal()) < 0.999 or not _same_look(fa, fb):
                continue
            rec = mesh.dissolve_coplanar_pair(fa, fb)
            if rec is not None:
                ours.discard(fa)
                ours.discard(fb)
                ours.add(rec["merged"])
                merged = True
                break           # as arestas mudaram: recomeça
        if not merged:
            break
    # Vértices que sobraram no meio de arestas retas da costura.
    verts = {v for f in ours for lp in (f.loop, *f.hole_loops) for v in lp}
    for v in verts:
        p = v.position
        if not any(abs(dot(p - o, n)) <= SEAM_TOL for o, n in planes):
            continue
        try:
            if v in v.edges and False:
                pass
            if mesh.collapsible_vertex(v):
                mesh.collapse_vertex(v)
        except Exception:  # noqa: BLE001 - limpeza opcional
            pass
    cos_lim = math.cos(math.radians(smooth_deg))
    for f in ours:
        for e in _face_edges(mesh, f):
            if len(e.faces) == 2 and _on_seam(e, planes):
                fa, fb = e.faces
                if fa in ours and fb in ours and \
                        dot(fa.normal(), fb.normal()) >= cos_lim and \
                        dot(fa.normal(), fb.normal()) < 0.999:
                    e.soft = True
    live = set(mesh.faces)
    return [f for f in ours if f in live]
