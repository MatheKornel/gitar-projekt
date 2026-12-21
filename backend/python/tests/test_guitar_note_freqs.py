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
    assert len(names) == 26
    assert names[0] == "E" and names[11] == "F" and names[12] == "Mély E"
    assert names[13] == "Drop D" and names[-2] == "Drop D# / Eb" and names[-1] == "Mély Drop D"


@pytest.mark.parametrize("tuning, expected", [
    ("E", [40, 45, 50, 55, 59, 64]),
    ("D", [38, 43, 48, 53, 57, 62]),
    ("Drop D", [38, 45, 50, 55, 59, 64]),
    ("Drop C# / Db", [37, 44, 49, 54, 58, 63]),
    ("Drop C", [36, 43, 48, 53, 57, 62]),
    ("Drop D# / Eb", [27, 34, 39, 44, 48, 53]),
    ("Mély E", [28, 33, 38, 43, 47, 52]),       # E1 A1 D2 G2 B2 E3: a standard E egy oktávval lejjebb
    ("Mély Drop D", [26, 33, 38, 43, 47, 52]),  # D1 A1 D2 G2 B2 E3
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
    candidates = GuitarNoteFreqs().select_tuning("Mély Drop D")
    assert candidates[0] == 36.71 and candidates[2] == 41.20


@pytest.mark.parametrize("tuning, capo, expected", [
    ("E", 2, [42, 47, 52, 57, 61, 66]),
    ("Drop D", 3, [41, 48, 53, 58, 62, 67]),
    ("C", 12, [48, 53, 58, 63, 67, 72]),
])
def test_capo_raises_open_strings(tuning, capo, expected):
    assert GuitarNoteFreqs.open_string_midis(tuning, capo) == expected


@pytest.mark.parametrize("tuning", GuitarNoteFreqs.tuning_names())
def test_capo_zero_changes_nothing(tuning):
    assert GuitarNoteFreqs.open_string_midis(tuning, 0) == GuitarNoteFreqs.open_string_midis(tuning)
    assert GuitarNoteFreqs().select_tuning(tuning, 0) == GuitarNoteFreqs().select_tuning(tuning)


# capóval a legmélyebb jelölt a capónál megszólaló hang, a legmagasabb továbbra is a legmagasabb húr 24. bundja
@pytest.mark.parametrize("tuning, capo", [("E", 5), ("Drop D", 2), ("D# / Eb", 12)])
def test_capo_candidates(tuning, capo):
    candidates = list(GuitarNoteFreqs().select_tuning(tuning, capo))
    open_strings = GuitarNoteFreqs.open_string_midis(tuning)
    assert [_midi(f) for f in candidates] == list(range(open_strings[0] + capo, open_strings[-1] + 25))
