# A hangfelismerés benchmark szkript (run_note_rec_benchmark.py) segédfüggvényeinek tesztjei.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config_paths import ProjectPaths
from note_rec_evaluation import evaluate
from run_note_rec_benchmark import (NoteRecBenchmark, capo_from_file_name, csv_rows, format_table, note_name, tempo_label,
                                    tuning_from_file_name, tuning_label)


def test_tuning_from_file_name():
    assert tuning_from_file_name("diadems_clean_D#") == "D# / Eb"
    assert tuning_from_file_name("sajat2_clean_C#") == "C# / Db"
    assert tuning_from_file_name("embody_the_invisible_clean_C") == "C"
    assert tuning_from_file_name("wasted_years_clean") == "E"
    assert tuning_from_file_name("e24") == "E"
    assert tuning_from_file_name("valami_clean_DropD") == "Drop D"
    assert tuning_from_file_name("valami_clean_DropC#") == "Drop C# / Db"
    assert tuning_from_file_name("valami_clean_DropDb") == "Drop C# / Db"
    assert tuning_from_file_name("valami_clean_Drop") == "E"
    assert tuning_from_file_name("youthanasia_clean_Capo3") == "E"
    assert tuning_from_file_name("valami_clean_DropD_Capo3") == "Drop D"
    assert tuning_from_file_name("valami_clean_D#_Capo2") == "D# / Eb"


def test_capo_from_file_name():
    assert capo_from_file_name("youthanasia_clean_Capo3") == 3
    assert capo_from_file_name("breaking_the_law_clean_Capo5") == 5
    assert capo_from_file_name("valami_clean_DropD_Capo12") == 12
    assert capo_from_file_name("wasted_years_clean") == 0
    assert capo_from_file_name("valami_clean_Capo") == 0
    assert capo_from_file_name("Capo3") == 0  # csak a név végi jelölés számít


def test_tuning_label():
    assert tuning_label({"tuning": "E", "capo": 0}) == "E"
    assert tuning_label({"tuning": "Drop D", "capo": 3}) == "Drop D, capo 3"


def test_tempo_label():
    assert tempo_label(125, 125) == "egyezik"
    assert tempo_label(72, 144) == "dupla"
    assert tempo_label(120, 61) == "fele"
    assert tempo_label(125, 144) == "elter"


def test_note_name():
    assert note_name(40) == "E2"
    assert note_name(66) == "F#4"


def test_format_table_aligns_columns():
    lines = format_table(["Teszt", "TP"], [["jotun_clean", 31], ["a", 5]])
    assert lines[0] == "Teszt       | TP"
    assert lines[2] == "jotun_clean | 31"
    assert lines[3] == "a           |  5"


def test_detail_lines_in_time_order():
    reference = [(1.0, 1.5, 64), (1.5, 2.0, 59), (2.0, 2.5, 64)]
    detected = [(1.12, 1.5, 64), (1.6, 2.0, 60), (2.0, 2.5, 64)]
    case = {"reference": reference, "detected": detected, "evaluation": evaluate(reference, detected)}
    lines = NoteRecBenchmark(ProjectPaths()).detail_lines(case)
    assert lines == [
        "  ~ Nagy elteres a(z) 1. hangnal (E4): Vart @1.000 s | Kapott @1.120 s (+120 ms)",
        "  - FN a(z) 2. hangnal (B3 @1.500 s)",
        "  - FP a(z) 2. felismert hangnal (C4 @1.600 s)",
    ]


def test_csv_rows_for_recording_timing():
    reference = [(1.0, 1.5, 64), (1.5, 2.0, 59)]
    detected = [(1.009, 1.48, 64), (1.3, 1.4, 62)]
    case = {"kind": "felvetel", "reference": reference, "detected": detected,
            "evaluation": evaluate(reference, detected)}
    assert csv_rows(case)[1:] == [
        ["E4", "1,000", "1,500", "E4", "1,009", "1,480", "0,009", "-0,020", "ok"],
        ["-", "-", "-", "D4", "1,300", "1,400", "-", "-", "FP"],
        ["B3", "1,500", "2,000", "-", "-", "-", "-", "-", "FN"],
    ]


def test_csv_rows_without_recording_timing():
    case = {"kind": "annotalatlan", "detected": [(1.2422, 1.451, 64)]}
    assert csv_rows(case) == [["MIDI", "Hang", "Onset", "Offset"], [64, "E4", "1,242", "1,451"]]


def test_failed_recognition_is_reported_not_raised(tmp_path):
    broken = tmp_path / "hibas.wav"
    broken.write_bytes(b"nem wav")
    benchmark = NoteRecBenchmark(ProjectPaths())
    benchmark.cases = [
        {"name": "hibas", "dataset": "repo", "audio": broken, "kind": "annotalatlan", "tuning": "E", "capo": 0},
        {"name": "hibas_felvetel", "dataset": "repo", "audio": broken, "kind": "felvetel", "tuning": "E", "capo": 0,
         "reference": [(1.0, 1.5, 64)]},
    ]
    benchmark.run()
    assert benchmark.has_errors()
    assert "HIBA" in benchmark.summary_text("repo")
    assert "[!] HIBA" in benchmark.results_text("repo")


def test_broken_benchmark_files_are_reported_not_raised(tmp_path):
    paths = ProjectPaths(repo_root=str(tmp_path))
    paths.audio_input_dir.mkdir()
    paths.benchmarks_dir.mkdir()
    for name, content in (("rovid_sor", "MIDI\tOnset\tDuration\n64\t1.2\n"),
                          ("rossz_tempo", "# tempo: 119.5\nMIDI\tOnset\tDuration\n64\t1.2\t0.3\n")):
        (paths.audio_input_dir / f"{name}.wav").write_bytes(b"")
        (paths.benchmarks_dir / f"{name}_fing-opt_test.txt").write_text(content, encoding="utf-8")
    annotation_dir = tmp_path / "idmt" / "dataset2" / "annotation"
    annotation_dir.mkdir(parents=True)
    (annotation_dir / "AR_Lick1_FN.xml").write_text("<r><event><onsetSec>1.0</onsetSec><pitch>45</pitch></event></r>",
                                                    encoding="utf-8")

    benchmark = NoteRecBenchmark(paths)
    benchmark.load_repo_cases()
    benchmark.load_idmt_cases(tmp_path / "idmt")
    assert len(benchmark.cases) == 3
    assert all("error" in case for case in benchmark.cases)

    benchmark.run()
    assert "HIBA" in benchmark.summary_text("repo")
    assert "HIBA" in benchmark.summary_text("idmt")


# capós felvétel benchmark fájljában a "# tuning:" sor a capóval megemelt húrokat adja (ehhez méri az ujjrend benchmark a lefogásokat),
# a hangfelismerés a capo nélküli hangolással és a fájlnév szerinti capóval fut
def test_capo_recording_with_benchmark_file(tmp_path):
    paths = ProjectPaths(repo_root=str(tmp_path))
    paths.audio_input_dir.mkdir()
    paths.benchmarks_dir.mkdir()
    for name, tuning in (("dal_clean_D_Capo2", "40 45 50 55 59 64"), ("dal_clean_DropD_Capo2", "40 47 52 57 61 66")):
        (paths.audio_input_dir / f"{name}.wav").write_bytes(b"")
        (paths.benchmarks_dir / f"{name}_fing-opt_test.txt").write_text(
            f"# tuning: {tuning}\n# idozites: tab\nMIDI\tOnset\tDuration\tName\tPositions\n40\t0\t0.5\tE2\t0:0\n", encoding="utf-8")

    benchmark = NoteRecBenchmark(paths)
    benchmark.load_repo_cases()
    assert [(case["tuning"], case["capo"]) for case in benchmark.cases] == [("D", 2), ("Drop D", 2)]
