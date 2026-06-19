#!/usr/bin/env python3
"""
LANE CATCHER — terminal game (curses).

La bola cae desde una ventana arriba a la izquierda y rebota en arcos
sucesivos en las 3 zonas:  IZQUIERDA → CENTRO → DERECHA → SALE.
Tienes que tener la barra colocada en la zona correcta en CADA uno de
los 3 rebotes. Si fallas uno, la bola se cae al suelo y pierdes vida.

Features:
  * Combo multiplier (×1 → ×5 a partir de cadenas de 8/16/24/32 rebotes)
  * 8 oleadas con curva de dificultad creciente
  * Bola de ESCUDO (power-up): atrápala para ganar una carga que salva
    automáticamente el siguiente fallo sin perder vida ni combo (máx. 2)
  * High score persistente (~/.lane_catcher_hs)
  * Screen shake en fallos, paddle reactivo al combo, partículas
"""
import curses
import math
import os
import random
import time
from pathlib import Path

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

ASSET_DIR = Path(__file__).resolve().parent / "assets"


class Audio:
    """pygame.mixer wrapper. Degrades silently if pygame or assets missing."""

    BGM = ("title", "gameplay", "gameover")
    SFX = (
        "bounce_z1_a", "bounce_z1_b", "bounce_z1_c",
        "bounce_z2_a", "bounce_z2_b", "bounce_z2_c",
        "bounce_z3_a", "bounce_z3_b", "bounce_z3_c",
        "miss", "combo", "clear", "wave_up", "gameover_stinger",
    )

    def bounce_for(self, lane):
        """Pick a random bounce variant for the given lane (0/1/2)."""
        return random.choice([
            f"bounce_z{lane + 1}_a",
            f"bounce_z{lane + 1}_b",
            f"bounce_z{lane + 1}_c",
        ])

    def __init__(self, asset_dir):
        self.asset_dir = asset_dir
        self.enabled = False
        self.pygame = None
        self.sfx = {}
        self.current_bgm = None
        try:
            import pygame
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            self.pygame = pygame
            self.enabled = True
            for name in self.SFX:
                p = asset_dir / "sfx" / f"{name}.wav"
                if p.exists():
                    try:
                        self.sfx[name] = pygame.mixer.Sound(str(p))
                    except Exception:
                        pass
        except Exception:
            self.enabled = False

    def play_bgm(self, name, loop=True, volume=0.45):
        if not self.enabled:
            return
        if self.current_bgm == name:
            return
        p = self.asset_dir / "bgm" / f"{name}.wav"
        if not p.exists():
            return
        try:
            self.pygame.mixer.music.stop()
            self.pygame.mixer.music.load(str(p))
            self.pygame.mixer.music.set_volume(volume)
            self.pygame.mixer.music.play(-1 if loop else 0)
            self.current_bgm = name
        except Exception:
            pass

    def stop_bgm(self):
        if not self.enabled:
            return
        try:
            self.pygame.mixer.music.stop()
            self.current_bgm = None
        except Exception:
            pass

    def play_sfx(self, name, volume=0.75):
        if not self.enabled:
            return
        s = self.sfx.get(name)
        if not s:
            return
        try:
            s.set_volume(volume)
            s.play()
        except Exception:
            pass

    def shutdown(self):
        if not self.enabled:
            return
        try:
            self.pygame.mixer.music.stop()
            self.pygame.mixer.quit()
        except Exception:
            pass


FIELD_W = 51
FIELD_H = 22
LANES = 3
LANE_W = FIELD_W // LANES
LANE_X = [LANE_W // 2 + i * LANE_W for i in range(LANES)]
PADDLE_Y = FIELD_H - 4
FLOOR_Y = FIELD_H - 3
SPAWN_X = 4.0
SPAWN_Y = 2.0
EXIT_X = float(FIELD_W + 5)
EXIT_Y = 3.0
INITIAL_LIVES = 3

HIGH_SCORE_PATH = os.path.expanduser('~/.lane_catcher_hs')


def load_high_score():
    try:
        with open(HIGH_SCORE_PATH) as f:
            return int(f.read().strip())
    except Exception:
        return 0


def save_high_score(score):
    try:
        with open(HIGH_SCORE_PATH, 'w') as f:
            f.write(str(score))
    except Exception:
        pass


# (score_threshold, spawn_delay, speed_weights_for_1_to_5)
WAVES = [
    (0,    110, [5, 4, 1, 0, 0]),
    (150,   92, [3, 5, 3, 1, 0]),
    (380,   75, [2, 3, 4, 2, 1]),
    (750,   60, [1, 2, 4, 3, 2]),
    (1300,  48, [1, 1, 3, 4, 3]),
    (2200,  40, [0, 1, 2, 4, 4]),
    (3500,  33, [0, 0, 2, 4, 5]),
    (5500,  28, [0, 0, 1, 3, 6]),
]


def wave_for(score):
    wave_idx = 0
    delay, weights = WAVES[0][1], WAVES[0][2]
    for i, (thr, d, w) in enumerate(WAVES):
        if score >= thr:
            wave_idx = i
            delay, weights = d, w
    return wave_idx + 1, delay, weights


def combo_mult(combo):
    return min(5, 1 + combo // 8)


def bar(frac, width, fill='█', empty='░'):
    frac = max(0.0, min(1.0, frac))
    n = int(round(frac * width))
    return fill * n + empty * (width - n)


def combo_progress(combo):
    """Fraction filled toward the next combo multiplier (maxes at combo 32)."""
    if combo >= 32:
        return 1.0
    return (combo % 8) / 8.0


def wave_progress(score):
    """Fraction of score progress toward the next wave threshold."""
    thr, nxt = 0, None
    for i, (t, _d, _w) in enumerate(WAVES):
        if score >= t:
            thr = t
            nxt = WAVES[i + 1][0] if i + 1 < len(WAVES) else None
    if nxt is None:
        return 1.0
    return (score - thr) / (nxt - thr)


def combo_color(combo):
    if combo >= 32:
        return [1, 5, 2, 4, 3][int(time.time() * 6) % 5]
    if combo >= 24:
        return 5
    if combo >= 16:
        return 4
    if combo >= 8:
        return 2
    return 3


SPEED_COLOR = {1: 3, 2: 4, 3: 2, 4: 5, 5: 1}


# ---- 256-color helpers ------------------------------------------------------
def rgb6(r, g, b):
    """xterm-256 color-cube index for r,g,b each in 0..5."""
    return 16 + 36 * r + 6 * g + b


def gray(n):
    """xterm-256 grayscale ramp index (n in 0..23, dark -> light)."""
    return 232 + max(0, min(23, n))


# Bright head -> dark tail RGB(0..5) base hue per ball speed.
SPEED_RGB = {
    1: (0, 5, 1),   # green   (slow)
    2: (1, 4, 5),   # cyan
    3: (5, 5, 0),   # yellow
    4: (5, 1, 5),   # magenta
    5: (5, 2, 0),   # red-orange (fast)
}


def _ramp(rgb, steps):
    r, g, b = rgb
    out = []
    for k in range(steps):
        f = 1.0 - 0.80 * (k / max(1, steps - 1))
        out.append(rgb6(round(r * f), round(g * f), round(b * f)))
    return out


SPEED_RAMPS = {s: _ramp(rgb, 6) for s, rgb in SPEED_RGB.items()}
STAR_LEVELS = [gray(6), gray(11), gray(16), gray(23)]   # twinkle brightness
# Moving rainbow for the title logo gradient.
RAINBOW = [
    rgb6(5, 0, 0), rgb6(5, 2, 0), rgb6(5, 5, 0), rgb6(2, 5, 0),
    rgb6(0, 5, 0), rgb6(0, 5, 3), rgb6(0, 5, 5), rgb6(0, 3, 5),
    rgb6(0, 0, 5), rgb6(3, 0, 5), rgb6(5, 0, 5), rgb6(5, 0, 2),
]

# Legacy 8-color pair index -> RGB(0..5) base, used to fade particles in 256c.
LEGACY_RGB = {
    1: (5, 0, 0), 2: (5, 5, 0), 3: (0, 5, 0), 4: (0, 5, 5),
    5: (5, 0, 5), 6: (5, 5, 5), 7: (1, 2, 5),
}

# (sub-col 0/1, sub-row 0..3) -> braille dot bit. Cell = 2 wide x 4 tall.
BRAILLE_BITS = {
    (0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (0, 3): 0x40,
    (1, 0): 0x08, (1, 1): 0x10, (1, 2): 0x20, (1, 3): 0x80,
}


class Palette:
    """Lazily allocates 256-color pairs; degrades to no-op if unsupported."""

    def __init__(self):
        self.rich = False
        try:
            self.rich = curses.COLORS >= 256
        except Exception:
            self.rich = False
        self._pairs = {}
        self._next = 16          # legacy pairs 1..7 stay reserved
        self._max = 0
        try:
            self._max = min(curses.COLOR_PAIRS, 250)
        except Exception:
            self._max = 0

    def pair(self, idx):
        """curses attr for an xterm-256 color index (fg on default bg)."""
        if not self.rich:
            return 0
        n = self._pairs.get(idx)
        if n is None:
            if self._next >= self._max:
                return 0
            n = self._next
            try:
                curses.init_pair(n, idx, -1)
            except curses.error:
                return 0
            self._pairs[idx] = n
            self._next += 1
        return curses.color_pair(n)


# Game modes: (key, label, one-line description).
MODES = [
    ("seq", "CLÁSICO", "Las bolas siempre van z1 → z2 → z3. Para empezar."),
    ("random", "ALEATORIO", "Cada bola elige sus 3 carriles al azar. Caos."),
]


def make_lane_sequence(mode="random"):
    """Target lane (0/1/2) for each of the 3 bounces, per game mode."""
    if mode == "seq":
        return [0, 1, 2]
    return [random.randint(0, LANES - 1) for _ in range(3)]


class Ball:
    def __init__(self, speed, lanes=None, is_power=False):
        self.speed = speed
        self.is_power = is_power
        self.lanes = lanes if lanes is not None else make_lane_sequence()
        self.phase = 0
        self.alive = True
        self.dt = 0.014 + 0.005 * speed
        self._setup_arc()
        self.trail = []

    def arc_for(self, phase):
        """(y0, x0, y1, x1, peak_h) for a given phase, using this ball's lanes."""
        if phase == 0:
            return (SPAWN_Y, SPAWN_X, float(PADDLE_Y),
                    float(LANE_X[self.lanes[0]]), 2.0)
        if phase == 1:
            return (float(PADDLE_Y), float(LANE_X[self.lanes[0]]),
                    float(PADDLE_Y), float(LANE_X[self.lanes[1]]), 6.0)
        if phase == 2:
            return (float(PADDLE_Y), float(LANE_X[self.lanes[1]]),
                    float(PADDLE_Y), float(LANE_X[self.lanes[2]]), 6.0)
        if phase == 3:
            return (float(PADDLE_Y), float(LANE_X[self.lanes[2]]),
                    EXIT_Y, EXIT_X, 4.0)
        return None

    def _setup_arc(self):
        arc = self.arc_for(self.phase)
        self.y0, self.x0, self.y1, self.x1, self.peak_h = arc
        self.t = 0.0
        self.cy, self.cx = self.y0, self.x0

    def calc_pos(self, p):
        x = self.x0 + (self.x1 - self.x0) * p
        y = self.y0 + (self.y1 - self.y0) * p - self.peak_h * 4 * p * (1 - p)
        return (y, x)

    def step(self):
        self.trail.append((self.cy, self.cx))
        if len(self.trail) > 6:
            self.trail.pop(0)
        self.t += self.dt
        if self.t >= 1.0:
            self.t = 1.0
            self.cy, self.cx = self.calc_pos(1.0)
            return True
        self.cy, self.cx = self.calc_pos(self.t)
        return False

    def next_phase(self):
        self.phase += 1
        self._setup_arc()

    def landing_lane(self):
        if self.phase < 3:
            return self.lanes[self.phase]
        return None

    def predicted_landing_frames(self):
        return max(0.0, 1.0 - self.t) / max(self.dt, 1e-6)

    def predicted_path(self, samples=8):
        """Points (y, x) along the *remaining* current arc, for telegraphing."""
        pts = []
        if self.t >= 1.0:
            return pts
        for k in range(1, samples + 1):
            p = self.t + (1.0 - self.t) * (k / samples)
            pts.append(self.calc_pos(p))
        return pts


class Game:
    def __init__(self, win, oy, ox, high_score, audio=None, pal=None,
                 mode="random"):
        self.win = win
        self.oy_base = oy
        self.ox_base = ox
        self.oy = oy
        self.ox = ox
        self.high_score = high_score
        self.audio = audio
        self.pal = pal if pal is not None else Palette()
        self.mode = mode
        self.paddle = 0
        self.balls = []
        self.particles = []
        self.popups = []
        self.score = 0
        self.lives = INITIAL_LIVES
        self.frame = 0
        self.spawn_timer = 0
        self.spawn_delay = 110
        self.speed_weights = WAVES[0][2]
        self.wave = 1
        self.combo = 0
        self.max_combo = 0
        self.bounces_total = 0
        self.balls_completed = 0
        self.game_over = False
        self.flash = 0
        self.paddle_shake = 0
        self.window_glow = 0
        self.shake_frames = 0
        self.shake_strength = 0
        self.last_wave_announced = 1
        self.shield = 0          # stored shield charges (each saves one miss)
        self.shield_flash = 0    # frames left of "charge consumed" flash
        self.shield_gain = 0     # frames left of "charge gained" pulse

    def put(self, y, x, ch, attr=0):
        try:
            self.win.addstr(self.oy + y, self.ox + x, ch, attr)
        except curses.error:
            pass

    def handle_input(self, ch):
        if ch in (curses.KEY_LEFT, ord('a'), ord('A'), ord('h')):
            self.paddle = 0
        elif ch in (curses.KEY_DOWN, ord('s'), ord('S'), ord('j')):
            self.paddle = 1
        elif ch in (curses.KEY_RIGHT, ord('d'), ord('D'), ord('l')):
            self.paddle = 2

    def trigger_shake(self, strength, frames):
        self.shake_frames = max(self.shake_frames, frames)
        self.shake_strength = max(self.shake_strength, strength)

    def apply_shake(self):
        if self.shake_frames > 0:
            self.shake_frames -= 1
            s = self.shake_strength
            self.oy = self.oy_base + random.randint(-s, s)
            self.ox = self.ox_base + random.randint(-s, s)
            if self.shake_frames == 0:
                self.shake_strength = 0
        else:
            self.oy = self.oy_base
            self.ox = self.ox_base

    def spawn(self):
        self.spawn_timer += 1
        if self.spawn_timer >= self.spawn_delay:
            self.spawn_timer = 0
            if sum(self.speed_weights) == 0:
                speed = 5
            else:
                speed = random.choices([1, 2, 3, 4, 5],
                                       weights=self.speed_weights)[0]
            # Occasionally a slower POWER ball that grants a shield charge.
            # Only when you're not already maxed and none is on screen.
            is_power = (self.shield < 2
                        and not any(b.is_power for b in self.balls)
                        and random.random() < 0.08)
            if is_power:
                speed = random.choice([1, 2])
            self.balls.append(
                Ball(speed, make_lane_sequence(self.mode), is_power=is_power))
            self.window_glow = 6

    def on_bounce(self, b, lane):
        self.combo += 1
        if self.combo > self.max_combo:
            self.max_combo = self.combo
        self.bounces_total += 1
        mult = combo_mult(self.combo)
        gain = 10 * b.speed * (lane + 1) * mult
        self.score += gain
        text = f"+{gain}"
        if mult > 1:
            text += f" x{mult}"
        self.popups.append({
            'x': b.cx, 'y': b.cy - 1,
            'text': text, 'life': 14,
            'color': SPEED_COLOR[b.speed],
        })
        for _ in range(10 + b.speed * 2):
            self.particles.append({
                'x': b.cx, 'y': b.cy,
                'dx': random.uniform(-1.4, 1.4),
                'dy': random.uniform(-1.5, -0.2),
                'life': random.randint(5, 12),
                'color': SPEED_COLOR[b.speed],
            })
        self.paddle_shake = 3
        if self.audio:
            self.audio.play_sfx(self.audio.bounce_for(lane))
        if self.combo in (8, 16, 24, 32, 50, 75, 100):
            self.popups.append({
                'x': FIELD_W / 2.0, 'y': FIELD_H / 2.0 - 1,
                'text': f"COMBO x{self.combo}!", 'life': 30,
                'color': combo_color(self.combo),
            })
            if self.audio:
                self.audio.play_sfx("combo")
        # Catching a power ball (its first bounce) banks a shield charge.
        if b.is_power and b.phase == 0 and self.shield < 2:
            self.shield += 1
            self.shield_gain = 14
            self.popups.append({
                'x': b.cx, 'y': b.cy - 2,
                'text': "SHIELD +1", 'life': 26, 'color': 4,
            })
            for _ in range(20):
                self.particles.append({
                    'x': b.cx, 'y': b.cy,
                    'dx': random.uniform(-1.6, 1.6),
                    'dy': random.uniform(-1.6, -0.2),
                    'life': random.randint(6, 14),
                    'color': 4,
                })
            if self.audio:
                self.audio.play_sfx("combo")

    def on_shield_save(self, b, lane):
        """Spend a shield charge to auto-rescue a ball that would be missed."""
        self.shield -= 1
        self.shield_flash = 10
        self.bounces_total += 1
        gain = 5 * b.speed
        self.score += gain
        self.popups.append({
            'x': b.cx, 'y': b.cy - 1,
            'text': "SAVED!", 'life': 20, 'color': 4,
        })
        for _ in range(14):
            self.particles.append({
                'x': float(LANE_X[lane]), 'y': float(PADDLE_Y),
                'dx': random.uniform(-1.4, 1.4),
                'dy': random.uniform(-1.6, -0.2),
                'life': random.randint(5, 12),
                'color': 4,
            })
        self.paddle_shake = 3
        if self.audio:
            self.audio.play_sfx(self.audio.bounce_for(lane))

    def on_exit_success(self, b):
        self.balls_completed += 1
        gain = 50 * b.speed * combo_mult(self.combo)
        self.score += gain
        self.popups.append({
            'x': float(FIELD_W - 6), 'y': float(EXIT_Y + 1),
            'text': f"+{gain} CLEAR!", 'life': 22,
            'color': 2,
        })
        if self.audio:
            self.audio.play_sfx("clear")

    def on_miss(self, b):
        if self.combo >= 8:
            self.popups.append({
                'x': b.cx, 'y': float(FLOOR_Y - 2),
                'text': f"x{self.combo} BROKEN", 'life': 22,
                'color': 1,
            })
        self.combo = 0
        self.lives -= 1
        self.flash = 8
        self.trigger_shake(2, 6)
        for _ in range(16):
            self.particles.append({
                'x': b.cx, 'y': FLOOR_Y,
                'dx': random.uniform(-2.0, 2.0),
                'dy': random.uniform(-1.5, -0.2),
                'life': random.randint(6, 14),
                'color': 1,
            })
        if self.audio:
            self.audio.play_sfx("miss")
        if self.lives <= 0:
            self.game_over = True
            if self.audio:
                self.audio.play_sfx("gameover_stinger")

    def update(self):
        self.frame += 1
        if self.flash > 0:
            self.flash -= 1
        if self.paddle_shake > 0:
            self.paddle_shake -= 1
        if self.window_glow > 0:
            self.window_glow -= 1
        if self.shield_flash > 0:
            self.shield_flash -= 1
        if self.shield_gain > 0:
            self.shield_gain -= 1

        new_wave, new_delay, new_weights = wave_for(self.score)
        if new_wave != self.last_wave_announced:
            self.popups.append({
                'x': FIELD_W / 2.0, 'y': 5.0,
                'text': f"-- WAVE {new_wave} --",
                'life': 35, 'color': new_wave % 6 + 1,
            })
            self.last_wave_announced = new_wave
            if self.audio:
                self.audio.play_sfx("wave_up")
        self.wave = new_wave
        self.spawn_delay = new_delay
        self.speed_weights = new_weights

        for b in self.balls[:]:
            if not b.alive:
                self.balls.remove(b)
                continue
            done = b.step()
            if not done:
                continue
            lane = b.landing_lane()
            if lane is not None:
                if lane == self.paddle:
                    self.on_bounce(b, lane)
                    b.next_phase()
                elif self.shield > 0:
                    self.on_shield_save(b, lane)
                    b.next_phase()
                else:
                    self.on_miss(b)
                    b.alive = False
            else:
                self.on_exit_success(b)
                b.alive = False

        for p in self.particles[:]:
            p['x'] += p['dx']
            p['y'] += p['dy']
            p['dy'] += 0.13
            p['life'] -= 1
            if p['life'] <= 0:
                self.particles.remove(p)

        for pu in self.popups[:]:
            pu['y'] -= 0.18
            pu['life'] -= 1
            if pu['life'] <= 0:
                self.popups.remove(pu)

        self.spawn()
        self.apply_shake()

    def draw_border(self):
        # Border pulses red on a miss, otherwise calm blue.
        if self.flash > 0 and (self.flash // 2) % 2 == 0:
            attr = curses.color_pair(1) | curses.A_BOLD
        else:
            attr = curses.color_pair(7)
        for x in range(FIELD_W):
            self.put(0, x, '═', attr)
            self.put(FIELD_H - 1, x, '═', attr)
        for y in range(FIELD_H):
            self.put(y, 0, '║', attr)
            self.put(y, FIELD_W - 1, '║', attr)
        self.put(0, 0, '╔', attr)
        self.put(0, FIELD_W - 1, '╗', attr)
        self.put(FIELD_H - 1, 0, '╚', attr)
        self.put(FIELD_H - 1, FIELD_W - 1, '╝', attr)

    def draw_window(self):
        glow = self.window_glow > 0
        color = 2 if glow else 5
        attr = curses.color_pair(color) | (curses.A_BOLD if glow else 0)
        self.put(1, 2, '┌──┐', attr)
        self.put(2, 2, '│▓▓│', attr)
        self.put(3, 2, '└──┘', attr)
        flame_offset = (self.frame // 3) % 3
        flames = ['╱╲', '╳╳', '╲╱'][flame_offset]
        flame_color = [1, 2, 1][flame_offset]
        self.put(0, 3, flames, curses.color_pair(flame_color) | curses.A_BOLD)

    def draw_exit_arrow(self):
        pulse = (self.frame // 6) % 2 == 0
        attr = curses.color_pair(3) | (curses.A_BOLD if pulse else curses.A_DIM)
        self.put(int(EXIT_Y), FIELD_W - 5, '═▶▶', attr)
        self.put(int(EXIT_Y) + 1, FIELD_W - 5, 'EXIT',
                 curses.color_pair(3) | curses.A_DIM)

    def lane_urgency(self):
        """Map lane -> frames until the soonest ball lands there."""
        urgency = {}
        for b in self.balls:
            lane = b.landing_lane()
            if lane is None:
                continue
            cur = urgency.get(lane, math.inf)
            urgency[lane] = min(cur, b.predicted_landing_frames())
        return urgency

    def draw_lanes(self):
        urgency = self.lane_urgency()
        # Subtle dotted separators between the 3 zones, in the lower field.
        for bx in (LANE_W, LANE_W * 2):
            for y in range(PADDLE_Y - 5, FLOOR_Y + 1):
                self.put(y, bx, '┊', curses.color_pair(7) | curses.A_DIM)

        labels = ('z1', 'z2', 'z3')
        for i, lx in enumerate(LANE_X):
            frames_left = urgency.get(i, math.inf)
            if frames_left < 10:                      # imminent -> red
                blink = (self.frame // 2) % 2 == 0
                ind = '▲▲▲'
                ind_attr = curses.color_pair(1) | (curses.A_BOLD if blink else 0)
                zone_attr = curses.color_pair(1) | curses.A_BOLD
                tint = '▒'
            elif frames_left < 25:                    # soon -> amber
                ind = '▴▴▴'
                ind_attr = curses.color_pair(2) | curses.A_BOLD
                zone_attr = curses.color_pair(2) | curses.A_BOLD
                tint = '░'
            else:                                     # idle -> dim
                ind = '···'
                ind_attr = curses.color_pair(6) | curses.A_DIM
                zone_attr = curses.color_pair(7) | curses.A_DIM
                tint = None
            # Highlight the target lane as a glowing landing pad.
            if tint is not None:
                for dx in range(-LANE_W // 2 + 1, LANE_W // 2):
                    self.put(FLOOR_Y, lx + dx, tint, zone_attr | curses.A_DIM)
            self.put(FLOOR_Y + 1, lx - 1, ind, ind_attr)
            label = f'═ {labels[i]} ═'
            self.put(FLOOR_Y + 2, lx - len(label) // 2, label, zone_attr)

    def draw_telegraph(self):
        # Faint hollow dots tracing where each ball's current arc will land.
        for b in self.balls:
            if b.is_power:
                glyph, color = '◇', 4
            else:
                glyph, color = '∘', SPEED_COLOR[b.speed]
            for py, px in b.predicted_path(8):
                y, x = int(round(py)), int(round(px))
                if 1 <= y < FIELD_H - 1 and 1 <= x < FIELD_W - 1:
                    self.put(y, x, glyph, curses.color_pair(color) | curses.A_DIM)

    def draw_shield_dome(self, cx):
        """Protective dome arched over the catcher when shield charges are held."""
        y = PADDLE_Y - 2
        if self.shield_flash > 0:                    # charge just spent: shatter
            if (self.shield_flash // 2) % 2 == 0:
                attr = (self.pal.pair(rgb6(5, 5, 5)) or
                        curses.color_pair(6)) | curses.A_BOLD
                self.put(y, cx - 3, '╳╳╳╳╳╳╳', attr)
            return
        if self.shield <= 0:
            return
        bright = (self.frame // 3) % 2 == 0 or self.shield_gain > 0
        dome_idx = rgb6(0, 5, 5) if bright else rgb6(0, 3, 5)
        attr = (self.pal.pair(dome_idx) or curses.color_pair(4)) | curses.A_BOLD
        self.put(y, cx - 3, '╭', attr)
        self.put(y, cx - 2, '─────', attr)
        self.put(y, cx + 3, '╮', attr)
        pips = '◆◆' if self.shield >= 2 else '◆'   # charge count on the dome
        self.put(y, cx - len(pips) // 2, pips, attr)

    def draw_paddle(self):
        px = LANE_X[self.paddle]
        shake = random.choice([-1, 0, 1]) if self.paddle_shake > 0 else 0
        cx = px + shake
        legacy = combo_color(self.combo)
        tier = min(5, 1 + self.combo // 8)          # glow tier by combo
        if self.pal.rich:
            core_rgb = rgb6(5, 5, 5) if (self.frame // 3) % 2 == 0 else rgb6(4, 4, 5)
            glow_idx = [rgb6(0, 2, 5), rgb6(0, 3, 5), rgb6(0, 5, 4),
                        rgb6(3, 5, 0), rgb6(5, 4, 0), rgb6(5, 1, 2)][tier]
            base_attr = (self.pal.pair(glow_idx) or
                         curses.color_pair(legacy)) | curses.A_BOLD
            rim_attr = (self.pal.pair(rgb6(5, 5, 5)) or
                        curses.color_pair(6)) | curses.A_BOLD
            core_attr = (self.pal.pair(core_rgb) or
                         curses.color_pair(legacy)) | curses.A_BOLD
        else:
            base_attr = curses.color_pair(legacy) | curses.A_BOLD
            rim_attr = base_attr
            core_attr = base_attr | curses.A_REVERSE
        if self.paddle_shake > 0:                    # catch flash
            base_attr |= curses.A_REVERSE
            rim_attr |= curses.A_REVERSE

        # Shield dome (or its shatter flash) arched above the cup.
        self.draw_shield_dome(cx)

        # Cup mouth: funnel walls + a concave scoop lip that "catches".
        self.put(PADDLE_Y - 1, cx - 3, '╲', rim_attr)
        for dx in (-2, -1, 0, 1, 2):
            self.put(PADDLE_Y - 1, cx + dx, '▁', rim_attr)
        self.put(PADDLE_Y - 1, cx + 3, '╱', rim_attr)
        # Base: rounded ends, solid body, pulsing energy core.
        self.put(PADDLE_Y, cx - 3, '╰', base_attr)
        for dx in (-2, -1, 1, 2):
            self.put(PADDLE_Y, cx + dx, '█', base_attr)
        self.put(PADDLE_Y, cx, '█' if (self.frame // 2) % 2 == 0 else '▓',
                 core_attr)
        self.put(PADDLE_Y, cx + 3, '╯', base_attr)

        # Blinking hint pointing toward the most urgent incoming lane.
        urgency = self.lane_urgency()
        if urgency and (self.frame // 3) % 2 == 0:
            target = min(urgency, key=urgency.get)
            hint = curses.color_pair(2) | curses.A_BOLD
            if target < self.paddle:
                self.put(PADDLE_Y, cx - 5, '◂', hint)
            elif target > self.paddle:
                self.put(PADDLE_Y, cx + 5, '▸', hint)
        if self.combo >= 8:
            aura = '*' if (self.frame // 3) % 2 == 0 else '.'
            self.put(PADDLE_Y - 1, cx - 4, aura, base_attr | curses.A_DIM)
            self.put(PADDLE_Y - 1, cx + 4, aura, base_attr | curses.A_DIM)

    def draw_shadows(self):
        # Soft floor shadow under each ball, tracking its X (depth cue).
        for b in self.balls:
            x = int(round(b.cx))
            if not (1 <= x < FIELD_W - 1):
                continue
            h = max(0.0, min(1.0, b.cy / float(PADDLE_Y)))   # 0 high .. 1 low
            ch = '▁' if h > 0.55 else '·'
            if self.pal.rich:
                attr = self.pal.pair(gray(2 + int(h * 5)))
            else:
                attr = curses.color_pair(7) | curses.A_DIM
            self.put(FLOOR_Y, x, ch, attr)

    def draw_braille_trail(self):
        # Smooth sub-cell comet tail rasterized into braille cells.
        cells = {}
        span, steps = 0.16, 12
        for b in self.balls:
            ramp = SPEED_RAMPS[b.speed]
            for k in range(steps):
                p = b.t - span * (k / steps)
                if p < 0.0:
                    break
                yy, xx = b.calc_pos(p)
                cy, cx = int(yy), int(xx)
                if not (1 <= cy < FIELD_H - 1 and 1 <= cx < FIELD_W - 1):
                    continue
                srow = min(3, max(0, int((yy - cy) * 4)))
                scol = min(1, max(0, int((xx - cx) * 2)))
                bit = BRAILLE_BITS[(scol, srow)]
                ci = ramp[min(len(ramp) - 1, k * len(ramp) // steps)]
                cell = cells.get((cy, cx))
                if cell is None:
                    cells[(cy, cx)] = [bit, ci, k]
                else:
                    cell[0] |= bit
                    if k < cell[2]:
                        cell[1], cell[2] = ci, k
        for (cy, cx), (bits, ci, _) in cells.items():
            attr = (self.pal.pair(ci) or
                    curses.color_pair(6)) | curses.A_DIM
            self.put(cy, cx, chr(0x2800 + bits), attr)

    def draw_balls(self):
        for b in self.balls:
            y, x = int(round(b.cy)), int(round(b.cx))
            if not (1 <= y < FIELD_H - 1 and 1 <= x < FIELD_W - 1):
                continue
            if b.is_power:
                pulse = (self.frame // 2) % 2 == 0
                idx = rgb6(0, 5, 5) if pulse else rgb6(5, 5, 5)
                attr = (self.pal.pair(idx) or curses.color_pair(4)) | curses.A_BOLD
                self.put(y, x, '◆', attr)
                continue
            head = SPEED_RAMPS[b.speed][0]
            attr = (self.pal.pair(head) or
                    curses.color_pair(SPEED_COLOR[b.speed])) | curses.A_BOLD
            self.put(y, x, '◉' if b.phase == 3 else '●', attr)

    def draw_particles(self):
        for p in self.particles:
            y, x = int(round(p['y'])), int(round(p['x']))
            if not (1 <= y < FIELD_H - 1 and 1 <= x < FIELD_W - 1):
                continue
            ch = '✦' if p['life'] > 7 else ('*' if p['life'] > 3 else '·')
            if self.pal.rich:
                br, bg, bb = LEGACY_RGB.get(p['color'], (5, 5, 5))
                f = max(0.18, min(1.0, p['life'] / 12.0))
                idx = rgb6(round(br * f), round(bg * f), round(bb * f))
                attr = self.pal.pair(idx) or curses.color_pair(p['color'])
            else:
                attr = curses.color_pair(p['color'])
            self.put(y, x, ch, attr)

    def draw_popups(self):
        for pu in self.popups:
            y = int(round(pu['y']))
            x = int(round(pu['x'])) - len(pu['text']) // 2
            attr = curses.color_pair(pu['color']) | curses.A_BOLD
            if pu['life'] < 6:
                attr |= curses.A_DIM
            if 1 <= y < FIELD_H - 1 and 1 <= x < FIELD_W - len(pu['text']) - 1:
                self.put(y, x, pu['text'], attr)

    def draw_background(self):
        stars = [(2, 14), (3, 22), (1, 32), (4, 44), (2, 38), (5, 26), (1, 18)]
        for i, (ystar, xstar) in enumerate(stars):
            phase = (self.frame // 8 + xstar) % 4
            if phase == 0:
                continue
            if self.pal.rich:
                lvl = STAR_LEVELS[(self.frame // 6 + i) % len(STAR_LEVELS)]
                self.put(ystar, xstar, '✦' if phase == 2 else '·',
                         self.pal.pair(lvl))
            else:
                self.put(ystar, xstar, '·', curses.color_pair(6) | curses.A_DIM)

    def draw(self):
        self.draw_border()
        self.draw_background()
        self.draw_lanes()
        self.draw_shadows()
        self.draw_window()
        self.draw_exit_arrow()
        self.draw_telegraph()
        self.draw_braille_trail()
        self.draw_paddle()
        self.draw_balls()
        self.draw_particles()
        self.draw_popups()


def draw_hud(stdscr, oy, ox, game):
    def put(y, x, s, a):
        try:
            stdscr.addstr(y, x, s, a)
        except curses.error:
            pass

    # Top-left: score
    put(oy - 1, ox, f" SCORE {game.score:06d} ",
        curses.color_pair(2) | curses.A_BOLD)

    # Top-center: combo meter (bar toward next multiplier) or wave label
    if game.combo >= 2:
        mult = combo_mult(game.combo)
        cbar = bar(combo_progress(game.combo), 6)
        put(oy - 1, ox + 17, f" x{game.combo} ▕{cbar}▏{mult}x ",
            curses.color_pair(combo_color(game.combo)) | curses.A_BOLD)
    else:
        put(oy - 1, ox + 17, f" WAVE {game.wave} ",
            curses.color_pair(4) | curses.A_BOLD)

    # Top-right: lives
    hearts = '♥ ' * game.lives + '· ' * (INITIAL_LIVES - game.lives)
    lives_str = f" LIVES {hearts}"
    put(oy - 1, ox + FIELD_W - len(lives_str), lives_str,
        curses.color_pair(1) | curses.A_BOLD)

    # Bottom-left: wave progress bar toward next threshold
    wbar = bar(wave_progress(game.score), 14)
    put(oy + FIELD_H, ox + 1, f" WAVE {game.wave} ▕{wbar}▏ ",
        curses.color_pair(4) | curses.A_DIM)

    # Bottom-center: shield charges (each saves one miss)
    if game.shield > 0:
        s = f" SHIELD {'◆' * game.shield} "
        put(oy + FIELD_H, ox + (FIELD_W - len(s)) // 2, s,
            curses.color_pair(4) | curses.A_BOLD)

    # Bottom-right: high score
    hi_str = f" HI {game.high_score:06d} "
    put(oy + FIELD_H, ox + FIELD_W - len(hi_str) - 1, hi_str,
        curses.color_pair(5) | curses.A_DIM)


# 5-row block font (each glyph 4 wide) for the title logo.
BIG_FONT = {
    'A': ["▄██▄", "█  █", "████", "█  █", "█  █"],
    'C': ["▄███", "█   ", "█   ", "█   ", "▀███"],
    'E': ["████", "█   ", "███ ", "█   ", "████"],
    'H': ["█  █", "█  █", "████", "█  █", "█  █"],
    'L': ["█   ", "█   ", "█   ", "█   ", "████"],
    'N': ["█  █", "██ █", "█ ██", "█  █", "█  █"],
    'R': ["███ ", "█  █", "███ ", "█ █ ", "█  █"],
    'T': ["████", " █  ", " █  ", " █  ", " █  "],
    ' ': ["    ", "    ", "    ", "    ", "    "],
}


def render_big(text):
    """Render text into 5 strings using BIG_FONT (1-col gap between glyphs)."""
    return [' '.join(BIG_FONT[c][r] for c in text) for r in range(5)]


def title_screen(stdscr, oy, ox, high_score, audio=None, pal=None, mode_idx=0):
    """Animated title with mode selection. Returns a mode key, or None to quit."""
    if pal is None:
        pal = Palette()
    if audio:
        audio.play_bgm("title", loop=True, volume=0.45)
    cx = ox + FIELD_W // 2
    sel = max(0, min(len(MODES) - 1, mode_idx))
    big = {w: render_big(w) for w in ("LANE", "CATCHER")}

    def put(y, x, s, a):
        try:
            stdscr.addstr(y, x, s, a)
        except curses.error:
            pass

    def center(y, s, a):
        put(y, cx - len(s) // 2, s, a)

    def draw_word(word, top, shift):
        rows = big[word]
        x0 = cx - len(rows[0]) // 2
        for r, row in enumerate(rows):
            for j, glyph in enumerate(row):
                if glyph == ' ':
                    continue
                if pal.rich:
                    idx = RAINBOW[(j + r + shift) % len(RAINBOW)]
                    attr = (pal.pair(idx) or curses.color_pair(4)) | curses.A_BOLD
                else:
                    attr = curses.color_pair(4) | curses.A_BOLD
                put(top + r, x0 + j, glyph, attr)

    def draw_frame():
        edge = curses.color_pair(7) | curses.A_DIM
        for x in range(FIELD_W):
            put(oy, ox + x, '═', edge)
            put(oy + FIELD_H - 1, ox + x, '═', edge)
        for y in range(FIELD_H):
            put(oy + y, ox, '║', edge)
            put(oy + y, ox + FIELD_W - 1, '║', edge)
        put(oy, ox, '╔', edge)
        put(oy, ox + FIELD_W - 1, '╗', edge)
        put(oy + FIELD_H - 1, ox, '╚', edge)
        put(oy + FIELD_H - 1, ox + FIELD_W - 1, '╝', edge)
        chip = " ◆ LANE CATCHER ◆ "
        center(oy, chip, curses.color_pair(4) | curses.A_BOLD)

    # Bouncing-ball demo: spawn(L) -> z1 -> z2 -> z3 -> exit(R), mirrors play.
    padx0 = cx - 13
    centers = [padx0 + 2, padx0 + 13, padx0 + 24]
    path = [padx0 - 6, centers[0], centers[1], centers[2], padx0 + 30]
    pad_row = oy + 18

    def draw_demo(frame):
        pad_attr = curses.color_pair(4) | curses.A_BOLD
        for c in centers:
            put(pad_row, c - 2, '▆▆▆▆▆', pad_attr)
        seg_len = 14
        cyc = frame % (seg_len * 4)
        seg = cyc // seg_len
        f = (cyc % seg_len) / seg_len
        bx = path[seg] + (path[seg + 1] - path[seg]) * f
        by = (pad_row - 1) - 1.0 * (4 * f * (1 - f))
        x, y = int(round(bx)), int(round(by))
        if ox < x < ox + FIELD_W - 1 and oy < y < oy + FIELD_H - 1:
            col = RAINBOW[(frame // 2) % len(RAINBOW)] if pal.rich else None
            attr = (pal.pair(col) if col else 0) or curses.color_pair(3)
            put(y, x, '●', attr | curses.A_BOLD)

    frame = 0
    while True:
        stdscr.erase()
        draw_frame()
        shift = frame // 2
        draw_word("LANE", oy + 2, shift)
        draw_word("CATCHER", oy + 7, shift + 3)

        center(oy + 12, f"★  HIGH SCORE  {high_score:06d}  ★",
               curses.color_pair(2) | curses.A_BOLD)

        # Mode selector
        key, label, desc = MODES[sel]
        blink = (frame // 4) % 2 == 0
        arr = curses.color_pair(4) | (curses.A_BOLD if blink else curses.A_DIM)
        sel_line = f"MODO:  {label}"
        sx = cx - (len(sel_line) + 8) // 2
        put(oy + 14, sx, "◂◂", arr)
        put(oy + 14, sx + 4, "MODO:  ",
            curses.color_pair(6) | curses.A_DIM)
        put(oy + 14, sx + 4 + 7, label,
            curses.color_pair(2) | curses.A_BOLD | curses.A_REVERSE)
        put(oy + 14, sx + 4 + 7 + len(label) + 2, "▸▸", arr)
        center(oy + 15, desc, curses.color_pair(6) | curses.A_DIM)

        draw_demo(frame)

        center(oy + 19, "[←][↓][→]  o  [A][S][D]   mover  ·  cambiar modo",
               curses.color_pair(6))
        center(oy + 20, "[ESPACIO] jugar      [Q] salir",
               curses.color_pair(2) | curses.A_BOLD)

        stdscr.refresh()
        ch = stdscr.getch()
        if ch == ord(' '):
            return MODES[sel][0]
        if ch in (ord('q'), ord('Q'), 27):
            return None
        if ch in (curses.KEY_LEFT, curses.KEY_UP, ord('a'), ord('A'), ord('h')):
            sel = (sel - 1) % len(MODES)
        elif ch in (curses.KEY_RIGHT, curses.KEY_DOWN, ord('d'),
                    ord('D'), ord('l')):
            sel = (sel + 1) % len(MODES)
        frame += 1


def game_over_screen(stdscr, oy, ox, game, new_high, audio=None):
    if audio:
        audio.play_bgm("gameover", loop=False, volume=0.50)
    star = "★ NEW HIGH! ★" if new_high else " "
    msg = [
        "╔══════════════════════════════╗",
        "║                              ║",
        "║      G A M E   O V E R       ║",
        "║                              ║",
        f"║   SCORE       {game.score:06d}         ║",
        f"║   HIGH        {game.high_score:06d}         ║",
        f"║   WAVE        {game.wave:>2}             ║",
        f"║   MAX COMBO   x{game.max_combo:<3}           ║",
        f"║   BOUNCES     {game.bounces_total:<4}          ║",
        f"║   CLEARED     {game.balls_completed:<4}          ║",
        "║                              ║",
        f"║  {star:^28}║",
        "║                              ║",
        "║    SPACE  →  reintentar      ║",
        "║    Q      →  salir           ║",
        "║                              ║",
        "╚══════════════════════════════╝",
    ]
    h, w = stdscr.getmaxyx()
    top = max(0, h // 2 - len(msg) // 2)
    for i, line in enumerate(msg):
        try:
            stdscr.addstr(top + i,
                          max(0, w // 2 - len(line) // 2),
                          line, curses.color_pair(1 if new_high else 5)
                          | curses.A_BOLD)
        except curses.error:
            pass
    stdscr.refresh()
    while True:
        ch = stdscr.getch()
        if ch == ord(' '):
            return True
        if ch in (ord('q'), ord('Q'), 27):
            return False


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_GREEN, -1)
    curses.init_pair(4, curses.COLOR_CYAN, -1)
    curses.init_pair(5, curses.COLOR_MAGENTA, -1)
    curses.init_pair(6, curses.COLOR_WHITE, -1)
    curses.init_pair(7, curses.COLOR_BLUE, -1)


def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(50)
    init_colors()
    pal = Palette()
    mode_idx = 0
    high_score = load_high_score()
    audio = Audio(ASSET_DIR)

    try:
        while True:
            h, w = stdscr.getmaxyx()
            if h < FIELD_H + 3 or w < FIELD_W + 2:
                stdscr.erase()
                try:
                    stdscr.addstr(0, 0,
                                  f"Terminal pequeña. Necesita {FIELD_W+2}x{FIELD_H+3}.")
                    stdscr.addstr(1, 0, "Redimensiona y pulsa una tecla. Q para salir.")
                except curses.error:
                    pass
                stdscr.refresh()
                ch = stdscr.getch()
                if ch in (ord('q'), ord('Q')):
                    return
                time.sleep(0.2)
                continue

            oy = (h - FIELD_H) // 2
            ox = (w - FIELD_W) // 2

            mode = title_screen(stdscr, oy, ox, high_score, audio=audio,
                                pal=pal, mode_idx=mode_idx)
            if mode is None:
                return
            mode_idx = next((i for i, m in enumerate(MODES) if m[0] == mode), 0)

            audio.play_bgm("gameplay", loop=True, volume=0.40)

            game = Game(stdscr, oy, ox, high_score, audio=audio, pal=pal,
                        mode=mode)
            while not game.game_over:
                ch = stdscr.getch()
                if ch == ord('q') or ch == 27:
                    return
                # Recenter the field if the terminal was resized mid-game.
                nh, nw = stdscr.getmaxyx()
                if nh >= FIELD_H + 3 and nw >= FIELD_W + 2:
                    noy, nox = (nh - FIELD_H) // 2, (nw - FIELD_W) // 2
                    if (noy, nox) != (game.oy_base, game.ox_base):
                        game.oy_base = game.oy = noy
                        game.ox_base = game.ox = nox
                game.handle_input(ch)
                game.update()
                stdscr.erase()
                game.draw()
                draw_hud(stdscr, game.oy, game.ox, game)
                stdscr.refresh()

            stdscr.erase()
            game.oy, game.ox = game.oy_base, game.ox_base
            game.draw()
            draw_hud(stdscr, game.oy_base, game.ox_base, game)
            stdscr.refresh()
            audio.stop_bgm()
            time.sleep(0.7)

            new_high = game.score > high_score
            if new_high:
                high_score = game.score
                save_high_score(high_score)
                game.high_score = high_score

            if not game_over_screen(stdscr, oy, ox, game, new_high, audio=audio):
                return
    finally:
        audio.shutdown()


if __name__ == '__main__':
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
