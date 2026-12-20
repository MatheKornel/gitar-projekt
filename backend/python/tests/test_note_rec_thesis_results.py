# A kiértékelés ellenőrzése a szakdolgozat kézzel kiértékelt tesztjein: ugyanazokra a hanglistákra
# (tests/data/thesis_recognition_cases.json, a tesztek Excel táblázataiból) ugyanazt kell adnia, mint a kézi kiértékelés.
# st, sf: az ST és SF onset detektálás összehasonlítása, sajat: összehasonlítás a meglévő rendszerekkel.
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from note_rec_evaluation import evaluate, summarize

DATA_PATH = Path(__file__).resolve().parent / "data" / "thesis_recognition_cases.json"
CASES = json.loads(DATA_PATH.read_text(encoding="utf-8"))

# (hanganyag, rendszer): TP, FP, FN, átlagos onset eltérés (mp)
ONSET_DETECTION_RESULTS = {
    ("AR_Lick1_FN", "st"): (8, 2, 5, 0.052),
    ("AR_Lick1_FN", "sf"): (13, 0, 0, 0.030),
    ("AR_Lick3_FN", "st"): (12, 1, 1, 0.035),
    ("AR_Lick3_FN", "sf"): (13, 2, 0, 0.028),
    ("AR_Lick12_FN", "st"): (15, 11, 29, 0.041),
    ("AR_Lick12_FN", "sf"): (20, 13, 24, 0.029),
}

# hanganyag: TP, FP, FN, átlagos onset és offset eltérés (mp)
OWN_SYSTEM_RESULTS = {
    "AR_Lick1_FN": (13, 0, 0, 0.031, 0.053),
    "AR_Lick3_FN": (13, 2, 0, 0.028, 0.042),
    "almost_honest_clean": (33, 2, 0, 0.007, 0.019),
    "jotun_clean": (31, 2, 0, 0.009, 0.027),
}


def run(case_name, system):
    return evaluate(CASES[case_name]["reference"], CASES[case_name][system])


@pytest.mark.parametrize("case_name, system", list(ONSET_DETECTION_RESULTS))
def test_onset_detection_comparison(case_name, system):
    tp, fp, fn, onset_abs = ONSET_DETECTION_RESULTS[(case_name, system)]
    summary = summarize([run(case_name, system)])
    assert (summary["tp"], summary["fp"], summary["fn"]) == (tp, fp, fn)
    assert summary["onset_abs"] == pytest.approx(onset_abs, abs=0.001)


@pytest.mark.parametrize("case_name", list(OWN_SYSTEM_RESULTS))
def test_own_system_per_recording(case_name):
    tp, fp, fn, onset_abs, offset_abs = OWN_SYSTEM_RESULTS[case_name]
    summary = summarize([run(case_name, "sajat")])
    assert (summary["tp"], summary["fp"], summary["fn"]) == (tp, fp, fn)
    assert summary["onset_abs"] == pytest.approx(onset_abs, abs=0.001)
    assert summary["offset_abs"] == pytest.approx(offset_abs, abs=0.001)


def test_own_system_total():
    summary = summarize([run(case_name, "sajat") for case_name in OWN_SYSTEM_RESULTS])
    assert summary["recall"] == pytest.approx(1.0)
    assert summary["precision"] == pytest.approx(0.9375)
    assert summary["f1"] == pytest.approx(0.9677, abs=0.0001)
    assert summary["onset_abs"] == pytest.approx(0.014, abs=0.0005)
    assert summary["offset_abs"] == pytest.approx(0.030, abs=0.0005)
