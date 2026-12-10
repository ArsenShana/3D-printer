#!/usr/bin/env python3
"""EXPO — БЫСТРАЯ версия (тот же облик, что expo_gen.py, но минимум пластика и времени).

  * сфера: ПОЛЫЕ половинки (корпус 0.9 мм) без выемки — печать в режиме «Спиральная ваза»;
  * павильоны: полые оболочки, печать КРЫШЕЙ ВНИЗ (стенки растут от крыши, без заполнения);
  * навес: тонкий диск 1.6 мм.
Запуск:  .venv/bin/python expo_fast_gen.py   -> stl/expo_bystryi/*.stl
"""
import os
import expo_gen as E
from expo_gen import Manifold, JoinType, sum_all, box_z, place, save

WALL = 0.9        # стенка павильона = ровно 2 линии сопла 0.4 (без «заполнения зазоров»)
ROOF_T = 0.6      # крыша: 0.3 + 0.6 = 0.9 мм (~3 слоя)
E.ROOF_STEP_H = 0.3
E.SKYLIGHT_D = 0.4
E.ROOF_STEP = 0.01   # без уступа — нет навеса при печати вверх ногами
E.PAV_H = 26.0
E.FLOOR_LINES = (9.0, 17.0)
E.LINE_D = 0.3    # полосы этажей мельче (стенка тонкая)
E.FIN_D = 0.3
E.CANOPY_T = 0.9


def sphere_fast():
    return Manifold.sphere(E.R, E.SEG) + E.diagrid()   # без выемки — для режима «ваза»


def pavilion_hollow():
    a0, a1 = -E.PAV_SPAN / 2, E.PAV_SPAN / 2
    outline = (E.sector(E.PAV_R_IN, E.PAV_R_OUT, a0, a1)
               .offset(-E.PAV_ROUND, JoinType.Round).offset(E.PAV_ROUND, JoinType.Round))
    court = outline.offset(-E.PAV_DEPTH, JoinType.Round)
    cavity = (outline.offset(-WALL, JoinType.Round) - court.offset(WALL, JoinType.Round))
    cav = cavity.extrude(E.PAV_H - E.ROOF_STEP_H - ROOF_T + 1).translate([0, 0, -1])
    return E.pavilion() - cav   # открытое дно; при печати переворачиваем


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl', 'expo_bystryi')
    os.makedirs(out, exist_ok=True)
    top, bot = E.sphere_halves(scoop=False, cone=False)   # равномерная оболочка 0.9 мм
    save(place(top), 'sfera_verh_polaya_VAZA.stl', out)
    save(place(bot), 'sfera_niz_polaya_VAZA.stl', out)
    save(E.join_ring(), 'sfera_kolco_vkladysh.stl', out)
    save(E.cup(), 'podstavka_kolco.stl', out)
    save(place(E.canopy()), 'naves_diskom_vniz.stl', out)
    p = pavilion_hollow().rotate([0, 0, 90]).rotate([180, 0, 0])
    save(place(p), 'pavilion_x4_kryshei_vniz.stl', out)
