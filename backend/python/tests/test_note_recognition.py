# A hangfelismerés (note_recognition.py) lebegés szűrésének tesztje: mély hangolásnál a lecsengő hang nem új hang.
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from note_recognition import ShortTimeFT
from onset_detect import OnsetDetect

FS = 44100
ONSETS = [0.5, 0.9, 1.3]  # 0.5 és 1.3 mp-nél van pengetés, 0.9 mp-nél az első hang még cseng


# két egyforma pengetés 0.5 és 1.3 mp-nél, 5 felharmonikussal
def two_plucks(freq):
    signal = np.zeros(int(2.5 * FS))
    for pluck_time in (0.5, 1.3):
        t = np.arange(len(signal)) / FS - pluck_time
        note = np.zeros_like(t)
        for m in range(1, 6):
            note += np.sin(2 * np.pi * freq * m * t) / m
        signal += np.where(t >= 0, note * np.exp(-2.5 * t), 0.0)
    return signal


# az onseteket megadjuk, így csak a szűrést teszteljük, az onset detektálást nem
def recognized_notes(monkeypatch, tuning, freq):
    monkeypatch.setattr(OnsetDetect, "get_onsets", lambda self, min_gap: np.array(ONSETS))
    return ShortTimeFT(two_plucks(freq), fs=FS).note_rec(5, tuning)


def test_ringing_note_is_extended_in_low_tuning(monkeypatch):
    notes = recognized_notes(monkeypatch, "Mély E", 41.20)
    assert [note.midi_note for note in notes] == [28, 28]
    assert [note.onset for note in notes] == [0.5, 1.3]
    # az első hang a második pengetésig tart, nem a kiszűrt onsetig
    assert notes[0].offset == pytest.approx(1.3, abs=0.03)
    assert notes[0].duration == pytest.approx(notes[0].offset - notes[0].onset)


def test_other_tunings_are_not_filtered(monkeypatch):
    notes = recognized_notes(monkeypatch, "E", 82.41)
    assert [note.onset for note in notes] == ONSETS
