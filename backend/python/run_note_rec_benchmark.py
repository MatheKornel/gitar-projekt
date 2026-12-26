# Hangfelismerés benchmark: az audio_files mappa összes felvételén (repo), illetve az IDMT-SMT-Guitar V2 dataset2
# artikulációk nélküli felvételein (idmt) lefut a hangfelismerés, és kiértékeli a szakdolgozat szempontjai szerint
# (note_rec_evaluation.py). A repó felvételei a benchmark fájl "# idozites:" sora alapján:
#   felvetel     - az időpontok a felvételből jelölve: TP = azonos MIDI és legfeljebb 150 ms onset eltérés
#   tab          - a tabulatúra ideális időzítése: csak a hangsorrend számít (LCS)
#   annotalatlan - nincs benchmark fájl: csak az, hogy lefut-e, hány hangot és milyen tempót ad
# Az IDMT felvételek (idmt_mono, idmt_poly) a felvetel csoporthoz hasonlóan, az XML annotációhoz mérve.
import argparse
import contextlib
import io
import sys
import time

from config_paths import ProjectPaths
from guitar_note_freqs import GuitarNoteFreqs
from note_rec_evaluation import (ACCEPTABLE_DEVIATION, MATCH_TOLERANCE, aligned_rows, evaluate, idmt_audio_path,
                                 idmt_dataset_dir, idmt_group, load_benchmark_file, load_idmt_annotation,
                                 precision_recall_f1, sequence_score, summarize, time_difference, tuning_name)
from recognition_pipeline import load_audio, recognize

# adathalmazonként: részletes eredmények, összesítés, CSV mappa (felvételenként egy CSV, nincs verziókezelés alatt)
OUTPUTS = {
    "repo": ("hangfelismeres_benchmark_results.txt", "hangfelismeres_osszesitett.txt", "hangfelismeres_csv"),
    "idmt": ("hangfelismeres_idmt_benchmark_results.txt", "hangfelismeres_idmt_osszesitett.txt", "hangfelismeres_csv/idmt"),
}
KIND_LABELS = {"felvetel": "felvetel idozites", "tab": "tab idozites", "annotalatlan": "annotalatlan",
               "idmt_mono": "IDMT mono", "idmt_poly": "IDMT poly"}
TIMED_KINDS = ("felvetel", "idmt_mono", "idmt_poly")  # ezeknél az időzítés is kiértékelhető
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
TEMPO_TOLERANCE = 0.04  # ennyi relatív eltérésen belül a becsült tempó egyezik a valóssal (vagy annak dupláján, felén)


def note_name(midi):
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


# a fájlnév végi capo jelölés (pl. youthanasia_clean_Capo3): (név a jelölés nélkül, capo bundja), ennek hiányában (név, 0)
def split_capo_suffix(name):
    base, _, suffix = name.rpartition("_")
    if base and suffix.startswith("Capo") and suffix[len("Capo"):].isdigit():
        return base, int(suffix[len("Capo"):])
    return name, 0


def capo_from_file_name(name):
    return split_capo_suffix(name)[1]


# a fájlnév végi hangolás jelölés (pl. diadems_clean_D#, drop hangolásnál valami_clean_DropD), ennek hiányában standard E
# capóval a hangolás jelölés a capo jelölés előtt van (pl. valami_clean_DropD_Capo3)
def tuning_from_file_name(name):
    suffix = split_capo_suffix(name)[0].rsplit("_", 1)[-1]
    for tuning in GuitarNoteFreqs.TUNING_STEPS:
        if suffix in tuning.split(" / "):
            return tuning
    for tuning in GuitarNoteFreqs.DROP_TUNING_STEPS:
        if suffix.startswith("Drop") and suffix[len("Drop"):] in tuning[len("Drop "):].split(" / "):
            return tuning
    return "E"


# a felvétel hangolása az eredményekben, capóval együtt (pl. "E, capo 5")
def tuning_label(case):
    if case["capo"] > 0:
        return f"{case['tuning']}, capo {case['capo']}"
    return case["tuning"]


def tempo_label(real, estimated):
    for ratio, label in ((1, "egyezik"), (2, "dupla"), (0.5, "fele")):
        if abs(estimated / real - ratio) <= TEMPO_TOLERANCE * ratio:
            return label
    return "elter"


def csv_number(value):
    return f"{value:.3f}".replace(".", ",")


def csv_note_cells(note):
    return [note_name(note[2]), csv_number(note[0]), csv_number(note[1])]


# felvétel időzítésnél a referencia és a felismert hangok egymás mellett (mint a szakdolgozat összevető táblázatai),
# egyébként a felismert hangok listája
def csv_rows(case):
    if case["kind"] not in TIMED_KINDS:
        rows = [["MIDI", "Hang", "Onset", "Offset"]]
        for note in case["detected"]:
            rows.append([note[2]] + csv_note_cells(note))
        return rows

    rows = [["Eredeti hang", "Eredeti onset", "Eredeti offset", "Saját hang", "Saját onset", "Saját offset",
             "Onset eltérés", "Offset eltérés", "Jelölés"]]
    for ref, det in aligned_rows(case["reference"], case["detected"], case["evaluation"]["pairs"]):
        if ref is None:
            rows.append(["-"] * 3 + csv_note_cells(det) + ["-", "-", "FP"])
        elif det is None:
            rows.append(csv_note_cells(ref) + ["-"] * 3 + ["-", "-", "FN"])
        else:
            onset_dev = det[0] - ref[0]
            label = "ok" if time_difference(onset_dev, 0) <= ACCEPTABLE_DEVIATION else "nagy"
            rows.append(csv_note_cells(ref) + csv_note_cells(det) + [csv_number(onset_dev), csv_number(det[1] - ref[1]), label])
    return rows


def percent(value):
    return f"{value * 100:.1f}%"


# átlagos eltérés ms-ban: abszolút (előjeles)
def deviation_text(abs_mean, mean):
    if abs_mean is None:
        return "-"
    return f"{abs_mean * 1000:.0f} ({mean * 1000:+.0f})"


# táblázat fix szélességű oszlopokkal, az első oszlop balra, a többi jobbra igazítva
def format_table(headers, rows):
    widths = [max(len(str(row[i])) for row in [headers] + rows) for i in range(len(headers))]
    lines = []
    for row_idx, row in enumerate([headers] + rows):
        cells = [str(row[0]).ljust(widths[0])] + [str(row[i]).rjust(widths[i]) for i in range(1, len(row))]
        lines.append(" | ".join(cells))
        if row_idx == 0:
            lines.append("-" * len(lines[0]))
    return lines


class NoteRecBenchmark:
    def __init__(self, paths):
        self.paths = paths
        self.cases = []

    # az audio_files mappa felvételei (almappák nélkül), mindegyikhez a benchmark fájl, ha van
    def load_repo_cases(self, only=None):
        for audio_path in sorted(self.paths.audio_input_dir.glob("*.wav"), key=lambda p: p.name.lower()):
            name = audio_path.stem
            if only and name != only:
                continue
            case = {"name": name, "dataset": "repo", "audio": audio_path, "kind": "annotalatlan",
                    "tuning": tuning_from_file_name(name), "capo": capo_from_file_name(name)}
            benchmark_path = self.paths.benchmarks_dir / f"{name}_fing-opt_test.txt"
            if benchmark_path.is_file():
                try:
                    benchmark = load_benchmark_file(benchmark_path)
                    tempo = int(benchmark["header"]["tempo"]) if "tempo" in benchmark["header"] else None
                except Exception as e:
                    case["error"] = f"hibas benchmark fajl: {type(e).__name__}: {e}"
                    self.cases.append(case)
                    continue
                case["kind"] = "felvetel" if benchmark["header"].get("idozites") == "felvetel" else "tab"
                # capós felvételnél a "# tuning:" sor a capóval megemelt húrokat adja
                case["tuning"] = tuning_name([midi - case["capo"] for midi in benchmark["open_strings"]])
                case["reference"] = benchmark["notes"]
                if tempo is not None:
                    case["tempo"] = tempo
            self.cases.append(case)

    # az IDMT dataset2 mono és poly felvételei; mind standard E hangolású
    def load_idmt_cases(self, dataset_dir, only=None):
        annotations = sorted((dataset_dir / "dataset2" / "annotation").glob("*.xml"), key=lambda p: p.name.lower())
        for kind in ("idmt_mono", "idmt_poly"):
            for annotation_path in annotations:
                name = annotation_path.stem
                if (only and name != only) or f"idmt_{idmt_group(name)}" != kind:
                    continue
                case = {"name": name, "dataset": "idmt", "audio": idmt_audio_path(dataset_dir, name), "kind": kind,
                        "tuning": "E", "capo": 0}
                try:
                    case["reference"] = load_idmt_annotation(annotation_path)
                except Exception as e:
                    case["error"] = f"hibas annotacio: {type(e).__name__}: {e}"
                self.cases.append(case)

    def run_case(self, case):
        start = time.perf_counter()
        try:
            audio, fs = load_audio(case["audio"])
            with contextlib.redirect_stdout(io.StringIO()):
                recognition = recognize(audio, fs, case["tuning"], case["capo"])
        except Exception as e:
            case["error"] = f"{type(e).__name__}: {e}"
            return
        finally:
            case["runtime"] = time.perf_counter() - start

        detected = [(round(float(n.onset), 4), round(float(n.offset), 4), int(n.midi_note)) for n in recognition.notes]
        case["detected"] = detected
        case["bpm"] = int(recognition.bpm)
        if case["kind"] != "annotalatlan":
            case["sequence"] = sequence_score([n[2] for n in detected], [n[2] for n in case["reference"]])
        if case["kind"] in TIMED_KINDS:
            case["evaluation"] = evaluate(case["reference"], detected)

    # a betöltéskor hibásnak talált felvételeken (benchmark fájl, annotáció) a hangfelismerés nem fut
    def run(self):
        for idx, case in enumerate(self.cases):
            if "error" not in case:
                self.run_case(case)
            status = f"HIBA: {case['error']}" if "error" in case else f"{len(case['detected'])} hang"
            runtime = f" ({case['runtime']:.1f} s)" if "runtime" in case else ""
            print(f"[{idx + 1}/{len(self.cases)}] {case['name']}: {status}{runtime}")

    def has_errors(self):
        return any("error" in case for case in self.cases)

    def group(self, kind):
        return [case for case in self.cases if case["kind"] == kind]

    def datasets(self):
        return [dataset for dataset in OUTPUTS if any(case["dataset"] == dataset for case in self.cases)]

    # a felvétel időzítésű teszt eltérései időrendben: FP, FN és a 100 ms-nál nagyobb onset eltérésű találatok
    def detail_lines(self, case):
        reference = case["reference"]
        detected = case["detected"]
        evaluation = case["evaluation"]
        matched_ref = {r for r, _ in evaluation["pairs"]}
        matched_det = {d for _, d in evaluation["pairs"]}
        events = []
        for r in range(len(reference)):
            if r not in matched_ref:
                onset, _, midi = reference[r]
                events.append((onset, f"  - FN a(z) {r + 1}. hangnal ({note_name(midi)} @{onset:.3f} s)"))
        for d in range(len(detected)):
            if d not in matched_det:
                onset, _, midi = detected[d]
                events.append((onset, f"  - FP a(z) {d + 1}. felismert hangnal ({note_name(midi)} @{onset:.3f} s)"))
        for r, d in evaluation["pairs"]:
            dev = detected[d][0] - reference[r][0]
            if time_difference(dev, 0) > ACCEPTABLE_DEVIATION:
                events.append((reference[r][0], f"  ~ Nagy elteres a(z) {r + 1}. hangnal ({note_name(reference[r][2])}): "
                                                f"Vart @{reference[r][0]:.3f} s | Kapott @{detected[d][0]:.3f} s ({dev * 1000:+.0f} ms)"))
        events.sort(key=lambda event: event[0])
        return [text for _, text in events]

    def case_report(self, case):
        lines = [f"Futtatas: [{case['name']}] ({KIND_LABELS[case['kind']]}, hangolas: {tuning_label(case)})"]
        if "error" in case:
            lines.append(f"  [!] HIBA: {case['error']}")
            return lines

        if case["kind"] == "annotalatlan":
            lines.append(f"  Felismert hangok: {len(case['detected'])}, becsult tempo: {case['bpm']} BPM")
            return lines

        sequence = case["sequence"]
        if case["kind"] in TIMED_KINDS:
            lines += self.detail_lines(case)
            s = summarize([case["evaluation"]])
            lines.append(f"  Eredmeny: TP {s['tp']}, FP {s['fp']}, FN {s['fn']} | Recall {percent(s['recall'])}, "
                         f"Precision {percent(s['precision'])}, F1 {percent(s['f1'])}")
            lines.append(f"  Idozites: {s['acceptable']}/{s['tp']} talalat 100 ms-on belul | atlagos elteres (ms): "
                         f"onset {deviation_text(s['onset_abs'], s['onset_mean'])}, "
                         f"offset {deviation_text(s['offset_abs'], s['offset_mean'])}")
            lines.append(f"  Sorrend alapjan: TP {sequence['tp']}, FP {sequence['fp']}, FN {sequence['fn']}")
        else:
            precision, recall, f1 = precision_recall_f1(sequence["tp"], sequence["fp"], sequence["fn"])
            lines.append(f"  Sorrend alapjan: TP {sequence['tp']}, FP {sequence['fp']}, FN {sequence['fn']} | "
                         f"Recall {percent(recall)}, Precision {percent(precision)}, F1 {percent(f1)}")

        if "tempo" in case:
            lines.append(f"  Tempo: valos {case['tempo']}, becsult {case['bpm']} BPM ({tempo_label(case['tempo'], case['bpm'])})")
        else:
            lines.append(f"  Tempo: becsult {case['bpm']} BPM")
        return lines

    def results_text(self, dataset):
        kinds = ("felvetel", "tab") if dataset == "repo" else ("idmt_mono", "idmt_poly")
        lines = ["--- Hangfelismeres benchmark ---", ""]
        for case in [case for kind in kinds for case in self.group(kind)]:
            lines += self.case_report(case)
            lines.append("")
        return "\n".join(lines)

    def recording_table(self, kind):
        headers = ["Teszt", "Hangok", "TP", "FP", "FN", "Recall", "Precision", "F1", "<=100 ms",
                   "Onset elt.", "Offset elt.", "Sorrend F1", "Tempo"]
        rows = []
        evaluations = []
        sequence_total = {"tp": 0, "fp": 0, "fn": 0}
        for case in self.group(kind):
            if "error" in case:
                rows.append([case["name"], len(case.get("reference", [])), "HIBA"] + [""] * 10)
                continue
            s = summarize([case["evaluation"]])
            evaluations.append(case["evaluation"])
            for key in sequence_total:
                sequence_total[key] += case["sequence"][key]
            tempo = f"{case['tempo']}/{case['bpm']} ({tempo_label(case['tempo'], case['bpm'])})" if "tempo" in case else f"-/{case['bpm']}"
            rows.append([case["name"], len(case["reference"]), s["tp"], s["fp"], s["fn"], percent(s["recall"]),
                         percent(s["precision"]), percent(s["f1"]), s["acceptable"],
                         deviation_text(s["onset_abs"], s["onset_mean"]), deviation_text(s["offset_abs"], s["offset_mean"]),
                         percent(precision_recall_f1(**case["sequence"])[2]), tempo])
        if evaluations:
            s = summarize(evaluations)
            rows.append(["Osszesen", s["tp"] + s["fn"], s["tp"], s["fp"], s["fn"], percent(s["recall"]),
                         percent(s["precision"]), percent(s["f1"]), s["acceptable"],
                         deviation_text(s["onset_abs"], s["onset_mean"]), deviation_text(s["offset_abs"], s["offset_mean"]),
                         percent(precision_recall_f1(**sequence_total)[2]), ""])
        return format_table(headers, rows)

    def tab_table(self):
        headers = ["Teszt", "Hangok", "Felismert", "TP", "FP", "FN", "Recall", "Precision", "F1", "Becsult tempo"]
        rows = []
        total = {"tp": 0, "fp": 0, "fn": 0}
        for case in self.group("tab"):
            if "error" in case:
                rows.append([case["name"], len(case.get("reference", [])), "HIBA"] + [""] * 7)
                continue
            sequence = case["sequence"]
            for key in total:
                total[key] += sequence[key]
            precision, recall, f1 = precision_recall_f1(**sequence)
            rows.append([case["name"], len(case["reference"]), len(case["detected"]), sequence["tp"], sequence["fp"],
                         sequence["fn"], percent(recall), percent(precision), percent(f1), case["bpm"]])
        if total["tp"] + total["fn"]:
            precision, recall, f1 = precision_recall_f1(**total)
            rows.append(["Osszesen", total["tp"] + total["fn"], total["tp"] + total["fp"], total["tp"], total["fp"],
                         total["fn"], percent(recall), percent(precision), percent(f1), ""])
        return format_table(headers, rows)

    def unannotated_table(self):
        headers = ["Felvetel", "Hangolas", "Felismert hangok", "Becsult tempo", "Allapot"]
        rows = []
        for case in self.group("annotalatlan"):
            if "error" in case:
                rows.append([case["name"], tuning_label(case), "", "", f"HIBA: {case['error']}"])
            else:
                rows.append([case["name"], tuning_label(case), len(case["detected"]), case["bpm"], "ok"])
        return format_table(headers, rows)

    def summary_text(self, dataset):
        title = "OSSZESITETT EREDMENYEK" if dataset == "repo" else "IDMT-SMT-GUITAR V2 (dataset2) OSSZESITETT EREDMENYEK"
        lines = [f"HANGFELISMERES BENCHMARK - {title}", "",
                 f"Talalat: azonos MIDI es legfeljebb {MATCH_TOLERANCE * 1000:.0f} ms onset elteres. "
                 "Elteresek: a TP hangok atlagos elterese ms-ban, abszolut (elojeles), pozitiv = keses.", ""]
        if dataset == "repo":
            lines += ["Felvetelbol jelolt idozitesu tesztek"] + self.recording_table("felvetel")
            lines += ["", "Tab idozitesu tesztek (csak a hangsorrend szamit)"] + self.tab_table()
            lines += ["", "Annotalatlan felvetelek"] + self.unannotated_table()
        else:
            lines += ["IDMT mono (Lick1-6 es fret_0-20, artikulaciok nelkul)"] + self.recording_table("idmt_mono")
            lines += ["", "IDMT poly (Lick7-10 es Lick12, artikulaciok nelkul)"] + self.recording_table("idmt_poly")
        return "\n".join(lines) + "\n"

    def save_csv(self, case):
        csv_dir = self.paths.benchmark_results_dir / OUTPUTS[case["dataset"]][2]
        csv_dir.mkdir(parents=True, exist_ok=True)
        path = csv_dir / f"{case['name']}.csv"
        lines = [";".join(str(cell) for cell in row) for row in csv_rows(case)]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
        return path

    def save(self, dataset):
        results_file, summary_file, csv_dir = OUTPUTS[dataset]
        self.paths.benchmark_results_dir.mkdir(parents=True, exist_ok=True)
        (self.paths.benchmark_results_dir / results_file).write_text(self.results_text(dataset), encoding="utf-8")
        (self.paths.benchmark_results_dir / summary_file).write_text(self.summary_text(dataset), encoding="utf-8")

        # a korábbi futások CSV-i törlődnek, így nem maradnak meg az időközben átnevezett felvételek fájljai
        for old_csv in (self.paths.benchmark_results_dir / csv_dir).glob("*.csv"):
            old_csv.unlink()
        for case in self.cases:
            if case["dataset"] == dataset and "error" not in case:
                self.save_csv(case)


def main():
    parser = argparse.ArgumentParser(description="Hangfelismerés benchmark az audio_files mappa és az IDMT adathalmaz felvételein.")
    parser.add_argument("-d", "--dataset", choices=["repo", "idmt", "all"], default="repo",
                        help="repo: az audio_files mappa (alapértelmezett), idmt: IDMT-SMT-Guitar V2 dataset2 "
                             "(IDMT_DATASET_DIR vagy idmt_path.txt), all: mindkettő")
    parser.add_argument("-c", "--case", help="csak ez a felvétel fusson (fájlnév kiterjesztés nélkül), "
                                             "ilyenkor csak a CSV-je készül el, a többi eredményfájl nem íródik felül")
    args = parser.parse_args()

    benchmark = NoteRecBenchmark(ProjectPaths())
    if args.dataset in ("repo", "all"):
        benchmark.load_repo_cases(only=args.case)
    if args.dataset in ("idmt", "all"):
        dataset_dir = idmt_dataset_dir()
        if dataset_dir is None:
            print("[!] Az IDMT adathalmaz nem talalhato (IDMT_DATASET_DIR kornyezeti valtozo vagy idmt_path.txt).")
            if args.dataset == "idmt":
                sys.exit(1)
        else:
            benchmark.load_idmt_cases(dataset_dir, only=args.case)
    if not benchmark.cases:
        print(f"[!] Nincs ilyen felvetel: {args.case}")
        sys.exit(1)

    start = time.perf_counter()
    benchmark.run()
    print(f"\nTeljes futasido: {time.perf_counter() - start:.1f} s\n")

    if args.case:
        for case in benchmark.cases:
            print("\n".join(benchmark.case_report(case)))
            if "error" not in case:
                print(f"\nCSV mentve: {benchmark.save_csv(case)}")
    else:
        for dataset in benchmark.datasets():
            benchmark.save(dataset)
            print(benchmark.summary_text(dataset))

    if benchmark.has_errors():
        print("[!] Legalabb egy felvetelen hibaval allt le a hangfelismeres.")
        sys.exit(1)


if __name__ == "__main__":
    main()
