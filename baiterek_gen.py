#!/usr/bin/env python3
"""Байтерек — макет ~35 см для основания 50x50 (manifold3d + trimesh).

Запуск:  .venv/bin/python baiterek_gen.py   -> stl/baiterek/*.stl

Детали (стол Bambu 256x256x256):
  baiterek_niz      — основание + нижний ствол (0..SPLIT_Z)
  baiterek_verh     — верхний ствол + крона-«ветви» (SPLIT_Z..верх)
  baiterek_shar_x2  — половинка шара (печатать 2 шт., золотой PLA) — или купите шар Ø80
  baiterek_shtift   — штифт-соединитель низа и верха
  _sborka_preview   — только для просмотра
"""
import math, os
import numpy as np
import trimesh
from manifold3d import Manifold, OpType

SEG = 128

# ---------------- ПАРАМЕТРЫ (мм) ----------------
BASE_R, BASE_H = 46.0, 6.0     # круглое основание
SHAFT_R = 16.0                 # центральный ствол
N_BEAMS = 16                   # число «ветвей»-рёбер
BEAM_DEPTH = 4.5               # радиальная толщина ребра
BEAM_W = 3.5                   # ширина ребра
# внутренний радиус рёбер по высоте: (z, r)
PROFILE = [(BASE_H, 34), (40, 26), (90, 18), (120, SHAFT_R - 1), (200, SHAFT_R - 1),
           (250, 25), (290, 36), (312, 41), (345, 46)]
BALL_R = 40.0                  # шар Ø80
CUP_R, CUP_H = 15.0, 3.0       # седло под шар на верху ствола
SHAFT_TOP = 272.0              # верх ствола (под седлом)
SPLIT_Z = 180.0                # разрез на 2 части
PIN_R, PIN_L, CLR = 4.0, 30.0, 0.25
DZ = 3.0                       # шаг построения рёбер по высоте


def r_at(z):
    zs, rs = zip(*PROFILE)
    return float(np.interp(z, zs, rs))


def beam(theta_deg):
    th = math.radians(theta_deg)
    ur = np.array([math.cos(th), math.sin(th), 0.0])     # радиально
    ut = np.array([-math.sin(th), math.cos(th), 0.0])    # по касательной

    def ring(z):
        r = r_at(z)
        pts = []
        for dr in (0.0, BEAM_DEPTH):
            for dt in (-BEAM_W / 2, BEAM_W / 2):
                p = ur * (r + dr) + ut * dt
                pts.append([p[0], p[1], z])
        return pts

    zs = np.arange(PROFILE[0][0], PROFILE[-1][0] + 1e-6, DZ)
    zs[0] = 0.0  # ребро стоит на столе
    segs = [Manifold.hull_points(ring(a) + ring(b)) for a, b in zip(zs[:-1], zs[1:])]
    return Manifold.batch_boolean(segs, OpType.Add)


def tower():
    parts = [Manifold.cylinder(BASE_H, BASE_R, -1, SEG),
             Manifold.cylinder(SHAFT_TOP, SHAFT_R, -1, SEG)]
    cup = (Manifold.cylinder(CUP_H, CUP_R + 1.5, -1, SEG)
           - Manifold.cylinder(CUP_H + 1, CUP_R - 1.0, -1, SEG).translate([0, 0, -0.5]))
    parts.append(cup.translate([0, 0, SHAFT_TOP]))
    parts += [beam(k * 360 / N_BEAMS) for k in range(N_BEAMS)]
    return Manifold.batch_boolean(parts, OpType.Add)


def box_z(z0, z1):
    return Manifold.cube([400, 400, z1 - z0]).translate([-200, -200, z0])


def hemisphere(R):
    return Manifold.sphere(R, SEG) ^ box_z(0, R + 1)


def to_tm(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def save(m, name, out):
    tm = to_tm(m)
    tm.export(os.path.join(out, name))
    e = tm.bounds[1] - tm.bounds[0]
    print(f'{name:34s} {e[0]:6.1f} x {e[1]:6.1f} x {e[2]:6.1f} мм  '
          f'объём {tm.volume/1000:6.1f} см³  watertight={tm.is_watertight}')


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl', 'baiterek')
    os.makedirs(out, exist_ok=True)

    t = tower()
    hole = Manifold.cylinder(2 * (PIN_L / 2 + 1), PIN_R + CLR, -1, 48).translate([0, 0, SPLIT_Z - PIN_L / 2 - 1])
    t = t - hole
    lower = t ^ box_z(-1, SPLIT_Z)
    upper = (t ^ box_z(SPLIT_Z, 500)).translate([0, 0, -SPLIT_Z])
    ball_c = SHAFT_TOP + CUP_H + math.sqrt(BALL_R**2 - (CUP_R - 1.0)**2)

    save(lower, 'baiterek_niz.stl', out)
    save(upper, 'baiterek_verh.stl', out)
    save(hemisphere(BALL_R), 'baiterek_shar_x2.stl', out)
    save(Manifold.cylinder(PIN_L, PIN_R, -1, 48), 'baiterek_shtift.stl', out)

    ball = Manifold.sphere(BALL_R, SEG).translate([0, 0, ball_c])
    asm = t + ball + Manifold.cube([250, 250, 2]).translate([-125, -125, -2])
    save(asm, '_sborka_preview_ne_pechatat.stl', out)
    print(f'высота с шаром: {ball_c + BALL_R:.0f} мм; центр шара z={ball_c:.1f}')
