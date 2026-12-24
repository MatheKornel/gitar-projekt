import librosa as lb
import numpy as np

class NoteEvent:
    def __init__(self, onset, offset, freq, velocity=64):
        self.onset = onset      # hang kezdete (másodpercben)
        self.offset = offset    # hang vége (másodpercben)
        self.freq = freq        # hang frekvenciája (Hz)
        self.duration = offset - onset  # hang hossza (másodpercben)
        self.velocity = velocity  # hangerő (0-127)
        self.opt_string_num = None  # opcionális: húr száma (ha van)
        self.opt_fret_num = None    # opcionális: bund száma (ha van)

        try:
            self.midi_note = int(np.round(69 + 12 * np.log2(freq / 440.0)))  # frekvencia átváltása MIDI hangra
            self.note_name = lb.midi_to_note(self.midi_note)  # MIDI hangnév lekérése
        except Exception:
            self.midi_note = 0
            self.note_name = "Ismeretlen"

    # a hang végének módosítása, a hossz is ehhez igazodik
    def set_offset(self, offset):
        self.offset = offset
        self.duration = offset - self.onset
