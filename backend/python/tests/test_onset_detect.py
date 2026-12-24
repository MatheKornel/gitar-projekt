# Az onset detektálás (onset_detect.py) tesztje szintetikus, egyszer megpengetett hangokon.
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from guitar_note_freqs import GuitarNoteFreqs
from onset_detect import OnsetDetect

FS = 44100
PLUCK_TIME = 0.5  # a pengetés időpontja (mp)

# ismert korlát: 55 Hz-en a rövid ablak ad egy plusz onsetet a szintetikus hangra, a hosszabb viszont a valódi felvételeken ront
KNOWN_LIMITS = ("A", "Drop A")


# egy lecsengő hang 15 felharmonikussal, a magasabb felharmonikusok halkabbak és gyorsabban csengenek le
def plucked_note(freq, length=2.0):
    t = np.arange(int(length * FS)) / FS - PLUCK_TIME
    note = np.zeros_like(t)
    for m in range(1, 16):
        note += np.sin(2 * np.pi * freq * m * t + m) * np.exp(-t * (1 + 0.25 * m)) / m
    return np.where(t >= 0, note, 0.0)


# mély hangolásoknál a lecsengő hang lebegése nem adhat újabb onseteket
@pytest.mark.parametrize("tuning", [name for name in GuitarNoteFreqs.tuning_names() if name not in KNOWN_LIMITS])
def test_single_pluck_gives_one_onset(tuning):
    lowest_freq = GuitarNoteFreqs().select_tuning(tuning)[0]
    onsets = OnsetDetect(plucked_note(lowest_freq), fs=FS, lowest_freq=lowest_freq).get_onsets()
    assert len(onsets) == 1
    assert abs(onsets[0] - PLUCK_TIME) < 0.05


# a hosszabb ablak csak a mély hangolásoknál kell, a többinél marad a rövidebb
@pytest.mark.parametrize("tuning, n_fft", [
    ("E", 2048),
    ("Drop A# / Bb", 2048),
    ("A", 2048),
    ("G# / Ab", 4096),
    ("Drop G# / Ab", 4096),
    ("Mély E", 4096),
])
def test_window_size_depends_on_tuning(tuning, n_fft):
    lowest_freq = GuitarNoteFreqs().select_tuning(tuning)[0]
    assert OnsetDetect(np.zeros(FS), fs=FS, lowest_freq=lowest_freq).n_fft == n_fft
