#!/usr/bin/env python3
"""EXPO 2017 «Нур Алем» — макет на основание 50x50 см (4 плитки 25x25).

Библиотеки (GitHub, open source):
  manifold3d  — https://github.com/elalish/manifold  (булевы операции, движок OpenSCAD)
  trimesh     — https://github.com/mikedh/trimesh     (экспорт STL)

Запуск:  .venv/bin/python expo_gen.py   -> stl/expo/*.stl

Детали (все <= 250 мм, печать на столе Bambu 256x256):
  shar_verh       — верхняя половина шара (печать куполом вверх)
  shar_niz        — нижняя половина (то же + отверстие под провод LED)
  pedestal        — цилиндр-пьедестал с вертикальными рёбрами
  korpus_duga x4  — изогнутые корпуса вокруг шара, пазы под золотую ленту
  _sborka_preview — вся сборка 50x50 только для просмотра (не печатать)
"""
import math, os
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection, JoinType

SEG = 160  # гладкость окружностей

# ---------------- ПАРАМЕТРЫ (мм) ----------------
SPHERE_R = 90.0        # шар Ø180
SHELL = 1.2            # стенка шара
RIB_W, RIB_H = 1.2, 0.6  # рельефная сетка фасада
LAT_STEP = 15          # шаг широт, градусы
LON_STEP = 15          # шаг меридианов, градусы
WIRE_HOLE = 20.0       # отверстие под провод в нижней половине

PED_R, PED_H = 55.0, 60.0   # пьедестал Ø110 x 60
PED_WALL = 1.6
PED_RIBS = 36               # вертикальные рёбра-полосы
SEAT_R, SEAT_H = 30.0, 8.0  # кольцо-седло под шар

ARC_R_IN, ARC_R_OUT = 170.0, 222.0   # корпуса-дуги
ARC_SPAN = 60.0                      # угол дуги (хорда ~222 мм)
ARC_H = 90.0
ARC_WALL = 1.6
ARC_ROOF = 1.6
BAND_W, BAND_D = 5.0, 0.6            # пазы под золотую ленту на фасаде
BAND_Z = (30.0, 60.0)
ROOF_PADS = 3                        # трапеции на крыше под золото
ROOF_PAD_DEG = 7.0


def sector(r_in, r_out, a0, a1, n=96):
    """Кольцевой сектор как 2D-контур (углы в градусах)."""
    angs = np.radians(np.linspace(a0, a1, n))
    outer = [(r_out * math.cos(a), r_out * math.sin(a)) for a in angs]
    inner = [(r_in * math.cos(a), r_in * math.sin(a)) for a in angs[::-1]]
    return CrossSection([outer + inner])


def to_trimesh(m: Manifold):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    return trimesh.Trimesh(vertices=v, faces=f, process=True)


def save(m, name, out):
    tm = to_trimesh(m)
    tm.export(os.path.join(out, name))
    ext = tm.bounds[1] - tm.bounds[0]
    print(f'{name:28s} {ext[0]:6.1f} x {ext[1]:6.1f} x {ext[2]:6.1f} мм  '
          f'объём {tm.volume/1000:6.1f} см³ (~{tm.volume/1000*1.24:4.0f} г PLA)  '
          f'watertight={tm.is_watertight}')


# ---------------- ШАР ----------------
def hemisphere(with_hole: bool):
    R = SPHERE_R
    shell = Manifold.sphere(R, SEG) - Manifold.sphere(R - SHELL, SEG)
    # рельеф: широты и меридианы
    rib_shell = Manifold.sphere(R + RIB_H, SEG) - Manifold.sphere(R - SHELL / 2, SEG)
    cutters = []
    for lat in range(LAT_STEP, 90, LAT_STEP):
        z = R * math.sin(math.radians(lat))
        cutters.append(Manifold.cube([3 * R, 3 * R, RIB_W], center=True).translate([0, 0, z]))
    top_lim = R * math.sin(math.radians(90 - LAT_STEP))  # меридианы не сходятся в полюсе
    for lon in range(0, 180, LON_STEP):
        slab = Manifold.cube([3 * R, RIB_W, top_lim], center=False).translate([-1.5 * R, -RIB_W / 2, 0])
        cutters.append(slab.rotate([0, 0, lon]))
    ribs = rib_shell ^ sum_all(cutters)
    half = (shell + ribs) ^ Manifold.cube([3 * R, 3 * R, R + 5], center=False).translate([-1.5 * R, -1.5 * R, 0])
    if with_hole:
        half = half - Manifold.cylinder(R * 2, WIRE_HOLE / 2, -1, 64).translate([0, 0, -1])
    return half


def sum_all(ms):
    acc = ms[0]
    for m in ms[1:]:
        acc = acc + m
    return acc


# ---------------- ПЬЕДЕСТАЛ ----------------
def pedestal():
    # цельный (внутри слайсер сделает заполнение) — нет провисающей крыши
    ped = Manifold.cylinder(PED_H, PED_R, -1, SEG)
    ribs = []
    for k in range(PED_RIBS):
        r = Manifold.cube([1.4, 1.4, PED_H], center=False).translate([PED_R - 0.4, -0.7, 0])
        ribs.append(r.rotate([0, 0, k * 360 / PED_RIBS]))
    ped = ped + sum_all(ribs)
    seat = (Manifold.cylinder(SEAT_H, SEAT_R, -1, SEG)
            - Manifold.cylinder(SEAT_H + 1, SEAT_R - 2.0, -1, SEG).translate([0, 0, -0.5]))
    ped = ped + seat.translate([0, 0, PED_H])
    ped = ped - Manifold.cylinder(PED_H + SEAT_H + 2, WIRE_HOLE / 2, -1, 64).translate([0, 0, -1])  # канал под провод
    return ped


# ---------------- КОРПУС-ДУГА ----------------
def arc_building():
    a0, a1 = -ARC_SPAN / 2, ARC_SPAN / 2
    outline = sector(ARC_R_IN, ARC_R_OUT, a0, a1)
    solid = outline.extrude(ARC_H)
    hollow = outline.offset(-ARC_WALL, JoinType.Miter).extrude(ARC_H - ARC_ROOF).translate([0, 0, -0.01])
    b = solid - hollow
    # горизонтальные пазы под ленту на внешнем и внутреннем фасаде
    for z in BAND_Z:
        for r_a, r_b in ((ARC_R_OUT - BAND_D, ARC_R_OUT + 2), (ARC_R_IN - 2, ARC_R_IN + BAND_D)):
            band = sector(r_a, r_b, a0 - 1, a1 + 1).extrude(BAND_W).translate([0, 0, z - BAND_W / 2])
            b = b - band
    # трапеции на крыше
    step = ARC_SPAN / ROOF_PADS
    for k in range(ROOF_PADS):
        c = a0 + step * (k + 0.5)
        pad = sector(ARC_R_IN + 6, ARC_R_OUT - 6, c - ROOF_PAD_DEG / 2, c + ROOF_PAD_DEG / 2, 24)
        b = b - pad.extrude(BAND_D + 0.01).translate([0, 0, ARC_H - BAND_D])
    return b


def arc_for_print(b):
    """Хордой вдоль X, КРЫШЕЙ ВНИЗ (стенки растут от крыши — без провисания)."""
    b = b.rotate([0, 0, 90]).rotate([180, 0, 0])
    lo = np.asarray(b.bounding_box()[:3])
    return b.translate((-lo).tolist())


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl', 'expo')
    os.makedirs(out, exist_ok=True)

    top = hemisphere(False)
    bot = hemisphere(True)
    ped = pedestal()
    arc = arc_building()

    save(top, 'expo_shar_verh.stl', out)
    save(bot, 'expo_shar_niz.stl', out)
    save(ped, 'expo_pedestal.stl', out)
    save(arc_for_print(arc), 'expo_korpus_duga_x4_kryshei_vniz.stl', out)

    # сборка для просмотра: центр основания 50x50 в (250, 250)
    C = [250, 250, 0]
    cz = PED_H + SEAT_H + math.sqrt(SPHERE_R**2 - (SEAT_R - 1)**2)  # центр шара, лежащего на седле
    asm = ped.translate(C)
    asm = asm + bot.rotate([180, 0, 0]).translate([C[0], C[1], cz])
    asm = asm + top.translate([C[0], C[1], cz])
    for ang in (45, 135, 225, 315):
        asm = asm + arc.rotate([0, 0, ang]).translate(C)
    asm = asm + Manifold.cube([500, 500, 2]).translate([0, 0, -2])  # условное основание
    save(asm, '_sborka_preview_ne_pechatat.stl', out)
