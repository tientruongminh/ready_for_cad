"""Slim the sample GLB for the landing page: one mesh per solid, no faces split.

uv run --no-project --with trimesh --with scipy python scripts/site_model.py out/full/hop-giam-toc.glb docs/sample/model.glb
"""
import sys
from collections import defaultdict

import numpy as np
import trimesh

scene, solids = trimesh.load(sys.argv[1]), defaultdict(list)
for node in scene.graph.nodes_geometry:
    matrix, name = scene.graph[node]
    mesh = scene.geometry[name].copy()
    mesh.apply_transform(matrix)
    solids["|".join(node.split("|")[:2] + [node.split("|")[2].split("_")[0]])].append(mesh)
out = trimesh.Scene()
for name, faces in sorted(solids.items()):
    start, v, n, f = 0, [], [], []
    for m in faces:
        v.append(m.vertices), n.append(m.vertex_normals), f.append(m.faces + start)
        start += len(m.vertices)
    mesh = trimesh.Trimesh(np.vstack(v), np.vstack(f), vertex_normals=np.vstack(n), process=False)
    out.add_geometry(mesh, node_name=name, geom_name=name)
out.export(sys.argv[2], include_normals=True)
print(len(solids), "solids")
