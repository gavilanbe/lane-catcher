#!/usr/bin/env python3
"""
Yoshi pseudo-3D girando sobre su eje en la terminal.

Tecnica:
  - Pixel-art a color (ANSI truecolor, 24-bit).
  - Render con medios-bloques  ▀  -> 2 pixeles por celda (doble resolucion vertical).
  - "Billboard spin": el ancho se comprime segun |cos(angulo)| simulando rotacion 3D.
  - Se intercambia sprite de frente / espalda al cruzar el perfil.
  - Barrido de luz (highlight) que recorre la superficie => sensacion de volumen cilindrico.

Uso:  python3 yoshi_spin.py        (Ctrl-C para salir)
"""

import math
import sys
import time

# ---------------------------------------------------------------- paleta
# letra -> (r,g,b)  ;  '.' = transparente
PAL = {
    'k': (24, 54, 24),     # contorno verde muy oscuro
    'g': (95, 200, 60),    # verde Yoshi
    'h': (60, 150, 40),    # verde sombra (espalda)
    'w': (250, 250, 250),  # blanco (panza / ojos)
    'e': (30, 30, 35),     # pupila
    'o': (255, 130, 0),    # naranja (nariz / botas)
    'r': (228, 55, 46),    # rojo (caparazon)
}

# ---------------------------------------------------------------- sprites
FRONT = [
    "        kkkkkk        ",
    "      kkggggggkk      ",
    "     kggggggggggk     ",
    "    kgggggggggggggk   ",
    "   kggwwwgggggwwwggk  ",
    "   kgweewgggggweewgk  ",
    "   kgweewgggggweewgk  ",
    "   kggwwwgggggwwwggk  ",
    "   kgggggggggggggggk  ",
    "    kggggooooooggggk  ",
    "    kgggoooooooogggk  ",
    "     kgggoooooogggk   ",
    "      kggggooooggk    ",
    "       kgggggggggk    ",
    "        kgggggggk     ",
    "       kgggggggggk    ",
    "      kgggggggggggk   ",
    "     rggwwwwwwwwwggr  ",
    "     rgwwwwwwwwwwwgr  ",
    "     rgwwwwwwwwwwwgr  ",
    "     rggwwwwwwwwwggr  ",
    "      khgggggggggkh   ",
    "       kgg kk ggk     ",
    "       kg k  k gk     ",
    "       kg      gk     ",
    "      ooooo  ooooo    ",
    "     oooooo  oooooo   ",
    "     oooooo  oooooo   ",
]

BACK = [
    "        kkkkkk        ",
    "      kkhhhhhhkk      ",
    "     khhhhhhhhhhk     ",
    "    khhhhhhhhhhhhk     ",
    "   khhhhhhhhhhhhhhk   ",
    "   khhhhhhhhhhhhhhk   ",
    "   khhhhhhhhhhhhhhk   ",
    "   khhhhhhhhhhhhhhk   ",
    "    khhhhhhhhhhhhk    ",
    "     khhhhhhhhhhk     ",
    "      khhhhhhhhk      ",
    "       khhhhhhk       ",
    "        khhhhk        ",
    "       khhhhhhk       ",
    "      khhrrrrhhk      ",
    "     khrrrrrrrrhk     ",
    "     hrrrwrrwrrrh     ",
    "     hrrrrrrrrrrh     ",
    "     hrrwrrrrwrrh     ",
    "     khrrrrrrrrhk     ",
    "      khhrrrrhhk      ",
    "       khhhhhhk       ",
    "       khh kk hk      ",
    "       kh k  k h      ",
    "       kh      h      ",
    "      ooooo  ooooo    ",
    "     oooooo  oooooo   ",
    "     oooooo  oooooo   ",
]


def normalize(sprite):
    w = max(len(r) for r in sprite)
    return [r.ljust(w, '.') for r in sprite], w


FRONT, FW = normalize(FRONT)
BACK, BW = normalize(BACK)
W = max(FW, BW)
H = len(FRONT)
FRONT = [r.ljust(W, '.') for r in FRONT]
BACK = [r.ljust(W, '.') for r in BACK]


def shade(rgb, b):
    return (
        max(0, min(255, int(rgb[0] * b))),
        max(0, min(255, int(rgb[1] * b))),
        max(0, min(255, int(rgb[2] * b))),
    )


def build_frame(theta):
    """Devuelve buffer H x W de (r,g,b) o None segun el angulo theta."""
    cosv = math.cos(theta)
    sprite = FRONT if cosv >= 0 else BACK
    cur_w = max(1, int(round(W * abs(cosv))))
    start = (W - cur_w) // 2

    buf = [[None] * W for _ in range(H)]

    for ox in range(cur_w):
        u = (ox / (cur_w - 1) * 2 - 1) if cur_w > 1 else 0.0  # -1..1
        # columna fuente (espejo segun sentido del giro)
        if cosv >= 0:
            src_x = int(ox / cur_w * W)
        else:
            src_x = int((cur_w - 1 - ox) / cur_w * W)
        src_x = min(W - 1, src_x)

        # luz: highlight que barre la superficie con la rotacion
        light = 0.62 + 0.42 * math.cos(u * 1.35 - theta)
        light = max(0.35, min(1.18, light))

        for y in range(H):
            ch = sprite[y][src_x]
            if ch == '.' or ch == ' ':
                continue
            buf[y][start + ox] = shade(PAL[ch], light)
    return buf


def render(buf):
    out = []
    for y in range(0, H - 1, 2):
        top = buf[y]
        bot = buf[y + 1]
        line = []
        for x in range(W):
            t = top[x]
            b = bot[x]
            if t is None and b is None:
                line.append('\033[0m ')
            elif t is not None and b is not None:
                line.append(f"\033[38;2;{t[0]};{t[1]};{t[2]}m"
                            f"\033[48;2;{b[0]};{b[1]};{b[2]}m▀")
            elif t is not None:
                line.append(f"\033[0m\033[38;2;{t[0]};{t[1]};{t[2]}m▀")
            else:
                line.append(f"\033[0m\033[38;2;{b[0]};{b[1]};{b[2]}m▄")
        line.append('\033[0m')
        out.append(''.join(line))
    return '\n'.join(out)


def main():
    theta = 0.0
    step = 0.18
    try:
        sys.stdout.write('\033[2J\033[?25l')  # limpiar + ocultar cursor
        while True:
            frame = render(build_frame(theta))
            sys.stdout.write('\033[H')         # cursor al inicio
            sys.stdout.write(frame)
            sys.stdout.write('\033[0m\n  \033[2m~ Yoshi pseudo-3D ~  (Ctrl-C para salir)\033[0m')
            sys.stdout.flush()
            theta = (theta + step) % (2 * math.pi)
            time.sleep(0.06)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write('\033[0m\033[?25h\n')
        sys.stdout.flush()


if __name__ == '__main__':
    main()
