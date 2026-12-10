#!/usr/bin/env python3
"""EXPO 2017 «Нур Алем», версия 2 — по фотографиям комплекса (expo_foto_referens.jpg).

Что взято с фото:
  * сфера из стекла с диагональной сеткой (диагрид) и горизонтальными поясами,
    наверху — овальная выемка (смотровая площадка / ветрогенераторы);
  * сфера проходит сквозь большой круглый навес-диск над входной площадью;
  * вокруг — низкие (3-4 этажа) павильоны-«петли» с внутренним двором,
    стеклянные фасады с полосами этажей, тёмная крыша с полосой светового фонаря.

Масштаб ~1:600, основание 50x50 см (4 плитки 25x25), центр в (250, 250).
Библиотеки: manifold3d (github.com/elalish/manifold), trimesh (github.com/mikedh/trimesh)
Запуск:  .venv/bin/python expo_gen.py   -> stl/expo/*.stl
"""
import math, os
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection, JoinType, OpType

SEG = 160

# ---------------- СФЕРА ----------------
R = 70.0                    # сфера Ø140 (80 м в натуре)
RIB_W = 1.4                 # толщина рёбер диагрида
DIAG_N = 24                 # число диагональных линий в каждую сторону
DIAG_K = 1.0                # наклон диагоналей (град. долготы на град. широты)
LAT_BANDS = range(-60, 90, 20)   # горизонтальные пояса, градусы
SCOOP = dict(center=(0.0, -0.42, 0.80), radii=(0.30, 0.26, 0.36))  # выемка наверху (доли R)
SCOOP_WALL = 1.6

# ---------------- ОПОРА И НАВЕС ----------------
CUP_R, CUP_H = 25.0, 6.0    # кольцо-подставка под сферу
CANOPY_Z = 20.0             # высота навеса над основанием
CANOPY_T = 3.0              # толщина диска навеса
CANOPY_R = 105.0            # радиус навеса
CANOPY_LEGS, LEG_R, LEG_AT = 10, 2.5, 90.0

# ---------------- ПАВИЛЬОНЫ ----------------
PAV_R_IN, PAV_R_OUT = 122.0, 235.0
PAV_SPAN = 60.0             # угол одного павильона
PAV_ROUND = 18.0            # скругление углов «петли»
PAV_DEPTH = 30.0            # ширина корпуса (двор внутри)
PAV_H = 30.0                # высота (3-4 этажа)
FLOOR_LINES = (10.0, 20.0)  # полосы этажей на фасадах
LINE_W, LINE_D = 1.2, 0.6
ROOF_STEP = 2.5             # уступ-карниз по краю крыши
ROOF_STEP_H = 2.0
SKYLIGHT_W, SKYLIGHT_D = 4.0, 1.0
FIN_EVERY = 12.0            # вертикальные тёмные «рёбра» фасада, шаг в градусах
FIN_W, FIN_D = 2.5, 1.0
PAV_ANGLES = (45, 135, 225, 315)


# ======================================================================
def sum_all(ms):
    return Manifold.batch_boolean(list(ms), OpType.Add)


def box_z(z0, z1, s=1000):
    return Manifold.cube([s, s, z1 - z0]).translate([-s / 2, -s / 2, z0])


def sph(lat, lon, r):
    la, lo = math.radians(lat), math.radians(lon)
    return np.array([r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la)])


def blob(p, w):
    h = w / 2
    return [list(p + np.array(d) * h) for d in
            ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]


def diagrid():
    segs = []
    lats = np.arange(-84, 84.01, 4.0)
    for sgn in (1, -1):
        for k in range(DIAG_N):
            lon0 = k * 360 / DIAG_N
            pts = [sph(la, lon0 + sgn * DIAG_K * la, R + 0.1) for la in lats]
            for a, b in zip(pts[:-1], pts[1:]):
                segs.append(Manifold.hull_points(blob(a, RIB_W) + blob(b, RIB_W)))
    shell = Manifold.sphere(R + RIB_W / 2, SEG) - Manifold.sphere(R - 0.5, SEG)
    for lat in LAT_BANDS:
        z = R * math.sin(math.radians(lat))
        segs.append(shell ^ box_z(z - RIB_W / 2, z + RIB_W / 2))
    return sum_all(segs)


def ellipsoid(c, r):
    return Manifold.sphere(1.0, 96).scale(list(r)).translate(list(c))


SPH_WALL = 0.9        # стенка полой сферы = 2 линии сопла 0.4
CAV_ANGLE = 50.0      # полость сужается к полюсам под этим углом от вертикали (без поддержек)
WIRE_HOLE = 16.0      # отверстие под провод LED в нижней половине


def sphere_cavity(scoop=True, cone=True):
    """Полость сферы: шар (R - стенка), сужающийся к обоим полюсам конусами,
    чтобы купол печатался без провисания. Под выемкой — скос вниз."""
    Ri = R - SPH_WALL
    k = math.tan(math.radians(CAV_ANGLE))
    cone_m = Manifold.cylinder(Ri, Ri * k, 0.0, SEG)          # z: 0..Ri, r: Ri*k -> 0
    cones = cone_m + cone_m.mirror([0, 0, 1])
    cav = Manifold.sphere(Ri, SEG)
    if cone:  # без конуса — равномерная оболочка (для режима «ваза»)
        cav = cav ^ cones
    if scoop:
        c = [v * R for v in SCOOP['center']]
        r = [v * R + SPH_WALL for v in SCOOP['radii']]
        e = ellipsoid(c, r)
        drop = 2.2 * max(r[0], r[1])
        tip = Manifold.sphere(0.5, 8).translate([c[0], c[1], c[2] - drop])
        cav = cav - Manifold.batch_hull([e, tip])
    return cav


def sphere_full(scoop=True, hollow=False, cone=True):
    s = Manifold.sphere(R, SEG) + diagrid()
    if scoop:
        c = [v * R for v in SCOOP['center']]
        r = [v * R for v in SCOOP['radii']]
        s = s - ellipsoid(c, r)
    if hollow:
        s = s - sphere_cavity(scoop, cone)
    return s


def sphere_halves(scoop=True, cone=True):
    """Полые половинки, повёрнутые для печати (срез на столе, купол вверх)."""
    s = sphere_full(scoop, hollow=True, cone=cone)
    top = s ^ box_z(0, 2 * R)
    bot = (s ^ box_z(-2 * R, 0)) - Manifold.cylinder(R + 2, WIRE_HOLE / 2, -1, 48).translate([0, 0, -R - 1])
    return top, bot.rotate([180, 0, 0])


def join_ring():
    """Кольцо-вкладыш для склейки половинок (входит по 7 мм в каждую)."""
    Ri = R - SPH_WALL
    ro = math.sqrt(Ri ** 2 - 7.0 ** 2) - 0.25
    return Manifold.cylinder(14.0, ro, -1, SEG) - Manifold.cylinder(16.0, ro - 1.2, -1, SEG).translate([0, 0, -1])


def cup():
    return (Manifold.cylinder(CUP_H, CUP_R + 2.0, -1, SEG)
            - Manifold.cylinder(CUP_H + 1, CUP_R - 1.5, -1, SEG).translate([0, 0, -0.5]))


def sphere_center_z():
    return CUP_H + math.sqrt(R ** 2 - (CUP_R - 1.5) ** 2)


def canopy():
    """Навес + ножки. Печать ДИСКОМ ВНИЗ (ножки растут вверх)."""
    cz = sphere_center_z()
    z_top = CANOPY_Z + CANOPY_T
    # отверстие по сечению сферы (+1 мм зазор) на уровне верха диска
    r_hole = math.sqrt(max(R ** 2 - (z_top - cz) ** 2, 0)) + 1.0
    disc = (Manifold.cylinder(CANOPY_T, CANOPY_R, -1, SEG)
            - Manifold.cylinder(CANOPY_T + 2, r_hole, -1, SEG).translate([0, 0, -1]))
    # кромка-бортик по краю (как светлый карниз на фото)
    rim = (Manifold.cylinder(CANOPY_T + 2.0, CANOPY_R, -1, SEG)
           - Manifold.cylinder(CANOPY_T + 4, CANOPY_R - 2.0, -1, SEG).translate([0, 0, -1]))
    legs = [Manifold.cylinder(CANOPY_Z, LEG_R, -1, 32)
            .translate([LEG_AT * math.cos(2 * math.pi * k / CANOPY_LEGS),
                        LEG_AT * math.sin(2 * math.pi * k / CANOPY_LEGS), CANOPY_T])
            for k in range(CANOPY_LEGS)]
    return sum_all([disc, rim] + legs)   # в системе «диск на столе»


def sector(r_in, r_out, a0, a1, n=120):
    angs = np.radians(np.linspace(a0, a1, n))
    outer = [(r_out * math.cos(a), r_out * math.sin(a)) for a in angs]
    inner = [(r_in * math.cos(a), r_in * math.sin(a)) for a in angs[::-1]]
    return CrossSection([outer + inner])


def ring_band(cs, d_out, d_in):
    """Полоса вдоль контура cs: от offset(-d_in) до offset(+d_out)."""
    return cs.offset(d_out, JoinType.Round) - cs.offset(-d_in, JoinType.Round)


def pavilion():
    a0, a1 = -PAV_SPAN / 2, PAV_SPAN / 2
    outline = (sector(PAV_R_IN, PAV_R_OUT, a0, a1)
               .offset(-PAV_ROUND, JoinType.Round).offset(PAV_ROUND, JoinType.Round))
    court = outline.offset(-PAV_DEPTH, JoinType.Round)
    plan = outline - court
    body = plan.extrude(PAV_H - ROOF_STEP_H)
    roof = (outline.offset(-ROOF_STEP, JoinType.Round)
            - court.offset(ROOF_STEP, JoinType.Round)).extrude(ROOF_STEP_H).translate([0, 0, PAV_H - ROOF_STEP_H])
    b = body + roof
    cuts = []
    # полосы этажей на внешнем фасаде и во дворе
    for z in FLOOR_LINES:
        # снаружи материал внутри контура, во дворе — снаружи контура двора
        for band in (ring_band(outline, 2.0, LINE_D), ring_band(court, LINE_D, 2.0)):
            cuts.append(band.extrude(LINE_W).translate([0, 0, z - LINE_W / 2]))
    # световой фонарь по середине крыши
    mid = outline.offset(-PAV_DEPTH / 2 + SKYLIGHT_W / 2, JoinType.Round) \
        - outline.offset(-PAV_DEPTH / 2 - SKYLIGHT_W / 2, JoinType.Round)
    cuts.append(mid.extrude(SKYLIGHT_D + 1).translate([0, 0, PAV_H - SKYLIGHT_D]))
    # вертикальные рёбра-членения на внешнем фасаде
    n = int(PAV_SPAN // FIN_EVERY)
    for k in range(1, n):
        ang = a0 + k * FIN_EVERY
        fin = Manifold.cube([12, FIN_W, PAV_H - ROOF_STEP_H - 2]).translate([PAV_R_OUT - FIN_D, -FIN_W / 2, 0])
        cuts.append(fin.rotate([0, 0, ang]))
    return b - sum_all(cuts)


def to_tm(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def place(m):
    lo = np.asarray(m.bounding_box()[:3])
    return m.translate((-lo).tolist())


def save(m, name, out):
    tm = to_tm(m)
    tm.export(os.path.join(out, name))
    e = tm.bounds[1] - tm.bounds[0]
    print(f'{name:40s} {e[0]:6.1f} x {e[1]:6.1f} x {e[2]:6.1f} мм  '
          f'объём {tm.volume/1000:6.1f} см³  watertight={tm.is_watertight}')


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl', 'expo')
    os.makedirs(out, exist_ok=True)

    s = sphere_full()
    top, bot = sphere_halves(scoop=True)
    pav = pavilion()
    can = canopy()

    save(place(top), 'expo_sfera_verh.stl', out)
    save(place(bot), 'expo_sfera_niz.stl', out)
    save(cup(), 'expo_podstavka_kolco.stl', out)
    save(join_ring(), 'expo_sfera_kolco_vkladysh.stl', out)
    save(place(can), 'expo_naves_diskom_vniz.stl', out)
    save(place(pav.rotate([0, 0, 90])), 'expo_pavilion_x4.stl', out)

    # --- сборка для просмотра ---
    C = [250, 250, 0]
    cz = sphere_center_z()
    asm = [Manifold.cube([500, 500, 2]).translate([0, 0, -2]),
           cup().translate(C),
           s.translate([C[0], C[1], cz]),
           can.rotate([180, 0, 0]).translate([C[0], C[1], CANOPY_Z + CANOPY_T])]
    asm += [pav.rotate([0, 0, a]).translate(C) for a in PAV_ANGLES]
    save(sum_all(asm), '_sborka_preview_ne_pechatat.stl', out)
    print(f'высота сферы: {cz + R:.0f} мм')
