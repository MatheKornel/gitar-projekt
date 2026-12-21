# A kotta és tabulatúra export (sheet_music_tab_exporter.py) LilyPond kódot előállító részeinek tesztje (LilyPond futtatása nélkül).
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sheet_music_tab_exporter import _build_string_tuning_ly, _lily_pitch_name, _subtitle_text, _tuning_midi_from_label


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


# capóval a tab húrjai a capónál megszólaló hangok, így a LilyPond a bundot a capóhoz képest számolja
@pytest.mark.parametrize("tuning, capo, expected", [
    ("E", 2, "<fis, b, e a cis' fis'>"),
    ("Drop D", 3, "<f, c f ais d' g'>"),
])
def test_string_tuning_ly_with_capo(tuning, capo, expected):
    assert _build_string_tuning_ly(_tuning_midi_from_label(tuning, capo)) == f"custom-tuning = \\stringTuning {expected}\n"


def test_subtitle_text():
    assert _subtitle_text("Drop D") == "Hangolás: Drop D"
    assert _subtitle_text("E", 0) == "Hangolás: E"
    assert _subtitle_text("D# / Eb", 3) == "Hangolás: D# / Eb, capo: 3. bund"
