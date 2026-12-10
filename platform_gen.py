#!/usr/bin/env python3
"""Генератор плиток-платформ 25x25 см для макетов Астаны (Bambu Lab, стол 256x256).

4 плитки (одна и та же, повёрнутая на 0/90/180/270°) = основание 50x50 см.
Бортик идёт по двум соседним сторонам плитки -> после сборки рамка по периметру.
Снизу - пазы под замки-"косточки" (dogbone), которые стягивают плитки.

Запуск:  python3 platform_gen.py   -> STL-файлы в папке stl/
"""
import os, struct

# ---------------- ПАРАМЕТРЫ (мм) ----------------
SIZE = 250.0          # сторона плитки
BASE_H = 6.0          # толщина плиты
RIM_W = 10.0          # ширина бортика
RIM_H = 14.0          # полная высота по бортику (от стола)
POCKET_D = 3.0        # глубина паза снизу
KEY_T = 2.8           # толщина замка (чуть меньше паза)
CLR = 0.2             # зазор паза на сторону
NECK_W, NECK_L = 8.0, 8.0    # перемычка замка (ширина, длина на одну плитку)
HEAD_W, HEAD_L = 18.0, 12.0  # "голова" замка
KEY_POS = (62.5, 187.5)      # положение замков вдоль стыка (симметрично!)


def column_mesh(rects, z_levels):
    """rects: список (x0,y0,x1,y1, op, val). op: 'solid' (zb,zt) | 'top' zt | 'bottom' zb.
    Строит водонепроницаемую сетку из столбиков на неравномерной сетке."""
    xs = sorted({r[0] for r in rects} | {r[2] for r in rects})
    ys = sorted({r[1] for r in rects} | {r[3] for r in rects})
    nx, ny = len(xs) - 1, len(ys) - 1
    cell = [[None] * ny for _ in range(nx)]
    for i in range(nx):
        cx = (xs[i] + xs[i + 1]) / 2
        for j in range(ny):
            cy = (ys[j] + ys[j + 1]) / 2
            iv = None
            for x0, y0, x1, y1, op, val in rects:
                if not (x0 < cx < x1 and y0 < cy < y1):
                    continue
                if op == 'solid':
                    iv = list(val)
                elif iv and op == 'top':
                    iv[1] = val
                elif iv and op == 'bottom':
                    iv[0] = val
            cell[i][j] = iv
    zl = sorted(z_levels)
    tris = []

    def quad(a, b, c, d):  # против часовой стрелки, если смотреть снаружи
        tris.append((a, b, c)); tris.append((a, c, d))

    def get(i, j):
        if 0 <= i < nx and 0 <= j < ny:
            return cell[i][j]
        return None

    def exposed(a, b):  # части интервала a, не закрытые b, разбитые по z-уровням
        out = []
        for k in range(len(zl) - 1):
            z0, z1 = zl[k], zl[k + 1]
            if z0 >= a[0] and z1 <= a[1]:
                if not (b and z0 >= b[0] and z1 <= b[1]):
                    out.append((z0, z1))
        return out

    for i in range(nx):
        X0, X1 = xs[i], xs[i + 1]
        for j in range(ny):
            iv = cell[i][j]
            if not iv:
                continue
            Y0, Y1 = ys[j], ys[j + 1]
            zb, zt = iv
            quad((X0, Y0, zt), (X1, Y0, zt), (X1, Y1, zt), (X0, Y1, zt))
            quad((X0, Y0, zb), (X0, Y1, zb), (X1, Y1, zb), (X1, Y0, zb))
            for z0, z1 in exposed(iv, get(i + 1, j)):   # +X
                quad((X1, Y0, z0), (X1, Y1, z0), (X1, Y1, z1), (X1, Y0, z1))
            for z0, z1 in exposed(iv, get(i - 1, j)):   # -X
                quad((X0, Y1, z0), (X0, Y0, z0), (X0, Y0, z1), (X0, Y1, z1))
            for z0, z1 in exposed(iv, get(i, j + 1)):   # +Y
                quad((X1, Y1, z0), (X0, Y1, z0), (X0, Y1, z1), (X1, Y1, z1))
            for z0, z1 in exposed(iv, get(i, j - 1)):   # -Y
                quad((X0, Y0, z0), (X1, Y0, z0), (X1, Y0, z1), (X0, Y0, z1))
    return tris


def write_stl(path, tris):
    with open(path, 'wb') as f:
        f.write(b'Astana platform'.ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            u = [b[k] - a[k] for k in range(3)]; v = [c[k] - a[k] for k in range(3)]
            n = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
            L = (n[0]**2 + n[1]**2 + n[2]**2) ** 0.5 or 1
            f.write(struct.pack('<12fH', n[0]/L, n[1]/L, n[2]/L, *a, *b, *c, 0))


def pocket_rects(edge):
    """Пазы под замок у края 'right' (x=SIZE) или 'back' (y=SIZE)."""
    r = []
    for p in KEY_POS:
        nw, hw = NECK_W / 2 + CLR, HEAD_W / 2 + CLR
        neck = (SIZE - NECK_L, p - nw, SIZE, p + nw)
        head = (SIZE - NECK_L - HEAD_L - CLR, p - hw, SIZE - NECK_L, p + hw)
        for x0, y0, x1, y1 in (neck, head):
            if edge == 'back':
                x0, y0, x1, y1 = y0, x0, y1, x1
            r.append((x0, y0, x1, y1, 'bottom', POCKET_D))
    return r


def tile(rim_sides, pockets):
    rects = [(0, 0, SIZE, SIZE, 'solid', (0.0, BASE_H))]
    side = {'left': (0, 0, RIM_W, SIZE), 'front': (0, 0, SIZE, RIM_W),
            'right': (SIZE - RIM_W, 0, SIZE, SIZE), 'back': (0, SIZE - RIM_W, SIZE, SIZE)}
    for s in rim_sides:
        rects.append((*side[s], 'top', RIM_H))
    for e in pockets:
        rects += pocket_rects(e)
    return column_mesh(rects, [0, POCKET_D, BASE_H, RIM_H])


# ---------- БЫСТРЫЙ КАРКАС (~30 мин) ----------
F_SUPPORT_H = 8.0     # высота рёбер/стенок, на них ложится лист
F_SHEET = 5.0         # толщина листа (пенокартон 5 мм)
F_RIM_T = 1.6         # толщина наружного бортика
F_WALL_T = 1.2        # толщина стенок на стыках
F_RIB_T = 0.9         # толщина внутренних рёбер
F_FLOOR = 0.6         # дно (0 = без дна). 0.6 = 2 слоя по 0.3


def frame(floor=0.0):
    S, h, H = SIZE, F_SUPPORT_H, F_SUPPORT_H + F_SHEET
    c = S / 2
    rects = [(0, 0, S, S, 'solid', (0.0, floor))] if floor else []
    rects += [
        (c - F_RIB_T/2, 0, c + F_RIB_T/2, S, 'solid', (0.0, h)),   # ребро вдоль Y
        (0, c - F_RIB_T/2, S, c + F_RIB_T/2, 'solid', (0.0, h)),   # ребро вдоль X
        (S - F_WALL_T, 0, S, S, 'solid', (0.0, h)),                # стенка-стык справа
        (0, S - F_WALL_T, S, S, 'solid', (0.0, h)),                # стенка-стык сзади
        (0, 0, F_RIM_T, S, 'solid', (0.0, H)),                     # бортик слева
        (0, 0, S, F_RIM_T, 'solid', (0.0, H)),                     # бортик спереди
    ]
    return column_mesh(rects, [0, h, H] + ([floor] if floor else []))


def key():
    t, L = KEY_T, 2 * (NECK_L + HEAD_L)
    rects = [
        (0, HEAD_W/2 - NECK_W/2, L, HEAD_W/2 + NECK_W/2, 'solid', (0.0, t)),  # перемычка
        (0, 0, HEAD_L, HEAD_W, 'solid', (0.0, t)),
        (L - HEAD_L, 0, L, HEAD_W, 'solid', (0.0, t)),
    ]
    return column_mesh(rects, [0, t])


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl')
    os.makedirs(out, exist_ok=True)
    files = {
        'plitka_25x25_ugolnaya_x8.stl': tile(['left', 'front'], ['right', 'back']),
        'zamok_kostochka_x18.stl': key(),
        'plitka_25x25_odinochnaya_bortik4.stl': tile(['left', 'front', 'right', 'back'], []),
        'karkas_25x25_bystryi_x8.stl': frame(),
        'karkas_25x25_s_dnom_x8.stl': frame(F_FLOOR),
    }
    for name, tris in files.items():
        write_stl(os.path.join(out, name), tris)
        print(f'{name}: {len(tris)} треугольников')
