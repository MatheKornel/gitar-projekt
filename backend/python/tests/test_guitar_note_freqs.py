# A hangolások (guitar_note_freqs.py) tesztje: az üres húrok MIDI hangjai és a hangfelismerés jelölt hangjai.
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from guitar_note_freqs import GuitarNoteFreqs


# a frekvenciából a MIDI szám (a táblázat két tizedesre kerekített értékeihez)
def _midi(freq):
    return round(69 + 12 * math.log2(freq / 440.0))


def test_tuning_names_standard_first_then_drop():
    names = GuitarNoteFreqs.tuning_names()
    assert len(names) == 24
    assert names[0] == "E" and names[11] == "F"
    assert names[12] == "Drop D" and names[-1] == "Drop D# / Eb"


@pytest.mark.parametrize("tuning, expected", [
    ("E", [40, 45, 50, 55, 59, 64]),
    ("D", [38, 43, 48, 53, 57, 62]),
    ("Drop D", [38, 45, 50, 55, 59, 64]),
    ("Drop C# / Db", [37, 44, 49, 54, 58, 63]),
    ("Drop C", [36, 43, 48, 53, 57, 62]),
    ("Drop D# / Eb", [27, 34, 39, 44, 48, 53]),
])
def test_open_string_midis(tuning, expected):
    assert GuitarNoteFreqs.open_string_midis(tuning) == expected


def test_unknown_tuning_is_standard_e():
    assert GuitarNoteFreqs.open_string_midis("nincs ilyen") == GuitarNoteFreqs.STANDARD_TUNING_MIDI


# standard hangolásnál a legmélyebb üres húrtól 48 félhangig (a hangfelismerés eredménye ettől nem változhat)
@pytest.mark.parametrize("tuning", list(GuitarNoteFreqs.TUNING_STEPS))
def test_standard_tuning_candidates(tuning):
    candidates = list(GuitarNoteFreqs().select_tuning(tuning))
    lowest = GuitarNoteFreqs.open_string_midis(tuning)[0]
    assert len(candidates) == 49
    assert [_midi(f) for f in candidates] == list(range(lowest, lowest + 49))


# drop hangolásnál a mély húrtól a legmagasabb húr 24. bundjáig
@pytest.mark.parametrize("tuning", list(GuitarNoteFreqs.DROP_TUNING_STEPS))
def test_drop_tuning_candidates(tuning):
    open_strings = GuitarNoteFreqs.open_string_midis(tuning)
    candidates = list(GuitarNoteFreqs().select_tuning(tuning))
    assert [_midi(f) for f in candidates] == list(range(open_strings[0], open_strings[-1] + 25))


def test_lowest_drop_tuning_frequencies():
    candidates = GuitarNoteFreqs().select_tuning("Drop D# / Eb")
    assert candidates[0] == 38.89 and candidates[1] == 41.20 and candidates[2] == 43.65
