"""
gameover.mid — Música de game over Lane Catcher
Feel: triste-amargo, tipo "Schala's Theme" pero versión amarga/derrotada
Tonalidad: La menor (Am) → sin resolución final
Tempo: 60 BPM (lento, solemne)
Duración: ~20 segundos (5 compases)
Instrumentación: piano (Rhodes), cuerdas, flauta que desvanece
"""

from mido import Message, MidiFile, MidiTrack, MetaMessage, bpm2tempo

TPB = 480
BPM = 60
TEMPO = bpm2tempo(BPM)
OUT = "/Users/nahuelgavilan/games/term-games/lane-catcher/assets/midi/gameover.mid"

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

t0 = MidiTrack()
mid.tracks.append(t0)
t0.append(MetaMessage('set_tempo', tempo=TEMPO, time=0))
t0.append(MetaMessage('time_signature', numerator=4, denominator=4, time=0))

t_piano   = make_track("Piano",   0, 4,  85)
t_strings = make_track("Strings", 1, 48, 90)
t_flute   = make_track("Flute",   2, 73, 78)

# Progresión descendente: Am → G → F → E7 (sin resolver a Am)
# El final queda en E7 — disonancia sin cierre, sensación de derrota

piano_events = [
    # c1: Am — arpegios descendentes
    (0,   0.8, 69, 72),  # A4
    (1,   0.8, 65, 68),  # F4
    (2,   0.8, 64, 65),  # E4
    (3,   0.8, 60, 60),  # C4
    # c2: G — descenso continuo
    (4,   0.8, 67, 70),  # G4
    (5,   0.8, 64, 65),  # E4
    (6,   0.8, 62, 62),  # D4
    (7,   0.8, 59, 58),  # B3
    # c3: F — se hunde
    (8,   0.8, 65, 68),  # F4
    (9,   0.8, 60, 62),  # C4
    (10,  0.8, 57, 58),  # A3
    (11,  0.8, 53, 52),  # F3
    # c4: E7 — dominante sin resolver
    (12,  1.8, 64, 72),  # E4
    (14,  1.8, 68, 68),  # G#4
    # c5: silencio con nota residual
    (16,  3.5, 52, 55),  # E3 — nota final baja, no resuelve
]

strings_events = [
    (0,   3.8, 64, 70),   # E4 largo
    (4,   3.8, 62, 65),   # D4
    (8,   3.8, 60, 62),   # C4
    (12,  3.8, 59, 60),   # B3
    (16,  4.0, 52, 50),   # E3 — muy bajo, oscuro
]

flute_events = [
    (0,   1.8, 69, 65),   # A4
    (2,   1.8, 67, 58),   # G4
    (4,   1.8, 65, 62),   # F4
    (6,   1.8, 64, 55),   # E4
    (8,   1.8, 60, 52),   # C4 — baja rápido
    (10,  3.8, 57, 45),   # A3 — muy suave, se apaga
    # silencio en c4-c5 — la flauta se rinde
]

schedule(t_piano,   0, piano_events)
schedule(t_strings, 1, strings_events)
schedule(t_flute,   2, flute_events)

mid.save(OUT)
print(f"Saved: {OUT}  duration~{mid.length:.1f}s")
