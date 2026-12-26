from dataclasses import dataclass

import numpy as np
import soundfile as sf

from filter import BandpassFilter
from guitar_note_freqs import GuitarNoteFreqs
from note_recognition import ShortTimeFT
from onset_histogram import estimate_bpm

MAX_HARMONICS = 5           # ennyi felharmonikust nézünk a hangmagasság becslésénél
LOWCUT_FACTOR = 0.85        # a sáváteresztő alsó határa a hangolás legmélyebb hangjához képest
HIGHCUT_FACTOR = 2.12       # a sáváteresztő felső határa a legmagasabb hanghoz képest


# egy hangfelismerés eredménye a beállításaival együtt (a lefogások és az exportok ehhez a hangoláshoz és capóhoz tartoznak)
@dataclass
class RecognitionResult:
    filtered: np.ndarray  # szűrt audio jel
    notes: list           # felismert hangok (NoteEvent lista)
    bpm: int              # becsült tempó
    tuning: str           # a hangolás, amivel a hangfelismerés futott
    capo: int             # hányadik bundon volt a capo (0 = nincs)


# hangfájl betöltése, sztereó esetén a két csatorna átlaga
def load_audio(path):
    audio, fs = sf.read(path)
    if len(audio.shape) > 1:
        audio = audio.mean(axis=1)
    return audio, fs


# a sáváteresztő szűrő határai a hangolás (és a capo) alapján
def filter_cutoffs(tuning, capo=0):
    guitar_notes = GuitarNoteFreqs().select_tuning(tuning, capo)
    return guitar_notes[0] * LOWCUT_FACTOR, guitar_notes[-1] * HIGHCUT_FACTOR


# a teljes hangfelismerés: szűrés, hangfelismerés és tempóbecslés
# ezt használja a GUI és a regressziós teszt is, így a kettő biztosan ugyanazt futtatja
def recognize(audio, fs, tuning="E", capo=0):
    lowcut, highcut = filter_cutoffs(tuning, capo)
    bpf = BandpassFilter(audio)
    filtered = bpf.bandpass_filter(audio, fs, lowcut=lowcut, highcut=highcut)
    print("Szűrés elvégezve.")

    stft = ShortTimeFT(filtered, fs=fs)
    print("Elemzés folyamatban...")
    notes = stft.note_rec(MAX_HARMONICS, tuning, capo)

    # tempóbecslés az onsetek közti időkből (IOI hisztogram)
    bpm = estimate_bpm(stft.onsets)
    return RecognitionResult(filtered, notes, bpm, tuning, capo)
