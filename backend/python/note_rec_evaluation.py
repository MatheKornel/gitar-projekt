# A hangfelismerés kiértékelése egy referencia hanglistához (benchmark fájl vagy IDMT annotáció) képest.
# Egy hang: (onset, offset, MIDI), az időpontok másodpercben.
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from config_paths import ProjectPaths
from guitar_note_freqs import GuitarNoteFreqs

MATCH_TOLERANCE = 0.150       # ennél nagyobb onset eltérésnél nem találat (mp)
ACCEPTABLE_DEVIATION = 0.100  # eddig az eltérésig elfogadható a találat időzítése (mp)

PATHS = ProjectPaths()
IDMT_PATH_FILE = PATHS.repo_root / "idmt_path.txt"
IDMT_LICK_RE = re.compile(r"^[A-Z]+_Lick(\d+)_[FKM]N(_Lage2?)?$")  # a lickek artikulációk nélküli változatai
IDMT_FRET_RE = re.compile(r"^[A-Z]+_[A-Z]+\d?_fret_0-20$")         # egy húron a 0-20. bund
IDMT_MONO_LICKS = {1, 2, 3, 4, 5, 6}
IDMT_POLY_LICKS = {7, 8, 9, 10, 12}  # a Lick11 csak artikulációkkal van meg


# az IDMT-SMT-Guitar V2 adathalmaz helye: IDMT_DATASET_DIR környezeti változó, vagy a repó gyökerében az idmt_path.txt
def idmt_dataset_dir():
    path = os.environ.get("IDMT_DATASET_DIR")
    if not path and IDMT_PATH_FILE.is_file():
        for line in IDMT_PATH_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip().strip('"')
            if line and not line.startswith("#"):
                path = line
                break
    if path and Path(path).is_dir():
        return Path(path)
    return None


def idmt_audio_path(dataset_dir, name):
    return dataset_dir / "dataset2" / "audio" / f"{name}.wav"


def idmt_annotation_path(dataset_dir, name):
    return dataset_dir / "dataset2" / "annotation" / f"{name}.xml"


# az IDMT dataset2 felvétel csoportja: "mono", "poly", vagy None, ha kimarad (artikulációk)
def idmt_group(name):
    if IDMT_FRET_RE.match(name):
        return "mono"
    match = IDMT_LICK_RE.match(name)
    if match and int(match.group(1)) in IDMT_MONO_LICKS:
        return "mono"
    if match and int(match.group(1)) in IDMT_POLY_LICKS:
        return "poly"
    return None


# a hangolás neve a 6 üres húr alapján (standard vagy drop)
# más hangolásnál (pl. DADGAD) a legmélyebb húr szerinti standard hangolás, hogy a felismerés a legmélyebb hangtól induljon;
# ha ilyen sincs, standard E
def tuning_name(open_strings):
    for name in GuitarNoteFreqs.tuning_names():
        if GuitarNoteFreqs.open_string_midis(name) == list(open_strings):
            return name
    for name in GuitarNoteFreqs.TUNING_STEPS:
        if GuitarNoteFreqs.open_string_midis(name)[0] == min(open_strings):
            return name
    return "E"


# benchmark fájl (benchmarks/*_fing-opt_test.txt): a "# kulcs: érték" fejlécsorok és a hangok
def load_benchmark_file(file_path):
    header = {}
    notes = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#"):
                key, separator, value = line[1:].partition(":")
                if separator:
                    header[key.strip()] = value.strip()
                continue
            if not line or line.startswith("MIDI"):
                continue
            parts = line.split()
            onset = float(parts[1])
            notes.append((onset, round(onset + float(parts[2]), 4), int(parts[0])))

    open_strings = list(GuitarNoteFreqs.STANDARD_TUNING_MIDI)
    if "tuning" in header:
        open_strings = [int(v) for v in header["tuning"].split()]
    return {"header": header, "open_strings": open_strings, "notes": notes}


# IDMT annotáció (XML) hangjai onset szerint rendezve
def load_idmt_annotation(xml_path):
    notes = []
    for event in ET.parse(xml_path).getroot().iter("event"):
        onset = float(event.findtext("onsetSec"))
        offset = float(event.findtext("offsetSec"))
        notes.append((onset, offset, int(event.findtext("pitch"))))
    notes.sort()
    return notes


# a lebegőpontos hiba miatt pl. 1.383 - 1.233 = 0.15000000000000013 lenne, ezért kerekítünk
def time_difference(a, b):
    return round(abs(a - b), 6)


# referencia és felismert hangok párosítása: azonos MIDI és legfeljebb MATCH_TOLERANCE onset eltérés, egy hang csak
# egy párban lehet; a lehető legtöbb pár, ezen belül a legkisebb összes onset eltérés
# visszaad: (referencia index, felismert index) párok a referencia sorrendjében
def match_notes(reference, detected):
    pairs = []
    for midi in {note[2] for note in reference} & {note[2] for note in detected}:
        ref_idx = [r for r in range(len(reference)) if reference[r][2] == midi]
        det_idx = [d for d in range(len(detected)) if detected[d][2] == midi]

        # a tűrésen kívüli pár költsége nagyobb, mint az összes tűrésen belüli együtt, így előbb a párok száma maximális
        invalid_cost = MATCH_TOLERANCE * (min(len(ref_idx), len(det_idx)) + 1)
        cost = np.full((len(ref_idx), len(det_idx)), invalid_cost)
        for i in range(len(ref_idx)):
            for j in range(len(det_idx)):
                diff = time_difference(reference[ref_idx[i]][0], detected[det_idx[j]][0])
                if diff <= MATCH_TOLERANCE:
                    cost[i, j] = diff

        rows, cols = linear_sum_assignment(cost)
        for i, j in zip(rows, cols):
            if cost[i, j] < invalid_cost:
                pairs.append((ref_idx[i], det_idx[j]))
    pairs.sort()
    return pairs


# egy hanganyag kiértékelése; az eltérések előjelesek (felismert - referencia), pozitív = késik
def evaluate(reference, detected):
    pairs = match_notes(reference, detected)
    return {
        "tp": len(pairs),
        "fp": len(detected) - len(pairs),
        "fn": len(reference) - len(pairs),
        "onset_devs": [detected[d][0] - reference[r][0] for r, d in pairs],
        "offset_devs": [detected[d][1] - reference[r][1] for r, d in pairs],
        "pairs": pairs,
    }


def precision_recall_f1(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def mean(values):
    return sum(values) / len(values) if values else None


# több hanganyag (vagy egy) kiértékelésének összesítése; az átlagos eltérések a TP hangokra vonatkoznak
def summarize(results):
    tp = sum(r["tp"] for r in results)
    fp = sum(r["fp"] for r in results)
    fn = sum(r["fn"] for r in results)
    onset_devs = [dev for r in results for dev in r["onset_devs"]]
    offset_devs = [dev for r in results for dev in r["offset_devs"]]
    precision, recall, f1 = precision_recall_f1(tp, fp, fn)
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "acceptable": sum(1 for dev in onset_devs if time_difference(dev, 0) <= ACCEPTABLE_DEVIATION),
        "onset_abs": mean([abs(dev) for dev in onset_devs]),
        "onset_mean": mean(onset_devs),
        "offset_abs": mean([abs(dev) for dev in offset_devs]),
        "offset_mean": mean(offset_devs),
    }


# a hangok időrendben egymás mellé állítva: (referencia hang, felismert hang), FN esetén a felismert,
# FP esetén a referencia oldal None
def aligned_rows(reference, detected, pairs):
    rows = []
    matched_ref = set()
    matched_det = set()
    for r, d in pairs:
        rows.append((reference[r][0], 0, reference[r], detected[d]))
        matched_ref.add(r)
        matched_det.add(d)
    for r in range(len(reference)):
        if r not in matched_ref:
            rows.append((reference[r][0], 0, reference[r], None))
    for d in range(len(detected)):
        if d not in matched_det:
            rows.append((detected[d][0], 1, None, detected[d]))
    rows.sort(key=lambda row: (row[0], row[1]))
    return [(row[2], row[3]) for row in rows]


# a felismert és a várt hangmagasság-sorozat párosítása (leghosszabb közös részsorozat), az időzítés nem számít
# TP: párosított hang, FP: felismert, de nem párosított, FN: várt, de nem párosított
def sequence_score(detected_midis, expected_midis):
    rows = len(detected_midis) + 1
    cols = len(expected_midis) + 1
    lcs = [[0] * cols for _ in range(rows)]
    for i in range(1, rows):
        for j in range(1, cols):
            if detected_midis[i - 1] == expected_midis[j - 1]:
                lcs[i][j] = lcs[i - 1][j - 1] + 1
            else:
                lcs[i][j] = max(lcs[i - 1][j], lcs[i][j - 1])
    tp = lcs[rows - 1][cols - 1]
    return {"tp": tp, "fp": len(detected_midis) - tp, "fn": len(expected_midis) - tp}
