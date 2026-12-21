# A hangfelismerés kiértékelésének (note_rec_evaluation.py) tesztjei kézzel összerakott hanglistákon.
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from note_rec_evaluation import (aligned_rows, evaluate, idmt_group, load_benchmark_file, load_idmt_annotation,
                                 match_notes, sequence_score, summarize, tuning_name)

REFERENCE = [(1.0, 1.5, 64), (1.5, 2.0, 59), (2.0, 2.5, 64)]


def test_exact_match():
    result = evaluate(REFERENCE, list(REFERENCE))
    assert (result["tp"], result["fp"], result["fn"]) == (3, 0, 0)
    assert summarize([result])["f1"] == 1.0


def test_deviation_between_100_and_150_ms_is_match_but_not_acceptable():
    detected = [(1.12, 1.5, 64), (1.5, 2.0, 59), (2.15, 2.6, 64)]
    summary = summarize([evaluate(REFERENCE, detected)])
    assert summary["tp"] == 3
    assert summary["acceptable"] == 1


def test_deviation_over_150_ms_is_fp_and_fn():
    detected = [(1.151, 1.5, 64), (1.5, 2.0, 59), (2.0, 2.5, 64)]
    result = evaluate(REFERENCE, detected)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 1, 1)


def test_wrong_pitch_is_fp_and_fn():
    detected = [(1.0, 1.5, 64), (1.5, 2.0, 60), (2.0, 2.5, 64)]
    result = evaluate(REFERENCE, detected)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 1, 1)


def test_duplicate_is_matched_only_once():
    # a közelebbi párosul, a másik FP
    detected = [(1.0, 1.2, 64), (1.06, 1.5, 64), (1.5, 2.0, 59), (2.0, 2.5, 64)]
    result = evaluate(REFERENCE, detected)
    assert (result["tp"], result["fp"], result["fn"]) == (3, 1, 0)
    assert result["pairs"][0] == (0, 0)


def test_closest_pair_wins_over_reference_order():
    # a 1.10-es felismert hang a 1.12-es referenciához van közelebb, a 1.0-s referencia FN marad
    reference = [(1.0, 1.1, 64), (1.12, 1.3, 64)]
    detected = [(1.10, 1.3, 64)]
    assert match_notes(reference, detected) == [(1, 0)]


def test_notes_with_same_onset():
    reference = [(1.0, 2.0, 48), (1.0, 2.0, 55), (1.0, 2.0, 60)]
    detected = [(1.02, 2.0, 48), (1.02, 2.0, 55)]
    result = evaluate(reference, detected)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 0, 1)


def test_systematic_shift_counts_only_in_sequence_score():
    detected = [(onset + 0.3, offset + 0.3, midi) for onset, offset, midi in REFERENCE]
    result = evaluate(REFERENCE, detected)
    assert (result["tp"], result["fp"], result["fn"]) == (0, 3, 3)
    expected_midis = [note[2] for note in REFERENCE]
    assert sequence_score([note[2] for note in detected], expected_midis) == {"tp": 3, "fp": 0, "fn": 0}


def test_summary_deviations():
    detected = [(1.02, 1.4, 64), (1.49, 2.1, 59), (2.03, 2.5, 64)]
    summary = summarize([evaluate(REFERENCE, detected)])
    assert summary["onset_abs"] == pytest.approx(0.02)
    assert summary["onset_mean"] == pytest.approx(0.04 / 3)
    assert summary["offset_abs"] == pytest.approx(0.2 / 3)
    assert summary["offset_mean"] == pytest.approx(0.0)


def test_summary_without_matches():
    summary = summarize([evaluate(REFERENCE, [])])
    assert (summary["precision"], summary["recall"], summary["f1"]) == (0.0, 0.0, 0.0)
    assert summary["onset_abs"] is None


def test_aligned_rows_in_time_order():
    detected = [(1.0, 1.5, 64), (1.3, 1.4, 62), (2.0, 2.5, 64)]
    rows = aligned_rows(REFERENCE, detected, evaluate(REFERENCE, detected)["pairs"])
    assert rows == [
        (REFERENCE[0], detected[0]),
        (None, detected[1]),
        (REFERENCE[1], None),
        (REFERENCE[2], detected[2]),
    ]


def test_load_benchmark_file(tmp_path):
    path = tmp_path / "proba_fing-opt_test.txt"
    path.write_text("# tuning: 39 44 49 54 58 63 \t\t\n# idozites: felvetel\nMIDI\tOnset\tDuration\tName\tPositions\n"
                    "64\t1.233\t0.241\tE4\t3:9\n", encoding="utf-8")
    benchmark = load_benchmark_file(path)
    assert benchmark["header"]["idozites"] == "felvetel"
    assert tuning_name(benchmark["open_strings"]) == "D# / Eb"
    assert benchmark["notes"] == [(1.233, 1.474, 64)]


@pytest.mark.parametrize("open_strings, expected", [
    ([40, 45, 50, 55, 59, 64], "E"),
    ([36, 41, 46, 51, 55, 60], "C"),
    ([38, 45, 50, 55, 59, 64], "Drop D"),  # a mély húr ugyanaz, mint a D hangolásé, de a többi húr E
    ([38, 43, 48, 53, 57, 62], "D"),
    ([37, 44, 49, 54, 58, 63], "Drop C# / Db"),
    ([40, 45, 50, 55, 59, 63], "E"),       # ismeretlen hangolás: a legmélyebb húr szerinti standard
    ([38, 45, 50, 55, 57, 62], "D"),       # DADGAD: a legmélyebb húr D, a felismerés D2-től induljon
    ([38, 45, 50, 54, 57, 62], "D"),       # open D
])
def test_tuning_name(open_strings, expected):
    assert tuning_name(open_strings) == expected


def test_load_idmt_annotation(tmp_path):
    path = tmp_path / "proba.xml"
    path.write_text("<instrumentRecording><transcription>"
                    "<event><onsetSec>2.4</onsetSec><pitch>48</pitch><offsetSec>2.8</offsetSec></event>"
                    "<event><onsetSec>1.9</onsetSec><pitch>45</pitch><offsetSec>2.4</offsetSec></event>"
                    "</transcription></instrumentRecording>", encoding="utf-8")
    assert load_idmt_annotation(path) == [(1.9, 2.4, 45), (2.4, 2.8, 48)]


def test_idmt_group():
    assert idmt_group("AR_Lick1_FN") == "mono"
    assert idmt_group("FS_Lick5_KN_Lage2") == "mono"
    assert idmt_group("LP_E1_fret_0-20") == "mono"
    assert idmt_group("AR_Lick12_MN") == "poly"
    assert idmt_group("AR_Lick9_FN_Lage") == "poly"
    assert idmt_group("AR_Lick11_FNVSBHD") is None
    assert idmt_group("AR_Lick1_FVSDN") is None
    assert idmt_group("AR_A_muted5") is None


def test_matching_finds_maximum_number_of_pairs():
    # mohó párosításnál az 1.05-ös hang az 1.00-s referenciát venné el, és csak 1 pár lenne
    reference = [(1.0, 1.1, 64), (1.1, 1.2, 64)]
    detected = [(1.05, 1.1, 64), (0.88, 1.0, 64)]
    assert match_notes(reference, detected) == [(0, 1), (1, 0)]
