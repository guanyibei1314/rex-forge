"""Headless 3D CAD studio renderer (PyVista + Xvfb/VTK) for Forge's Visual Inspection & Web UI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


_RENDER_SCRIPT = r"""
import json
import sys
from pathlib import Path
import numpy as np
import pyvista as pv

pv.OFF_SCREEN = True
manifest_path = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

def load_parts(explode_factor=0.0, clip_half=False):
    items = []
    for p in manifest["parts"]:
        mesh = pv.read(p["stl_file"])
        if explode_factor != 0.0:
            mesh = mesh.translate((p["explode_x_mm"] * explode_factor, 0.0, 0.0), inplace=False)
        if clip_half:
            # Cut away +Y half to expose internal axial cutaway
            mesh = mesh.clip(normal=(0, 1, 0), origin=(0, 0, 0), invert=True)
        items.append((p, mesh))
    return items

def make_plotter(window_size=(1280, 720)):
    pl = pv.Plotter(off_screen=True, window_size=window_size)
    pl.set_background("#f1f5f9", top="#cbd5e1")
    pl.enable_anti_aliasing("ssaa")
    return pl

# 1. Isometric assembled view
pl = make_plotter()
for p, mesh in load_parts(explode_factor=0.0, clip_half=False):
    pl.add_mesh(mesh, color=p["color"], smooth_shading=True, split_sharp_edges=True, feature_angle=35.0, specular=0.45, specular_power=25)
pl.camera_position = [(430, 430, 250), (60, 0, 0), (0, 0, 1)]
pl.add_text("REX 5kN — Assembled CAD (Isometric)", position="upper_left", color="#0f172a", font_size=12)
pl.screenshot(str(out_dir / "render_isometric.png"))
pl.close()

# 2. Exploded view (matching reference video!)
pl = make_plotter()
for p, mesh in load_parts(explode_factor=1.0, clip_half=False):
    pl.add_mesh(mesh, color=p["color"], smooth_shading=True, split_sharp_edges=True, feature_angle=35.0, specular=0.45, specular_power=25)
pl.camera_position = [(200, 820, 260), (20, 0, 0), (0, 0, 1)]
pl.add_text("REX 5kN — Exploded Multi-Part Assembly", position="upper_left", color="#0f172a", font_size=12)
pl.screenshot(str(out_dir / "render_exploded.png"))
pl.close()

# 3. Axial Half-Cutaway view
pl = make_plotter()
for p, mesh in load_parts(explode_factor=0.0, clip_half=True):
    pl.add_mesh(mesh, color=p["color"], smooth_shading=True, split_sharp_edges=True, feature_angle=35.0, specular=0.35, show_edges=False)
pl.camera_position = [(70, 500, 100), (65, 0, 0), (0, 0, 1)]
pl.add_text("REX 5kN — Axial Cross-Section Cutaway", position="upper_left", color="#0f172a", font_size=12)
pl.screenshot(str(out_dir / "render_cutaway.png"))
pl.close()

# 4. Injector & Flange Close-up Cutaway
pl = make_plotter()
for p, mesh in load_parts(explode_factor=0.0, clip_half=True):
    if p["name"] in ("injector_plate", "coaxial_elements", "oxidizer_dome", "thrust_mount_flange", "fasteners_and_seals", "chamber_liner"):
        pl.add_mesh(mesh, color=p["color"], smooth_shading=True, split_sharp_edges=True, feature_angle=35.0, specular=0.4)
pl.camera_position = [(-180, 260, 115), (-35, 0, 0), (0, 0, 1)]
pl.add_text("REX 5kN — 7-Element Coaxial Injector & Seal Cutaway", position="upper_left", color="#0f172a", font_size=12)
pl.screenshot(str(out_dir / "render_injector_closeup.png"))
pl.close()

print("RENDERS_OK")
"""


def render_cad_views(out_dir: Path) -> dict[str, str]:
    """Render isometric, exploded, cutaway, and injector close-up PNGs via PyVista under xvfb-run."""
    manifest_path = out_dir / "cad" / "manifest.json"
    renders_dir = out_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    script_path = renders_dir / "_render_cad.py"
    script_path.write_text(_RENDER_SCRIPT, encoding="utf-8")

    env = os.environ.copy()
    env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    env["PYVISTA_OFF_SCREEN"] = "true"

    cmd = ["xvfb-run", "-a", sys.executable, str(script_path), str(manifest_path), str(renders_dir)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"CAD rendering failed (rc={proc.returncode}):\n{proc.stderr}\n{proc.stdout}")

    files = {
        "isometric": str(renders_dir / "render_isometric.png"),
        "exploded": str(renders_dir / "render_exploded.png"),
        "cutaway": str(renders_dir / "render_cutaway.png"),
        "injector_closeup": str(renders_dir / "render_injector_closeup.png"),
    }
    return files
