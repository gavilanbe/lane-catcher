"""
title.mid — Pantalla de título Lane Catcher
Feel: épico-melancólico tipo Chrono Trigger main theme
Tonalidad: La menor (Am) con préstamo modal
Tempo: 88 BPM  — compás 4/4
Estructura: Intro(4) → A(8) → B(8) → A'(8) → Coda(4) = 32 compases → ~87s
Instrumentación: Rhodes piano (arpegio), Strings (melodía), Flute (contracanto), Bass
"""

from mido import Message, MidiFile, MidiTrack, MetaMessage, bpm2tempo

TPB = 480
BPM = 88
TEMPO = bpm2tempo(BPM)
OUT = "/Users/nahuelgavilan/games/term-games/lane-catcher/assets/midi/title.mid"

mid = MidiFile(ticks_per_beat=TPB)

def ticks(beats): return int(TPB * beats)

def make_track(name, channel, program, volume=100):
    t = MidiTrack()
    mid.tracks.append(t)
    t.append(MetaMessage('track_name', name=name, time=0))
    t.append(Message('program_change', channel=channel, program=program, time=0))
    t.append(Message('control_change', channel=channel, control=7, value=volume, time=0))
    return t

def schedule_abs(track, channel, events):
    """events = [(abs_beat, dur_beat, note, vel)]"""
    raw = []
    for sb, db, note, vel in events:
        raw.append((ticks(sb),        'on',  note, vel))
        raw.append((ticks(sb + db),   'off', note, 0))
    raw.sort(key=lambda x: (x[0], 0 if x[1]=='off' else 1))
    cur = 0
    for tick, kind, note, vel in raw:
        dt = tick - cur
        if kind == 'on':
            track.append(Message('note_on',  channel=channel, note=note, velocity=vel, time=dt))
        else:
            track.append(Message('note_off', channel=channel, note=note, velocity=0,   time=dt))
        cur = tick

# ── tempo ─────────────────────────────────────────────────────────────────────
t0 = MidiTrack()
mid.tracks.append(t0)
t0.append(MetaMessage('set_tempo', tempo=TEMPO, time=0))
t0.append(MetaMessage('time_signature', numerator=4, denominator=4, time=0))

# ── tracks ────────────────────────────────────────────────────────────────────
t_rhodes  = make_track("Rhodes",  0, 4,  85)
t_strings = make_track("Strings", 1, 48, 100)
t_flute   = make_track("Flute",   2, 73, 90)
t_bass    = make_track("Bass",    3, 33, 110)
t_oboe    = make_track("Oboe",    4, 68, 88)

# ── acordes ───────────────────────────────────────────────────────────────────
# Am F C G  /  Am Em F G  (8 compases sección A)
chords_A = [
    (57,60,64),  # Am: A3 C4 E4
    (53,57,60),  # F:  F3 A3 C4
    (60,64,67),  # C:  C4 E4 G4
    (55,59,62),  # G:  G3 B3 D4
    (57,60,64),  # Am
    (52,55,59),  # Em: E3 G3 B3
    (53,57,60),  # F
    (55,59,62),  # G
]
# Dm G Am E  /  Dm G Bb A  (8 compases sección B)
chords_B = [
    (50,53,57),  # Dm
    (55,59,62),  # G
    (57,60,64),  # Am
    (52,56,59),  # E:  E3 G#3 B3
    (50,53,57),  # Dm
    (55,59,62),  # G
    (58,62,65),  # Bb
    (57,61,64),  # A
]

def arp4(chord, base_beat, vel=62):
    r, t3, t5 = chord
    return [
        (base_beat+0, 0.9, r,    vel),
        (base_beat+1, 0.9, t3,   vel-5),
        (base_beat+2, 0.9, t5,   vel-3),
        (base_beat+3, 0.9, r+12, vel-7),
    ]

def arp8(chord, base_beat, vel=58):
    """8 semicorcheas más nerviosas"""
    r, t3, t5 = chord
    ns = [r, t3, t5, r+12, t5, t3, r+12, t5+12]
    return [(base_beat + i*0.5, 0.45, n, vel) for i, n in enumerate(ns)]

def bass4(chord, base_beat, vel=75):
    r = chord[0]
    return [
        (base_beat+0, 0.9, r-12,   vel),
        (base_beat+1, 0.9, r-12+5, vel-15),
        (base_beat+2, 0.9, r-12+7, vel-8),
        (base_beat+3, 0.9, r-12,   vel-18),
    ]

# ── Sección INTRO: beats 0..15 (4 compases) ──────────────────────────────────
ev_rhodes  = []
ev_strings = []
ev_flute   = []
ev_bass    = []
ev_oboe    = []

for i in range(4):
    chord = chords_A[i]
    b = i * 4
    ev_rhodes  += arp4(chord, b, vel=52)
    ev_bass    += [(b+0, 1.8, chord[0]-12, 65), (b+2, 1.8, chord[0]-12+7, 50)]

# ── Sección A: beats 16..47 (8 compases) ─────────────────────────────────────
A_START = 16
melody_A = [
    # motivo 1: Am→F
    (A_START+0,  1.8, 69, 85),
    (A_START+2,  0.9, 67, 78),
    (A_START+3,  0.9, 64, 72),
    (A_START+4,  1.8, 65, 82),
    (A_START+6,  0.9, 67, 75),
    (A_START+7,  0.9, 65, 68),
    # motivo 2: C→G
    (A_START+8,  1.8, 72, 85),
    (A_START+10, 0.9, 71, 78),
    (A_START+11, 0.9, 69, 72),
    (A_START+12, 1.8, 67, 82),
    (A_START+14, 0.9, 69, 75),
    (A_START+15, 0.9, 67, 68),
    # motivo 3: Am→Em — sube registro
    (A_START+16, 1.8, 72, 85),
    (A_START+18, 0.9, 71, 78),
    (A_START+19, 0.9, 69, 72),
    (A_START+20, 1.8, 76, 90),
    (A_START+22, 0.9, 74, 82),
    (A_START+23, 0.9, 72, 75),
    # motivo 4: F→G
    (A_START+24, 1.8, 69, 82),
    (A_START+26, 0.9, 67, 75),
    (A_START+27, 0.9, 65, 70),
    (A_START+28, 1.8, 64, 80),
    (A_START+30, 0.9, 62, 72),
    (A_START+31, 0.9, 64, 65),
]
ev_strings += melody_A

for i in range(8):
    chord = chords_A[i]
    b = A_START + i*4
    ev_rhodes  += arp4(chord, b, vel=60)
    ev_bass    += bass4(chord, b, vel=78)

# ── Sección B: beats 48..79 (8 compases) ─────────────────────────────────────
B_START = 48
melody_B_flute = [
    (B_START+0,  0.9, 69, 80),
    (B_START+1,  0.9, 71, 85),
    (B_START+2,  1.8, 72, 90),
    (B_START+4,  0.9, 74, 85),
    (B_START+5,  0.9, 72, 80),
    (B_START+6,  0.9, 71, 75),
    (B_START+7,  0.9, 69, 70),
    (B_START+8,  1.8, 76, 92),
    (B_START+10, 0.9, 74, 85),
    (B_START+11, 0.9, 72, 78),
    (B_START+12, 1.8, 71, 82),
    (B_START+14, 0.9, 69, 75),
    (B_START+15, 0.9, 71, 68),
    (B_START+16, 0.9, 69, 80),
    (B_START+17, 0.9, 67, 75),
    (B_START+18, 1.8, 65, 82),
    (B_START+20, 0.9, 64, 78),
    (B_START+21, 0.9, 62, 72),
    (B_START+22, 1.8, 64, 76),
    (B_START+24, 1.8, 64, 85),
    (B_START+26, 0.9, 68, 88),
    (B_START+27, 0.9, 71, 82),
    (B_START+28, 1.8, 76, 90),
    (B_START+30, 0.9, 74, 82),
    (B_START+31, 0.9, 72, 75),
]
ev_flute += melody_B_flute

melody_B_strings = [
    (B_START+0,  3.8, 64, 65),
    (B_START+4,  3.8, 62, 65),
    (B_START+8,  3.8, 64, 68),
    (B_START+12, 3.8, 60, 65),
    (B_START+16, 3.8, 57, 65),
    (B_START+20, 3.8, 55, 65),
    (B_START+24, 3.8, 52, 68),
    (B_START+28, 3.8, 55, 65),
]
ev_strings += melody_B_strings

for i in range(8):
    chord = chords_B[i]
    b = B_START + i*4
    ev_rhodes  += arp8(chord, b, vel=55)
    ev_bass    += bass4(chord, b, vel=82)

# ── Sección A': beats 80..111 ─────────────────────────────────────────────────
A2_START = 80
melody_A2 = [(e[0]+A2_START-A_START, e[1], e[2], e[3]) for e in melody_A]
ev_strings += melody_A2

# Oboe dobla 2ª mitad (c5-c8 = beats 16-31 de la sección → A2_START+16..)
for e in melody_A2:
    rel = e[0] - A2_START
    if rel >= 16:
        ev_oboe.append((e[0], e[1], e[2]+12, max(0, e[3]-12)))

for i in range(8):
    chord = chords_A[i]
    b = A2_START + i*4
    ev_rhodes  += arp4(chord, b, vel=65)
    ev_bass    += bass4(chord, b, vel=80)

# ── Coda: beats 112..127 (4 compases) ────────────────────────────────────────
CODA_START = 112
ev_strings += [(CODA_START+0, 7.8, 69, 75)]   # A4 largo
ev_oboe    += [(CODA_START+0, 3.8, 76, 70), (CODA_START+4, 3.8, 72, 58)]
ev_bass    += [
    (CODA_START+0, 1.8, 45, 75),
    (CODA_START+2, 1.8, 52, 60),
    (CODA_START+4, 1.8, 45, 65),
    (CODA_START+6, 1.5, 52, 50),
]
for i in range(2):
    chord = chords_A[0]
    b = CODA_START + i*4
    ev_rhodes  += arp4(chord, b, vel=50-i*10)

schedule_abs(t_rhodes,  0, ev_rhodes)
schedule_abs(t_strings, 1, ev_strings)
schedule_abs(t_flute,   2, ev_flute)
schedule_abs(t_bass,    3, ev_bass)
schedule_abs(t_oboe,    4, ev_oboe)

mid.save(OUT)
print(f"Saved: {OUT}  duration~{mid.length:.1f}s")
