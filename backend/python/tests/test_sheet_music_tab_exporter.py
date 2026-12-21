# A kotta és tabulatúra export (sheet_music_tab_exporter.py) LilyPond kódot előállító részeinek tesztje (LilyPond futtatása nélkül).
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sheet_music_tab_exporter import _build_string_tuning_ly, _lily_pitch_name, _tuning_midi_from_label


@pytest.mark.parametrize("midi, expected", [(40, "e,"), (45, "a,"), (50, "d"), (64, "e'"), (39, "dis,"), (27, "dis,,")])
def test_lily_pitch_name(midi, expected):
    assert _lily_pitch_name(midi) == expected


@pytest.mark.parametrize("tuning, expected", [
    ("E", "<e, a, d g b e'>"),
    ("D", "<d, g, c f a d'>"),
    ("Drop D", "<d, a, d g b e'>"),
    ("Drop C", "<c, g, c f a d'>"),
    ("Drop D# / Eb", "<dis,, ais,, dis, gis, c f>"),
])
def test_string_tuning_ly(tuning, expected):
    assert _build_string_tuning_ly(_tuning_midi_from_label(tuning)) == f"custom-tuning = \\stringTuning {expected}\n"
