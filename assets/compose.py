#!/usr/bin/env python3
"""
Lane Catcher — original BSO and SFX.

Composed from scratch, dedicated to this game. Multi-track MIDI with
voice leading, extensions, humanization, and SNES soundfont rendering.

Run:  python3 compose.py
Outputs:
  midi/{title,gameplay,gameover,wave}.mid
  bgm/{title,gameplay,gameover,wave}.wav
  sfx/{bounce,miss,combo,clear,gameover_stinger,wave_up}.wav
"""
import os
import random
import subprocess
from pathlib import Path

from mido import MidiFile, MidiTrack, Message, MetaMessage, bpm2tempo

# Reproducible humanization
random.seed(20260526)

# ---------------------------------------------------------------------------
# Paths / config
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent
SF2 = Path.home() / "eva-intro" / "snes.sf2"
TPQ = 480  # ticks per quarter

(ROOT / "midi").mkdir(exist_ok=True)
(ROOT / "bgm").mkdir(exist_ok=True)
(ROOT / "sfx").mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Pitch helpers
# ---------------------------------------------------------------------------
PITCH = {'C':0,'C#':1,'Db':1,'D':2,'D#':3,'Eb':3,'E':4,'F':5,
         'F#':6,'Gb':6,'G':7,'G#':8,'Ab':8,'A':9,'A#':10,'Bb':10,'B':11}


def n(name):
    """'C4' / 'F#5' / 'Bb3' → MIDI number (C4 = 60)."""
    if name[-1].isdigit() and name[-2:-1].isdigit():
        oct_, pitch = int(name[-2:]), name[:-2]
    else:
        oct_, pitch = int(name[-1]), name[:-1]
    return PITCH[pitch] + (oct_ + 1) * 12


def ns(*names):
    return [n(x) for x in names]


# ---------------------------------------------------------------------------
# Sequencer
# ---------------------------------------------------------------------------
class Seq:
    """One MIDI track. Add notes by beat; converts to MidiTrack at render."""

    def __init__(self, name, channel, program, vel_jitter=6, time_jitter=3):
        self.name = name
        self.channel = channel
        self.program = program
        self.vel_jitter = vel_jitter
        self.time_jitter = time_jitter
        self.events = []   # (tick, kind, pitch, vel)
        self.bends = []    # (tick, value)
        self.ccs = []      # (tick, controller, value)

    def note(self, pitch, beat, dur, vel=80, detache=0.0):
        """One note at `beat` lasting `dur` beats."""
        s = int(beat * TPQ) + random.randint(-self.time_jitter, self.time_jitter)
        e_raw = (beat + dur) * TPQ
        e = int(e_raw - detache * TPQ) - random.randint(0, 4)
        v = max(1, min(127, vel + random.randint(-self.vel_jitter, self.vel_jitter)))
        self.events.append((max(0, s), 'on', pitch, v))
        self.events.append((max(s + 1, e), 'off', pitch, 0))

    def chord(self, pitches, beat, dur, vel=70, arpeggio_ticks=0, detache=0.0):
        """Chord: optional small arpeggio (subtle 'roll')."""
        for i, p in enumerate(pitches):
            offset = (i * arpeggio_ticks) / TPQ
            self.note(p, beat + offset, dur - offset, vel, detache)

    def cc(self, controller, value, beat):
        self.ccs.append((int(beat * TPQ), controller, value))

    def pitch_bend(self, value, beat):
        self.bends.append((int(beat * TPQ), value))

    def to_track(self):
        t = MidiTrack()
        t.append(MetaMessage('track_name', name=self.name, time=0))
        t.append(Message('program_change', channel=self.channel,
                         program=self.program, time=0))
        merged = []
        for tick, kind, pitch, vel in self.events:
            order = 0 if kind == 'off' else 2
            merged.append((tick, order, ('note', kind, pitch, vel)))
        for tick, ctrl, val in self.ccs:
            merged.append((tick, 1, ('cc', ctrl, val)))
        for tick, val in self.bends:
            merged.append((tick, 1, ('bend', val)))
        merged.sort(key=lambda x: (x[0], x[1]))
        last = 0
        for tick, _, payload in merged:
            d = max(0, tick - last)
            last = tick
            kind = payload[0]
            if kind == 'note':
                _, on_off, pitch, vel = payload
                mtype = 'note_on' if on_off == 'on' else 'note_off'
                t.append(Message(mtype, channel=self.channel, note=pitch,
                                 velocity=vel, time=d))
            elif kind == 'cc':
                _, ctrl, val = payload
                t.append(Message('control_change', channel=self.channel,
                                 control=ctrl, value=val, time=d))
            elif kind == 'bend':
                _, val = payload
                t.append(Message('pitchwheel', channel=self.channel,
                                 pitch=val, time=d))
        return t


def build_midi(tempo_bpm, time_sig, seqs, length_beats):
    mid = MidiFile(type=1, ticks_per_beat=TPQ)
    meta = MidiTrack()
    num, den = time_sig
    meta.append(MetaMessage('time_signature', numerator=num, denominator=den,
                            clocks_per_click=24, notated_32nd_notes_per_beat=8,
                            time=0))
    meta.append(MetaMessage('set_tempo', tempo=bpm2tempo(tempo_bpm), time=0))
    meta.append(MetaMessage('end_of_track', time=int(length_beats * TPQ)))
    mid.tracks.append(meta)
    for s in seqs:
        mid.tracks.append(s.to_track())
    return mid


# ---------------------------------------------------------------------------
# Drum helpers (channel 9)
# ---------------------------------------------------------------------------
KICK = 36
SNARE = 38
CLAP = 39
HHC = 42  # closed hi-hat
HHO = 46  # open hi-hat
CRASH = 49
RIDE = 51
TOM_L = 41
TOM_M = 45
TOM_H = 48


# ---------------------------------------------------------------------------
# TITLE THEME — "Reverie at the Window"
# Key: D dorian-ish, around D minor. 78 BPM, 4/4, 16-bar loop.
# Wistful, expectant, like the moment before you press start.
# ---------------------------------------------------------------------------
def build_title():
    bpm = 78

    # Tracks
    strings = Seq("Strings pad",   channel=0, program=48, vel_jitter=4)
    epiano  = Seq("Rhodes",        channel=1, program=4)
    bass    = Seq("Acoustic bass", channel=2, program=32, vel_jitter=4)
    flute   = Seq("Flute lead",    channel=3, program=73, time_jitter=5)
    bell    = Seq("Glockenspiel",  channel=4, program=9,  vel_jitter=8)

    # Per-bar chord voicings (sustained pad). Smooth voice leading.
    # bar : (root_for_bass, voicing_notes)
    chords = [
        # bars 1-4 (intro)
        ('D2',  ns('A3','D4','F4','E5')),       # Dm9
        ('Bb1', ns('F3','A3','D4','C5')),       # Bbmaj9
        ('A1',  ns('F3','A3','C4','E4','A4')),  # F/A → Fmaj7/A
        ('A1',  ns('E3','G3','C#4','D4')),      # A7sus4 → A7
        # bars 5-8 (verse)
        ('G2',  ns('Bb3','D4','F4','A4')),      # Gm9
        ('F2',  ns('A3','D4','F4','A4')),       # Dm/F (1st inv)
        ('Bb1', ns('D4','F4','A4','C5')),       # Bbmaj9
        ('A1',  ns('E3','G3','C#4','E4')),      # A7
        # bars 9-12 (chorus / lift)
        ('F2',  ns('A3','C4','E4','A4')),       # Fmaj7
        ('C2',  ns('G3','B3','E4','G4')),       # Cmaj7
        ('Bb1', ns('D4','F4','A4','D5')),       # Bbmaj9
        ('A1',  ns('C#4','E4','G4','A4')),      # A7
        # bars 13-16 (resolution into loop)
        ('D2',  ns('A3','D4','F4','A4')),       # Dm
        ('Bb1', ns('D4','F4','A4','C5')),       # Bbmaj9
        ('G2',  ns('Bb3','D4','F4','A4')),      # Gm9
        ('A1',  ns('E3','G3','C#4','E4')),      # A7
    ]

    for i, (root, voicing) in enumerate(chords):
        beat = i * 4.0
        # Strings: hold each chord 4 beats with a crescendo on bar 9 (chorus)
        vel = 56 if i < 8 else (62 if i < 12 else 58)
        if i == 8:
            vel = 66
        strings.chord(voicing, beat, 3.9, vel=vel)
        # Rhodes: rhythmic on 2 and 4 ("comp")
        epiano.chord(voicing, beat + 1.0, 0.45, vel=58, arpeggio_ticks=4)
        epiano.chord(voicing, beat + 3.0, 0.45, vel=54, arpeggio_ticks=4)
        # Bass: root on 1, fifth/walking on 3
        bass.note(n(root), beat, 1.5, vel=70)
        bass.note(n(root) + 7, beat + 2.0, 1.5, vel=64)

    # ---- Flute melody (16 bars, sparse) -----------------------------------
    # Phrase A (bars 1-4): question
    flute.note(n('A4'), 1.0, 1.5, 80)
    flute.note(n('D5'), 2.5, 1.5, 84)
    flute.note(n('F5'), 4.5, 1.5, 82)
    flute.note(n('D5'), 6.5, 1.0, 78)
    flute.note(n('A4'), 7.5, 0.5, 74)
    flute.note(n('C5'), 8.5, 1.5, 80)
    flute.note(n('A4'), 10.0, 2.0, 76)
    flute.note(n('E5'), 13.0, 1.0, 86)
    flute.note(n('C#5'), 14.0, 1.0, 80)
    flute.note(n('A4'), 15.0, 1.0, 74)

    # Phrase B (bars 5-8): rising answer
    flute.note(n('G4'), 17.0, 1.5, 80)
    flute.note(n('Bb4'), 18.5, 1.5, 82)
    flute.note(n('D5'), 20.5, 1.5, 84)
    flute.note(n('F5'), 22.5, 1.5, 86)
    flute.note(n('D5'), 25.0, 1.0, 80)
    flute.note(n('F5'), 26.0, 1.0, 84)
    flute.note(n('A5'), 27.0, 2.0, 90)
    flute.note(n('E5'), 30.0, 1.0, 82)
    flute.note(n('A4'), 31.0, 1.0, 74)

    # Phrase C (bars 9-12): chorus / climax (above)
    flute.note(n('F5'), 33.0, 1.5, 90)
    flute.note(n('A5'), 34.5, 2.5, 96)
    flute.note(n('G5'), 37.0, 1.0, 88)
    flute.note(n('E5'), 38.0, 1.0, 82)
    flute.note(n('C5'), 39.0, 1.0, 78)
    flute.note(n('D5'), 40.0, 1.5, 84)
    flute.note(n('F5'), 41.5, 0.5, 86)
    flute.note(n('Bb5'), 42.0, 2.0, 94)
    flute.note(n('A5'), 44.0, 1.0, 88)
    flute.note(n('E5'), 45.0, 1.0, 80)
    flute.note(n('C#5'), 46.0, 1.0, 76)
    flute.note(n('A4'), 47.0, 1.0, 70)

    # Phrase D (bars 13-16): descent / loop back
    flute.note(n('F5'), 49.0, 2.0, 80)
    flute.note(n('D5'), 51.0, 1.0, 74)
    flute.note(n('A4'), 52.5, 1.5, 70)
    flute.note(n('C5'), 54.0, 1.0, 72)
    flute.note(n('F5'), 55.0, 1.0, 80)
    flute.note(n('D5'), 56.0, 1.5, 76)
    flute.note(n('G4'), 57.5, 1.0, 70)
    flute.note(n('A4'), 58.5, 0.5, 68)
    flute.note(n('E5'), 60.0, 1.0, 78)
    flute.note(n('A4'), 61.0, 3.0, 66)

    # ---- Glockenspiel sparkle (very sparse) -------------------------------
    bell.note(n('D6'), 2.5, 0.25, 70)
    bell.note(n('A5'), 12.5, 0.25, 64)
    bell.note(n('F6'), 34.5, 0.25, 80)
    bell.note(n('D6'), 42.0, 0.25, 78)
    bell.note(n('A5'), 60.0, 0.25, 60)

    # Reverb send (CC 91) so the SoundFont's effects buss picks it up
    for sq in (strings, epiano, flute, bell, bass):
        sq.cc(91, 90, 0)
        sq.cc(7, 100, 0)  # volume

    return build_midi(bpm, (4, 4), [strings, epiano, bass, flute, bell],
                      length_beats=16 * 4)


# ---------------------------------------------------------------------------
# GAMEPLAY THEME — "Three-Lane Drift"
# Key: A minor / A dorian, 128 BPM, 4/4, 16-bar loop.
# Drive: drums + bass groove; lead melody quick and rhythmic.
# ---------------------------------------------------------------------------
def build_gameplay():
    """
    "Three Lanes — Slow Drift"
    96 BPM, 16 bars, D dorian/minor → F major lift → return.
    Soft, hypnotic, made to loop cleanly: notes resolve by bar 16 beat 2,
    leaving 2 beats of natural decay so the file end joins the file start
    without a click.
    """
    bpm = 96

    strings = Seq("Strings pad",   channel=0, program=49, vel_jitter=3)
    epiano  = Seq("Rhodes",        channel=1, program=4,  vel_jitter=6)
    harp    = Seq("Harp",          channel=2, program=46, vel_jitter=8,
                                   time_jitter=4)
    flute   = Seq("Flute",         channel=3, program=73, vel_jitter=4,
                                   time_jitter=5)
    bass    = Seq("Acoustic bass", channel=4, program=32, vel_jitter=4)
    warm    = Seq("Warm pad",      channel=5, program=89, vel_jitter=2)

    # D dorian-tinted progression with modal lift to F major and clean
    # cadence back to Dm. One chord per bar, smooth voice leading.
    chords = [
        ns('A3','D4','F4','C5'),   # 1  Dm9
        ns('F3','Bb3','D4','C5'),  # 2  Bbmaj9
        ns('F3','A3','C4','E4'),   # 3  Fmaj7/A
        ns('A2','D4','E4','G4'),   # 4  A7sus4 → A7
        ns('F3','A3','D4','F4'),   # 5  Dm/F
        ns('G3','Bb3','D4','F4'),  # 6  Gm9
        ns('F3','A3','C4','D4'),   # 7  Dm7/F
        ns('A2','C#4','E4','G4'),  # 8  A7
        ns('F3','A3','C4','E4'),   # 9  Fmaj7
        ns('G3','B3','E4','D5'),   # 10 Cmaj9/G
        ns('F3','A3','D4','F4'),   # 11 Dm/F
        ns('A2','C4','E4','G4'),   # 12 Am7
        ns('F3','Bb3','D4','F4'),  # 13 Bbmaj7
        ns('G3','Bb3','D4','F4'),  # 14 Gm9
        ns('A2','D4','E4','G4'),   # 15 A7sus4
        ns('A2','C#4','E4','G4'),  # 16 A7 → loops to Dm
    ]
    bass_roots = ['D2','Bb1','A1','A1','F2','G2','F2','A1',
                  'F2','C2','D2','A1','Bb1','G2','A1','A1']

    # --- Strings pad: sustained chord per bar, very soft.
    # Bar 16 ends early (beat 1.0) so its decay finishes before loop point.
    for i, voicing in enumerate(chords):
        b = i * 4.0
        dur = 3.85 if i < 15 else 1.6     # bar 16 short → loop-safe
        vel = 48
        if 8 <= i <= 10:                  # gentle lift in bridge
            vel = 56
        strings.chord(voicing, b, dur, vel=vel, arpeggio_ticks=5)

    # --- Warm pad an octave above, even softer (atmosphere).
    for i, voicing in enumerate(chords):
        b = i * 4.0
        dur = 3.85 if i < 15 else 1.6
        high = [p + 12 for p in voicing[1:]]
        warm.chord(high, b, dur, vel=32)

    # --- Acoustic bass: roots and 5ths, half-note pulse, ends early bar 16.
    for i, root in enumerate(bass_roots):
        b = i * 4.0
        r = n(root)
        if i == 15:                        # bar 16: just root, half note
            bass.note(r, b, 1.4, vel=64)
            continue
        bass.note(r, b, 1.85, vel=64)
        bass.note(r + 7, b + 2.0, 1.85, vel=56)   # 5th on beat 3

    # --- Rhodes: gentle 8th-note arpeggio of each chord, two cycles per bar.
    # Stops at bar 16 beat 2 to leave headroom for the loop.
    for i, voicing in enumerate(chords):
        if i == 15:
            # bar 16: just one delicate arp on beat 1
            for j, p in enumerate(voicing):
                epiano.note(p, i * 4.0 + j * 0.25, 0.5, vel=44, detache=0.04)
            continue
        b = i * 4.0
        seq = voicing + voicing[::-1]     # up then down
        for j, p in enumerate(seq):
            beat = b + j * 0.5
            epiano.note(p, beat, 0.55, vel=42 + (j % 2) * 6, detache=0.06)

    # --- Harp: sparse, only at phrase starts (bars 1, 5, 9, 13). Sweeps up.
    harp_phrases = [(0, ns('D3','F3','A3','D4','F4','A4','D5','F5')),
                    (16, ns('F3','A3','C4','F4','A4','C5','F5','A5')),
                    (32, ns('F3','A3','C4','F4','A4','C5','F5','A5')),
                    (48, ns('Bb2','D3','F3','Bb3','D4','F4','Bb4','D5'))]
    for start, run in harp_phrases:
        for j, p in enumerate(run):
            harp.note(p, start + j * 0.12, 0.4, vel=58 - j * 2)

    # --- Flute melody. Sparse, with breath. Resolves by bar 16 beat 2
    # so the last 2 beats of the loop are pure pad decay.
    melody = [
        # Phrase A (bars 1-4): statement
        (n('A4'),  1.5,  0.5, 72),
        (n('D5'),  2.0,  2.0, 78),                 # bar 1 → ring
        (n('F5'),  5.0,  0.5, 76), (n('D5'), 5.5, 1.5, 74),   # bar 2
        (n('A5'),  8.0,  0.5, 82), (n('G5'), 8.5, 0.5, 76),   # bar 3
        (n('F5'),  9.0,  1.0, 72), (n('E5'), 10.0, 1.0, 70),
        (n('D5'),  12.0, 0.5, 70), (n('C#5'), 12.5, 0.5, 68), # bar 4
        (n('A4'),  13.0, 2.0, 66),

        # Phrase A' (bars 5-8): same shape, slightly higher
        (n('D5'),  17.5, 0.5, 72),
        (n('F5'),  18.0, 2.0, 78),
        (n('G5'),  21.0, 0.5, 80), (n('Bb5'), 21.5, 1.5, 84), # bar 6 peak
        (n('A5'),  24.0, 0.5, 78), (n('G5'),  24.5, 0.5, 74),
        (n('F5'),  25.0, 1.5, 70),
        (n('E5'),  28.0, 0.5, 70), (n('C#5'), 28.5, 0.5, 68),
        (n('A4'),  29.0, 2.5, 64),

        # Phrase B (bars 9-12): bridge in F major lift
        (n('A5'),  33.5, 0.5, 80),
        (n('C6'),  34.0, 2.0, 88),                            # bar 9: real peak
        (n('B5'),  37.0, 0.5, 80), (n('G5'),  37.5, 0.5, 76), # bar 10
        (n('E5'),  38.0, 1.0, 72), (n('D5'),  39.0, 1.0, 70),
        (n('F5'),  41.0, 0.5, 74), (n('A5'),  41.5, 1.5, 82), # bar 11
        (n('G5'),  44.0, 0.5, 72), (n('E5'),  44.5, 0.5, 70),
        (n('C5'),  45.0, 1.0, 66), (n('A4'),  46.0, 1.5, 60), # bar 12 settles

        # Phrase A'' (bars 13-16): echo + cadence into silence
        (n('F5'),  49.0, 0.5, 70), (n('D5'),  49.5, 1.5, 68), # bar 13 echo
        (n('Bb4'), 52.5, 0.5, 64),
        (n('D5'),  53.0, 1.5, 66),                            # bar 14
        (n('E5'),  57.0, 0.5, 60), (n('D5'),  57.5, 0.5, 58), # bar 15
        (n('C#5'), 58.0, 0.5, 56), (n('A4'),  58.5, 1.5, 52),
        (n('B4'),  60.0, 0.5, 48),                            # bar 16 beats 1-2
        (n('A4'),  60.5, 1.0, 44),                            # ends at beat 61.5
    ]
    for p, b, d, v in melody:
        flute.note(p, b, d, v, detache=0.05)

    # Reverb + volume per channel
    for sq in (strings, epiano, harp, flute, bass, warm):
        sq.cc(91, 110, 0)                 # reverb send
        sq.cc(7,  92, 0)                  # base channel volume
    # Push flute slightly forward
    flute.cc(7, 102, 0)
    # Tame the warm pad
    warm.cc(7, 70, 0)

    return build_midi(bpm, (4, 4),
                      [strings, warm, bass, epiano, harp, flute],
                      length_beats=16 * 4)


# ---------------------------------------------------------------------------
# GAME OVER — "Static" — 56 BPM, D minor, 8 bars, no loop
# Short, defeated, two-phrase descent into silence.
# ---------------------------------------------------------------------------
def build_gameover():
    bpm = 56
    piano = Seq("Sad piano",  channel=0, program=0, vel_jitter=3)
    cello = Seq("Cello",      channel=1, program=42, vel_jitter=4)
    choir = Seq("Choir",      channel=2, program=52, vel_jitter=2)

    chords = [
        ('D2', ns('A3','D4','F4')),       # Dm
        ('A1', ns('A3','C#4','E4')),      # A (Picardy-adjacent)
        ('Bb1', ns('Bb3','D4','F4')),     # Bb
        ('A1', ns('A3','C#4','E4','G4')), # A7
        ('Gm2', ns('Bb3','D4','G4')),     # Gm
        ('D2', ns('A3','D4','F4')),       # Dm
        ('A1', ns('A3','C#4','E4','G4')), # A7
        ('D2', ns('A3','D4','F4','A4')),  # Dm (final)
    ]

    for i, (root, voicing) in enumerate(chords):
        b = i * 4.0
        root_pitch = n(root.replace('Gm', 'G').replace('m', ''))
        piano.chord(voicing, b, 3.8, vel=58, arpeggio_ticks=12)
        cello.note(root_pitch - 12, b, 3.8, vel=64)
        if i in (3, 7):
            # held high choir on phrase endings
            choir.chord([voicing[-1] + 12, voicing[-1] + 7], b, 3.8, vel=44)

    # Mournful melody on top
    melody = [
        (n('A5'), 0.5, 1.5, 70), (n('F5'), 2.5, 1.0, 64),
        (n('D5'), 4.5, 1.5, 68), (n('C#5'), 6.5, 1.0, 62),

        (n('D5'), 8.5, 1.5, 66), (n('F5'), 10.5, 1.0, 70),
        (n('E5'), 12.5, 1.0, 64), (n('C#5'), 14.0, 2.0, 60),

        (n('Bb4'), 16.5, 1.5, 60), (n('A4'), 18.5, 1.0, 56),
        (n('F4'), 20.5, 1.5, 52),  (n('D4'), 22.5, 1.5, 48),

        (n('E5'), 24.5, 1.0, 54),  (n('C#5'), 26.0, 1.5, 50),
        (n('D5'), 28.0, 4.0, 60),  # final long note
    ]
    flute = Seq("Final flute", channel=3, program=73, vel_jitter=3,
                time_jitter=2)
    for p, b, d, v in melody:
        flute.note(p, b, d, v)

    for sq in (piano, cello, choir, flute):
        sq.cc(91, 100, 0)
        sq.cc(7, 95, 0)

    return build_midi(bpm, (4, 4), [piano, cello, choir, flute],
                      length_beats=8 * 4)


# ---------------------------------------------------------------------------
# WAVE-UP FANFARE — short ascending stinger
# ---------------------------------------------------------------------------
def build_wave_fanfare():
    bpm = 140
    brass = Seq("Brass", channel=0, program=61)
    bell = Seq("Bell", channel=1, program=14)
    rise = [(n('C4'), 0.0, 0.25, 90),
            (n('E4'), 0.25, 0.25, 92),
            (n('G4'), 0.5, 0.25, 96),
            (n('C5'), 0.75, 0.5, 102)]
    for p, b, d, v in rise:
        brass.note(p, b, d, v)
    brass.chord(ns('C4','E4','G4','C5'), 1.5, 1.5, vel=100)
    bell.chord(ns('C5','E5','G5','C6'), 1.5, 1.5, vel=80)
    return build_midi(bpm, (4, 4), [brass, bell], length_beats=4)


# ---------------------------------------------------------------------------
# SFX (short MIDIs)
# ---------------------------------------------------------------------------
def _bounce(timbre, pitch_name, extra=None):
    """
    timbre: 'thud' | 'tock' | 'snap'  → different drum kit elements
    pitch_name: marimba pitch (z1=C, z2=E, z3=G ascends C major triad)
    extra: optional layer (e.g. 'bell' for sparkle)
    """
    bpm = 240
    drum = Seq("Drum", channel=9, program=0, vel_jitter=10)
    mar = Seq("Marimba", channel=0, program=12, vel_jitter=8, time_jitter=2)
    seqs = [drum, mar]

    if timbre == 'thud':
        drum.note(KICK, 0.0, 0.08, 105)
        drum.note(77, 0.02, 0.05, 95)   # low wood block
    elif timbre == 'tock':
        drum.note(KICK, 0.0, 0.07, 100)
        drum.note(HHC, 0.0, 0.05, 88)
        drum.note(76, 0.02, 0.05, 100)  # high wood block
    elif timbre == 'snap':
        drum.note(SNARE, 0.0, 0.05, 88)
        drum.note(HHC, 0.0, 0.04, 90)
        drum.note(76, 0.02, 0.05, 100)
    elif timbre == 'snap_bright':  # combo accent
        drum.note(SNARE, 0.0, 0.05, 95)
        drum.note(CRASH, 0.0, 0.4, 70)
        drum.note(76, 0.02, 0.05, 105)

    mar.note(n(pitch_name), 0.0, 0.18, 92)

    if extra == 'bell':
        glock = Seq("Glock", channel=1, program=9, vel_jitter=6)
        glock.note(n(pitch_name) + 12, 0.04, 0.18, 78)
        seqs.append(glock)
    elif extra == 'vibe':
        vibe = Seq("Vibe", channel=1, program=11, vel_jitter=5)
        vibe.note(n(pitch_name) + 12, 0.03, 0.25, 70)
        seqs.append(vibe)
    elif extra == 'pluck':
        pluck = Seq("Pluck", channel=1, program=24, vel_jitter=5)
        pluck.note(n(pitch_name), 0.0, 0.15, 82)
        pluck.note(n(pitch_name) + 7, 0.04, 0.12, 70)
        seqs.append(pluck)

    return build_midi(bpm, (4, 4), seqs, length_beats=1)


# Three lane-based bounces (C-E-G ascending triad across lanes z1→z2→z3),
# each with three variants picked randomly in-game for organic variety.
def sfx_bounce_z1_a(): return _bounce('thud', 'C5')
def sfx_bounce_z1_b(): return _bounce('thud', 'C5', extra='pluck')
def sfx_bounce_z1_c(): return _bounce('tock', 'G4', extra='vibe')

def sfx_bounce_z2_a(): return _bounce('tock', 'E5')
def sfx_bounce_z2_b(): return _bounce('tock', 'E5', extra='vibe')
def sfx_bounce_z2_c(): return _bounce('snap', 'B4', extra='pluck')

def sfx_bounce_z3_a(): return _bounce('snap', 'G5')
def sfx_bounce_z3_b(): return _bounce('snap', 'G5', extra='bell')
def sfx_bounce_z3_c(): return _bounce('snap_bright', 'D6', extra='bell')


def sfx_miss():
    # TONAL descent + tom hits. Comically defeated.
    bpm = 88
    tuba = Seq("Tuba",  channel=0, program=58)
    horn = Seq("Horn",  channel=1, program=60)
    tom  = Seq("Drum",  channel=9, program=0)
    # Whole-step descending walk, ends low
    tuba.note(n('A3'),  0.0, 0.22, 110)
    tuba.note(n('G3'),  0.22, 0.22, 105)
    tuba.note(n('F3'),  0.44, 0.26, 100)
    tuba.note(n('D3'),  0.70, 0.55, 96)
    # Horn doubles top notes an octave above for fatter timbre
    horn.note(n('A4'),  0.0, 0.22, 80)
    horn.note(n('G4'),  0.22, 0.22, 78)
    horn.note(n('F4'),  0.44, 0.26, 75)
    horn.note(n('D4'),  0.70, 0.55, 72)
    # Tom drops underneath
    tom.note(TOM_M, 0.0, 0.2, 95)
    tom.note(TOM_L, 0.44, 0.2, 100)
    tom.note(KICK,  0.70, 0.4, 110)
    return build_midi(bpm, (4, 4), [tuba, horn, tom], length_beats=2)


def sfx_combo():
    # SHIMMERY rising arp — glockenspiel + bell layered, fast.
    bpm = 300
    glock = Seq("Glock", channel=0, program=9)
    chime = Seq("Chime", channel=1, program=14)
    notes = ['G5', 'B5', 'D6', 'G6', 'B6', 'D7']
    for i, name in enumerate(notes):
        glock.note(n(name), i * 0.07, 0.13, 100 + i * 3)
    chime.chord(ns('G6', 'B6', 'D7', 'G7'), 0.55, 0.9, vel=105)
    return build_midi(bpm, (4, 4), [glock, chime], length_beats=2)


def sfx_clear():
    # TRIUMPHANT brass + crash. Thicker, brighter than combo.
    bpm = 168
    brass   = Seq("Brass",   channel=0, program=61)
    trumpet = Seq("Trumpet", channel=1, program=56)
    drum    = Seq("Drum",    channel=9, program=0)
    # Triadic ascent
    brass.note(n('C5'), 0.0, 0.18, 105)
    brass.note(n('E5'), 0.18, 0.18, 110)
    brass.note(n('G5'), 0.36, 0.18, 115)
    # Big stab
    brass.chord(ns('C5', 'E5', 'G5', 'C6'), 0.55, 0.9, vel=118)
    trumpet.note(n('G5'), 0.0, 0.18, 90)
    trumpet.note(n('C6'), 0.18, 0.18, 95)
    trumpet.note(n('E6'), 0.36, 0.18, 100)
    trumpet.chord(ns('C6', 'E6', 'G6'), 0.55, 0.9, vel=110)
    drum.note(CRASH, 0.55, 0.7, 100)
    drum.note(KICK,  0.55, 0.3, 115)
    return build_midi(bpm, (4, 4), [brass, trumpet, drum], length_beats=3)


def sfx_gameover_stinger():
    # OMINOUS slow descent — tuba + horn + timpani roll.
    bpm = 56
    tuba    = Seq("Tuba",    channel=0, program=58)
    horn    = Seq("Horn",    channel=1, program=60)
    pad     = Seq("Pad",     channel=2, program=49)
    timpani = Seq("Drum",    channel=9, program=0)
    # Minor descending: A3 → F3 → D3
    tuba.note(n('A3'), 0.0, 0.4, 110)
    tuba.note(n('F3'), 0.42, 0.42, 105)
    tuba.note(n('D3'), 0.86, 0.9, 100)
    horn.note(n('C4'), 0.0, 0.4, 80)   # minor 3rd above
    horn.note(n('A3'), 0.42, 0.42, 78)
    horn.note(n('F3'), 0.86, 0.9, 74)
    pad.chord(ns('D2', 'A2', 'D3', 'F3'), 0.86, 1.7, vel=70)
    # Timpani roll (low tom) leading in
    timpani.note(43, 0.0, 0.3, 90)     # low floor tom
    timpani.note(43, 0.2, 0.2, 95)
    timpani.note(43, 0.42, 0.3, 100)
    timpani.note(KICK, 0.86, 0.6, 115)
    return build_midi(bpm, (4, 4), [tuba, horn, pad, timpani], length_beats=3)


def sfx_wave_up():
    # POWER CHORD rise — string stack + bell + crash. Orchestra hit feel.
    bpm = 160
    strings = Seq("Strings", channel=0, program=48)
    syn_st  = Seq("Synth strings", channel=1, program=50)
    bell    = Seq("Bell",    channel=2, program=14)
    drum    = Seq("Drum",    channel=9, program=0)
    # Stack builds quickly
    strings.note(n('C3'),  0.0, 0.85, 90)
    strings.note(n('G3'),  0.10, 0.85, 95)
    strings.note(n('C4'),  0.20, 0.85, 100)
    strings.note(n('E4'),  0.30, 0.85, 105)
    strings.note(n('G4'),  0.40, 1.0, 110)
    syn_st.chord(ns('C5', 'E5', 'G5'), 0.5, 1.0, vel=100)
    # Bell sparkle on peak
    bell.note(n('C6'), 0.5, 0.9, 100)
    bell.note(n('E6'), 0.60, 0.7, 95)
    bell.note(n('G6'), 0.70, 0.6, 100)
    drum.note(CRASH, 0.0, 0.9, 105)
    drum.note(KICK,  0.5, 0.4, 110)
    return build_midi(bpm, (4, 4), [strings, syn_st, bell, drum], length_beats=2)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def render(mid_path, wav_path, gain=0.8, fade_out=0.0, trim=None):
    """Render MIDI to WAV via fluidsynth, then optional ffmpeg post."""
    raw = wav_path.with_suffix(".raw.wav")
    subprocess.run([
        "fluidsynth", "-ni", "-r", "44100", "-g", str(gain),
        "-F", str(raw), str(SF2), str(mid_path),
    ], check=True, capture_output=True)
    # Post: normalize + optional fade + trim
    filters = ["loudnorm=I=-16:LRA=11:TP=-1.5"]
    if fade_out > 0:
        # need duration; ffprobe
        dur = float(subprocess.run([
            "ffprobe", "-v", "quiet", "-show_entries",
            "format=duration", "-of", "csv=p=0", str(raw),
        ], check=True, capture_output=True, text=True).stdout.strip())
        start = max(0.0, dur - fade_out)
        filters.append(f"afade=t=out:st={start:.3f}:d={fade_out:.3f}")
    cmd = ["ffmpeg", "-y", "-i", str(raw), "-af", ",".join(filters)]
    if trim:
        cmd += ["-t", str(trim)]
    cmd.append(str(wav_path))
    subprocess.run(cmd, check=True, capture_output=True)
    raw.unlink()


def main():
    if not SF2.exists():
        raise SystemExit(f"SoundFont missing: {SF2}")

    print("Composing BSO...")
    # (build_fn, fade_out_s, trim_s)
    # Gameplay trimmed to exact 40.0s = 16 bars @ 96 BPM → seamless loop.
    pieces = {
        "title":    (build_title(),        ROOT / "bgm" / "title.wav",    1.5, None),
        "gameplay": (build_gameplay(),     ROOT / "bgm" / "gameplay.wav", 0.0, 40.0),
        "gameover": (build_gameover(),     ROOT / "bgm" / "gameover.wav", 2.0, None),
        "wave":     (build_wave_fanfare(), ROOT / "bgm" / "wave.wav",     0.3, None),
    }
    for name, (mid, wav, fade, trim) in pieces.items():
        mp = ROOT / "midi" / f"{name}.mid"
        mid.save(str(mp))
        print(f"  midi   → {mp.name}")
        render(mp, wav, gain=0.6, fade_out=fade, trim=trim)
        print(f"  bgm    → {wav.name}")

    print("\nComposing SFX...")
    sfx = {
        # 9 bounce variants: 3 lanes × 3 timbre variants each
        "bounce_z1_a": (sfx_bounce_z1_a(), 0.5),
        "bounce_z1_b": (sfx_bounce_z1_b(), 0.5),
        "bounce_z1_c": (sfx_bounce_z1_c(), 0.5),
        "bounce_z2_a": (sfx_bounce_z2_a(), 0.5),
        "bounce_z2_b": (sfx_bounce_z2_b(), 0.5),
        "bounce_z2_c": (sfx_bounce_z2_c(), 0.5),
        "bounce_z3_a": (sfx_bounce_z3_a(), 0.6),
        "bounce_z3_b": (sfx_bounce_z3_b(), 0.6),
        "bounce_z3_c": (sfx_bounce_z3_c(), 0.7),
        "miss":    (sfx_miss(),    1.0),
        "combo":   (sfx_combo(),   0.7),
        "clear":   (sfx_clear(),   1.0),
        "gameover_stinger": (sfx_gameover_stinger(), 1.6),
        "wave_up": (sfx_wave_up(), 1.0),
    }
    for name, (mid, trim) in sfx.items():
        mp = ROOT / "midi" / f"sfx_{name}.mid"
        wp = ROOT / "sfx" / f"{name}.wav"
        mid.save(str(mp))
        render(mp, wp, gain=0.7, trim=trim)
        print(f"  sfx    → {wp.name}")

    print("\nDone.")


if __name__ == "__main__":
    main()
