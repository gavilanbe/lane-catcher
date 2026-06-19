"""
SFX para Lane Catcher — 6 efectos de sonido
Cada uno es un MIDI corto (<1s o <2s) con un instrumento SNES específico.

bounce.wav  → rebote exitoso. Celeste (prog 8), nota aguda corta, ascendente
miss.wav    → fallo. Contrabass (prog 43) + descenso cromático rápido
combo.wav   → hito de combo. Glockenspiel (prog 9), arpegio ascendente brillante
gameover.wav→ stinger game over. Brass + nota descendente disonante corta
clear.wav   → bola completa los 3 rebotes. Trumpet (prog 56) + Bells, triada mayor
wave.wav    → subida de oleada. Fanfare corta ascendente con French Horn (prog 60)
"""

from mido import Message, MidiFile, MidiTrack, MetaMessage, bpm2tempo
import os

TPB = 480
OUT_DIR = "/Users/nahuelgavilan/games/term-games/lane-catcher/assets/midi"

def make_sfx(filename, events_by_channel, bpm=120, program_map=None, volume_map=None):
    """
    events_by_channel = {ch: [(start_beat, dur_beat, note, vel), ...]}
    program_map       = {ch: program_number}
    volume_map        = {ch: volume 0-127}
    """
    mid = MidiFile(ticks_per_beat=TPB)
    t0 = MidiTrack()
    mid.tracks.append(t0)
    t0.append(MetaMessage('set_tempo', tempo=bpm2tempo(bpm), time=0))

    for ch, events in events_by_channel.items():
        t = MidiTrack()
        mid.tracks.append(t)
        prog = (program_map or {}).get(ch, 0)
        vol  = (volume_map or {}).get(ch, 100)
        t.append(Message('program_change', channel=ch, program=prog, time=0))
        t.append(Message('control_change', channel=ch, control=7, value=vol, time=0))

        raw = []
        def beat(n): return int(TPB * n)
        for sb, db, note, vel in events:
            raw.append((beat(sb),      'on',  note, vel))
            raw.append((beat(sb + db), 'off', note, 0))
        raw.sort(key=lambda x: (x[0], 0 if x[1]=='off' else 1))
        cur = 0
        for tick, kind, note, vel in raw:
            dt = tick - cur
            if kind == 'on':
                t.append(Message('note_on',  channel=ch, note=note, velocity=vel, time=dt))
            else:
                t.append(Message('note_off', channel=ch, note=note, velocity=0,   time=dt))
            cur = tick

    path = os.path.join(OUT_DIR, filename)
    mid.save(path)
    print(f"Saved: {path}  duration~{mid.length:.2f}s")

# ── bounce.wav ────────────────────────────────────────────────────────────────
# Celeste (8): dos notas cortas, E5→A5 (intervalo de 4ª, limpio y claro)
# Vibraphone (11) añade brillo
make_sfx("bounce.mid",
    {
        0: [(0, 0.15, 76, 100), (0.2, 0.15, 81, 90)],   # E5→A5 celeste
        1: [(0, 0.15, 76, 80),  (0.2, 0.15, 81, 70)],   # igual vibraphone
    },
    bpm=200,
    program_map={0: 8, 1: 11},
    volume_map ={0: 110, 1: 90},
)

# ── miss.wav ─────────────────────────────────────────────────────────────────
# Contrabass (43) descendente rápido + Synth Bass (38) apoyo grave
# G3→E3→D3→C3 cromático, sensación de caída
make_sfx("miss.mid",
    {
        0: [
            (0,    0.15, 55, 90),  # G3
            (0.15, 0.15, 53, 85),  # F3
            (0.3,  0.15, 50, 80),  # D3
            (0.45, 0.4,  45, 75),  # A2 — golpe final
        ],
        1: [
            (0,    0.6, 45, 70),   # A2 grave largo que resuena
        ],
    },
    bpm=200,
    program_map={0: 43, 1: 38},
    volume_map ={0: 110, 1: 90},
)

# ── combo.wav ─────────────────────────────────────────────────────────────────
# Glockenspiel (9): arpegio ascendente C5-E5-G5-C6, brillante y celebratorio
# Tubular Bells (14) refuerza el último
make_sfx("combo.mid",
    {
        0: [
            (0,    0.18, 72, 90),  # C5
            (0.2,  0.18, 76, 92),  # E5
            (0.4,  0.18, 79, 95),  # G5
            (0.6,  0.35, 84, 100), # C6 — brillante
        ],
        1: [
            (0.6,  0.5, 84, 85),   # C6 Tubular Bells
        ],
    },
    bpm=200,
    program_map={0: 9, 1: 14},
    volume_map ={0: 115, 1: 95},
)

# ── gameover.wav (stinger) ────────────────────────────────────────────────────
# Brass Section (61): acorde Am descendente + nota disonante final
# Efecto de "jingle dramático": A4-E4-A3 staccato + silencio + C#3 grave
make_sfx("gameover_sfx.mid",
    {
        0: [
            (0,    0.2, 69, 100),  # A4 brass
            (0.25, 0.2, 64, 90),   # E4
            (0.5,  0.4, 57, 85),   # A3
            (1.0,  0.6, 49, 80),   # C#3 — amargo, final semitonos
        ],
        1: [
            (0,    0.6, 45, 75),   # A2 bass refuerza
        ],
    },
    bpm=150,
    program_map={0: 61, 1: 43},
    volume_map ={0: 115, 1: 90},
)

# ── clear.wav ────────────────────────────────────────────────────────────────
# Trumpet (56) + Glockenspiel: triada de Do mayor ascendente, triunfal breve
# C5-E5-G5, corto pero satisfactorio
make_sfx("clear.mid",
    {
        0: [
            (0,    0.2,  72, 95),  # C5 trumpet
            (0.25, 0.2,  76, 98),  # E5
            (0.5,  0.45, 79, 100), # G5
        ],
        1: [
            (0,    0.2,  84, 80),  # C6 glock octava arriba
            (0.25, 0.2,  88, 82),  # E6
            (0.5,  0.5,  91, 85),  # G6
        ],
    },
    bpm=200,
    program_map={0: 56, 1: 9},
    volume_map ={0: 112, 1: 90},
)

# ── wave.wav ─────────────────────────────────────────────────────────────────
# French Horn (60) + Synth Brass (62): fanfare ascendente F4→A4→C5→F5
# Sube de oleada — energético, seguro, motivador
make_sfx("wave.mid",
    {
        0: [
            (0,    0.25, 65, 90),  # F4 french horn
            (0.3,  0.25, 69, 92),  # A4
            (0.6,  0.25, 72, 95),  # C5
            (0.9,  0.55, 77, 100), # F5 final largo
        ],
        1: [
            (0.6,  0.25, 72, 80),  # C5 synth brass
            (0.9,  0.7,  77, 85),  # F5
        ],
    },
    bpm=200,
    program_map={0: 60, 1: 62},
    volume_map ={0: 112, 1: 90},
)

print("\\nTodos los SFX MIDI generados.")
