"""
gameplay.mid — Música de fondo durante el juego Lane Catcher
Feel: drive y tensión, tipo "Wind Scene" / "Secret of the Forest" con urgencia
Tonalidad: Re menor (Dm) con inflexión a Fa mayor y Sib mayor
Tempo: 120 BPM — pulsación más activa que el título
Compás: 4/4

Loop LIMPIO: el final resuelve de vuelta a Dm idéntico al inicio.
Estructura: A(8) → B(8) → A(8) → C(8) → A(8) = 40 compases ~80s
Instrumentación:
  - ch0 Rhodes piano (ostinato/arp)
  - ch1 Strings (melodía principal)
  - ch2 Flute (arabescos/fills)
  - ch3 Electric Bass (groove sincopado)
  - ch9 Drums (hihat + caja sutil)
"""

from mido import Message, MidiFile, MidiTrack, MetaMessage, bpm2tempo

TPB = 480
BPM = 120
TEMPO = bpm2tempo(BPM)
OUT = "/Users/nahuelgavilan/games/term-games/lane-catcher/assets/midi/gameplay.mid"

mid = MidiFile(ticks_per_beat=TPB)

def beat(n): return int(TPB * n)

def make_track(name, channel, program, volume=100):
    t = MidiTrack()
    mid.tracks.append(t)
    t.append(MetaMessage('track_name', name=name, time=0))
    t.append(Message('program_change', channel=channel, program=program, time=0))
    t.append(Message('control_change', channel=channel, control=7, value=volume, time=0))
    return t

def schedule(track, channel, events):
    raw = []
    for sb, db, note, vel in events:
        raw.append((beat(sb), 'on',  note, vel))
        raw.append((beat(sb + db), 'off', note, 0))
    raw.sort(key=lambda x: (x[0], 0 if x[1]=='off' else 1))
    cur = 0
    for tick, kind, note, vel in raw:
        dt = tick - cur
        if kind == 'on':
            track.append(Message('note_on',  channel=channel, note=note, velocity=vel, time=dt))
        else:
            track.append(Message('note_off', channel=channel, note=note, velocity=0,   time=dt))
        cur = tick

# ── tempo ────────────────────────────────────────────────────────────────────
t0 = MidiTrack()
mid.tracks.append(t0)
t0.append(MetaMessage('set_tempo', tempo=TEMPO, time=0))
t0.append(MetaMessage('time_signature', numerator=4, denominator=4, time=0))

# ── tracks ────────────────────────────────────────────────────────────────────
t_rhodes  = make_track("Rhodes",   0, 4,  85)
t_strings = make_track("Strings",  1, 48, 100)
t_flute   = make_track("Flute",    2, 73, 88)
t_bass    = make_track("Bass",     3, 33, 110)
t_drums   = make_track("Drums",    9, 0,  80)

# ── Progresiones armónicas ────────────────────────────────────────────────────
# Dm = 50,53,57  (D3 F3 A3)
# Am = 57,60,64  (A3 C4 E4)
# Bb = 58,62,65  (Bb3 D4 F4)
# C  = 60,64,67  (C4 E4 G4)
# Gm = 55,58,62  (G3 Bb3 D4)
# A  = 57,61,64  (A3 C#4 E4)  — dominante de Dm

chords_A = [
    (50,53,57),  # Dm
    (57,60,64),  # Am
    (58,62,65),  # Bb
    (60,64,67),  # C
    (50,53,57),  # Dm
    (55,58,62),  # Gm
    (58,62,65),  # Bb
    (57,61,64),  # A  — dominante, tensión → vuelve Dm
]

chords_B = [
    (58,62,65),  # Bb
    (60,64,67),  # C
    (58,62,65),  # Bb
    (57,60,64),  # Am
    (55,58,62),  # Gm
    (57,60,64),  # Am
    (58,62,65),  # Bb
    (57,61,64),  # A  → Dm
]

chords_C = [
    (50,53,57),  # Dm
    (50,53,57),  # Dm
    (55,58,62),  # Gm
    (55,58,62),  # Gm
    (58,62,65),  # Bb
    (57,61,64),  # A
    (50,53,57),  # Dm
    (57,61,64),  # A  → loop
]

# ── ostinato Rhodes — semicorcheas sincopadas ─────────────────────────────────
def ostinato_bar(root, t3, t5, vel=60):
    """Pattern tipo "Wind Scene": 8 ataques, énfasis en tiempos 1 y 3"""
    r12 = root + 12
    notes = [
        (0,    0.45, root, vel+8),
        (0.5,  0.45, t3,   vel-5),
        (1,    0.45, t5,   vel+5),
        (1.5,  0.45, r12,  vel-5),
        (2,    0.45, root, vel+8),
        (2.5,  0.45, t3,   vel-5),
        (3,    0.45, t5,   vel+5),
        (3.5,  0.45, r12,  vel-5),
    ]
    return notes

def bass_bar(root, syncopated=True, vel=80):
    if syncopated:
        return [
            (0,    0.9, root-12, vel),
            (0.75, 0.9, root-12, vel-15),
            (2,    0.9, root-12, vel-8),
            (3,    0.9, root-12, vel-18),
        ]
    else:
        return [
            (0, 0.9, root-12, vel),
            (2, 0.9, root-12, vel-10),
        ]

# ── helper para batería sutil ────────────────────────────────────────────────
# GM drums: 36=kick, 38=snare, 42=hihat cerrado, 46=hihat abierto
def drums_bar_light(bar_offset, vel_hh=45, vel_kick=65, vel_snare=55):
    """Hihat en cada 8th + kick en 1 + snare en 2 y 4"""
    evts = []
    for i in range(8):
        evts.append((bar_offset + i*0.5, 0.1, 42, vel_hh))
    evts.append((bar_offset + 0,   0.1, 36, vel_kick))
    evts.append((bar_offset + 2,   0.1, 36, vel_kick-10))
    evts.append((bar_offset + 1,   0.1, 38, vel_snare))
    evts.append((bar_offset + 3,   0.1, 38, vel_snare-5))
    return evts

# ── melodía sección A ─────────────────────────────────────────────────────────
# D menor, motivo de 2 compases que se repite variado
# Fraseo: D5(74) C5(72) A4(69) F4(65)… parecido a "Wind Scene" pero original
melody_A_raw = [
    # frase 1 (c1-c2)
    (0,   0.9, 74, 85),   # D5
    (1,   0.9, 72, 78),   # C5
    (2,   1.8, 69, 82),   # A4
    (4,   0.9, 65, 80),   # F4
    (5,   0.9, 67, 75),   # G4
    (6,   0.9, 65, 70),   # F4
    (7,   0.9, 62, 65),   # D4
    # frase 2 (c3-c4)
    (8,   0.9, 72, 85),   # C5
    (9,   0.9, 71, 78),   # B4
    (10,  1.8, 67, 82),   # G4
    (12,  0.9, 69, 80),   # A4
    (13,  0.9, 65, 75),   # F4
    (14,  1.8, 64, 78),   # E4
    # frase 3 (c5-c6) — una 4ª más arriba
    (16,  0.9, 77, 85),   # F5
    (17,  0.9, 76, 78),   # E5
    (18,  1.8, 74, 82),   # D5
    (20,  0.9, 72, 80),   # C5
    (21,  0.9, 69, 75),   # A4
    (22,  1.8, 67, 78),   # G4
    # frase 4 (c7-c8) — resolución Bb → A → Dm
    (24,  0.9, 69, 82),   # A4
    (25,  0.9, 68, 78),   # Ab4
    (26,  1.8, 65, 85),   # F4
    (28,  0.9, 61, 80),   # C#4 → tensión A dom
    (29,  0.9, 64, 75),   # E4
    (30,  0.9, 62, 82),   # D4
    (31,  0.9, 62, 75),   # D4 pick-up loop
]

# melodía sección B — contraste con Bb como tónica temporal
melody_B_raw = [
    (0,   0.9, 70, 82),   # Bb4
    (1,   0.9, 72, 78),   # C5
    (2,   1.8, 74, 85),   # D5
    (4,   0.9, 72, 78),   # C5
    (5,   0.9, 70, 72),   # Bb4
    (6,   1.8, 67, 78),   # G4
    (8,   0.9, 69, 80),   # A4
    (9,   0.9, 65, 75),   # F4
    (10,  1.8, 67, 82),   # G4
    (12,  1.8, 69, 85),   # A4
    (14,  0.9, 72, 78),   # C5
    (15,  0.9, 71, 70),   # B4
    (16,  0.9, 70, 82),   # Bb4
    (17,  0.9, 67, 78),   # G4
    (18,  1.8, 65, 80),   # F4
    (20,  0.9, 64, 75),   # E4
    (21,  0.9, 62, 70),   # D4
    (22,  1.8, 64, 78),   # E4
    (24,  0.9, 68, 88),   # Ab4 — C# modal
    (25,  0.9, 69, 82),   # A4
    (26,  0.9, 71, 78),   # B4
    (27,  0.9, 69, 72),   # A4
    (28,  1.8, 65, 85),   # F4
    (30,  0.9, 64, 78),   # E4
    (31,  0.9, 62, 72),   # D4
]

# melodía sección C — clímax, más alta de registro
melody_C_raw = [
    (0,   0.9, 74, 90),   # D5
    (1,   0.9, 77, 88),   # F5
    (2,   1.8, 79, 92),   # G5
    (4,   0.9, 77, 85),   # F5
    (5,   0.9, 74, 80),   # D5
    (6,   1.8, 72, 82),   # C5
    (8,   0.9, 70, 85),   # Bb4
    (9,   0.9, 72, 80),   # C5
    (10,  1.8, 74, 88),   # D5
    (12,  0.9, 79, 90),   # G5 — pico
    (13,  0.9, 77, 85),   # F5
    (14,  1.8, 74, 82),   # D5
    (16,  0.9, 77, 88),   # F5
    (17,  0.9, 76, 82),   # E5
    (18,  0.9, 74, 78),   # D5
    (19,  0.9, 72, 72),   # C5
    (20,  1.8, 70, 80),   # Bb4
    (22,  0.9, 69, 75),   # A4
    (23,  0.9, 67, 70),   # G4
    (24,  0.9, 61, 85),   # C#4 — tensión dominante A
    (25,  0.9, 64, 82),   # E4
    (26,  0.9, 69, 88),   # A4
    (27,  0.9, 71, 82),   # B4
    (28,  1.8, 69, 85),   # A4
    (30,  0.9, 64, 78),   # E4
    (31,  0.9, 62, 72),   # D4 → loop a A
]

# ── arabescos de flauta (contracanto) para secciones A y C ────────────────────
flute_A_raw = [
    (0.5, 0.4, 81, 70),   # A5
    (1,   0.9, 79, 65),   # G5
    (2.5, 0.4, 77, 68),   # F5
    (4,   0.9, 76, 72),   # E5
    (5.5, 0.4, 74, 65),   # D5
    (8,   0.9, 77, 70),   # F5
    (9.5, 0.4, 76, 65),   # E5
    (12,  0.9, 74, 72),   # D5
    (16,  0.9, 81, 75),   # A5
    (17.5,0.4, 79, 68),   # G5
    (20,  0.9, 77, 72),   # F5
    (24,  0.9, 74, 70),   # D5
    (26,  0.9, 72, 65),   # C5
    (28,  0.9, 69, 68),   # A4
    (30,  0.4, 64, 60),   # E4
]

# ── Construir el MIDI completo: A B A C A ─────────────────────────────────────
total_events_rhodes  = []
total_events_bass    = []
total_events_strings = []
total_events_flute   = []
total_events_drums   = []

section_order = [
    ('A', chords_A,  melody_A_raw, flute_A_raw),
    ('B', chords_B,  melody_B_raw, None),
    ('A', chords_A,  melody_A_raw, flute_A_raw),
    ('C', chords_C,  melody_C_raw, flute_A_raw),
    ('A', chords_A,  melody_A_raw, flute_A_raw),
]

bar_cursor = 0
for sec_name, chords, melody, flute in section_order:
    sec_start = bar_cursor * 4  # en beats

    # Rhodes ostinato
    for i, chord in enumerate(chords):
        r, t3, t5 = chord
        bar_start = sec_start + i * 4
        ost = ostinato_bar(r, t3, t5)
        total_events_rhodes += [(bar_start+s, d, n, v) for s,d,n,v in ost]

    # Bass
    for i, chord in enumerate(chords):
        r = chord[0]
        bar_start = sec_start + i * 4
        bb = bass_bar(r, syncopated=(i % 2 == 0))
        total_events_bass += [(bar_start+s, d, n, v) for s,d,n,v in bb]

    # Strings melodía
    total_events_strings += [(sec_start+s, d, n, v) for s,d,n,v in melody]

    # Flauta (si hay)
    if flute:
        total_events_flute += [(sec_start+s, d, n, v) for s,d,n,v in flute]

    # Drums
    for i in range(8):
        evts = drums_bar_light(sec_start + i*4, vel_hh=40, vel_kick=62, vel_snare=52)
        total_events_drums += evts

    bar_cursor += 8

schedule(t_rhodes,  0, total_events_rhodes)
schedule(t_bass,    3, total_events_bass)
schedule(t_strings, 1, total_events_strings)
schedule(t_flute,   2, total_events_flute)
schedule(t_drums,   9, total_events_drums)

mid.save(OUT)
print(f"Saved: {OUT}  duration~{mid.length:.1f}s")
