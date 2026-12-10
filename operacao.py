# SPDX-License-Identifier: GPL-3.0-or-later
"""Alvos da Simetria (o que está selecionado) e a operação final, que vira
um único passo de desfazer."""
from __future__ import annotations

import copy

from PySide6.QtGui import QVector3D

from core.group import Group, transformed_attrs, world_mesh
from core.history import HideCommand, SnapshotImport
from core.mesh import Edge, Face, Mesh

from . import geometria as G


class Targets:
    """O que a simetria vai trabalhar: faces/arestas soltas do contexto
    aberto e grupos/componentes."""

    def __init__(self, scene):
        sel = list(scene.selection)
        mesh = scene.mesh
        face_set = set(mesh.faces)
        edge_set = set(mesh.edges)
        self.faces = [f for f in sel if isinstance(f, Face) and f in face_set]
        self.edges = [e for e in sel if isinstance(e, Edge) and e in edge_set]
        groups = [g for g in sel if isinstance(g, Group)]
        self.groups = [g for g in groups
                       if g in scene.groups and not getattr(g, "locked", False)]
        self.skipped = len(groups) - len(self.groups)
        self.selection = set(scene.selection)

    def __bool__(self):
        return bool(self.faces or self.edges or self.groups)

    # ---- fontes -------------------------------------------------------------
    def _loose_edges(self, mesh):
        """Arestas das faces selecionadas + arestas selecionadas."""
        out = set(self.edges)
        for f in self.faces:
            for lp in (f.loop, *f.hole_loops):
                n = len(lp)
                for i in range(n):
                    e = mesh.find_edge(lp[i], lp[(i + 1) % n])
                    if e is not None:
                        out.add(e)
        return out

    def loose_source(self, mesh):
        face_set = set(self.faces)
        free = [e for e in self.edges
                if not any(f in face_set for f in e.faces)]
        return G.Source.from_mesh_parts(self.faces, free,
                                        self._loose_edges(mesh))

    @staticmethod
    def group_source(group):
        wm = world_mesh(group)
        free = [e for e in wm.edges if not e.faces]
        return G.Source.from_mesh_parts(wm.faces, free, wm.edges)

    def sources(self, scene):
        out = []
        if self.faces or self.edges:
            out.append(self.loose_source(scene.mesh))
        out.extend(self.group_source(g) for g in self.groups)
        return out

    def bounds(self, scene):
        lo = hi = None
        for s in self.sources(scene):
            a, b = s.bounds()
            if a is None:
                continue
            if lo is None:
                lo, hi = QVector3D(a), QVector3D(b)
            else:
                lo = QVector3D(min(lo.x(), a.x()), min(lo.y(), a.y()), min(lo.z(), a.z()))
                hi = QVector3D(max(hi.x(), b.x()), max(hi.y(), b.y()), max(hi.z(), b.z()))
        return lo, hi

    # ---- esconder durante a prévia ------------------------------------------
    def hide(self, scene):
        """Esconde os originais (só a exibição, fora do histórico) e devolve
        o comando para mostrar de novo."""
        ents = list(self.groups) + list(self.faces)
        ents += list(self._loose_edges(scene.mesh))
        cmd = HideCommand(ents, hidden=True)
        cmd.do(scene)
        return cmd


def preview_mesh(sources, st) -> Mesh:
    """Malha temporária com o resultado, só para desenhar a prévia."""
    m = Mesh()
    for src in sources:
        G.write(m, G.build(src, st, transformed_attrs), st, Mesh.next_curve_id)
    return m


def _copy_group_props(old, new):
    new.layer = getattr(old, "layer", None)
    new.material = copy.deepcopy(getattr(old, "material", None))
    new.ifc = copy.deepcopy(getattr(old, "ifc", None))
    new.ext = copy.deepcopy(getattr(old, "ext", None))
    try:
        from core.group import group_frame
        new.axes = group_frame(old)
    except Exception:  # noqa: BLE001 - eixos são só conveniência
        pass


def make_command(targets: Targets, st: G.Settings) -> SnapshotImport:
    """O comando que corta, espelha e solda — um passo de desfazer."""
    st = st.copy()

    def mutate(scene):
        new_sel = set()
        if targets.faces or targets.edges:
            mesh = scene.mesh
            live_faces = set(mesh.faces)
            faces = [f for f in targets.faces if f in live_faces]
            targets.faces = faces
            src = targets.loose_source(mesh)
            old_edges = targets._loose_edges(mesh)
            for f in faces:
                mesh.remove_face(f)
            live_edges = set(mesh.edges)
            for e in old_edges:
                if not e.faces and e in live_edges:
                    mesh.remove_edge(e)
            mesh.prune_orphan_vertices()
            res = G.build(src, st, transformed_attrs)
            made_faces, made_edges = G.write(mesh, res, st, Mesh.next_curve_id)
            new_sel.update(made_faces)
            new_sel.update(made_edges)
        for g in targets.groups:
            if g not in scene.groups:
                continue
            src = Targets.group_source(g)
            m2 = Mesh()
            G.write(m2, G.build(src, st, transformed_attrs), st,
                    Mesh.next_curve_id)
            ng = Group(m2, name=g.name)
            _copy_group_props(g, ng)
            idx = scene.groups.index(g)
            scene.groups[idx] = ng
            new_sel.add(ng)
        scene.selection = new_sel

    return SnapshotImport(mutate)
