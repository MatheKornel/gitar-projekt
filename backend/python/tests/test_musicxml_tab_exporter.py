# A MusicXML tabulatúra export tesztje: a húr, a bund és a hangolás bekerül-e a fájlba (ezek alapján rakja ki a Guitar Pro a hangokat).
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config_paths import ProjectPaths
from musicxml_tab_exporter import MusicXmlTabExporter
from note_event import NoteEvent


# egy felismert hang a MIDI számából, opcionálisan az optimalizált húrral és bunddal
def _note(midi, onset, offset, string_num=None, fret=None):
    note_event = NoteEvent(onset, offset, 440.0 * 2 ** ((midi - 69) / 12))
    note_event.opt_string_num = string_num
    note_event.opt_fret_num = fret
    return note_event


def _export(tmp_path, notes, tuning="E", capo=0):
    paths = ProjectPaths(repo_root=str(tmp_path))
    exporter = MusicXmlTabExporter(audio_tempo=60, paths=paths)  # 60 BPM: 1 másodperc = 1 negyed
    output_path = exporter.create_musicxml(notes, file_basename="proba", tuning=tuning, capo=capo)
    assert output_path == paths.output_path("proba.musicxml", kind="musicxml")
    return output_path, ET.parse(output_path).getroot()


# a hangjegyek (szünetek nélkül) sorrendben: (hangnév, kötés típusa, húr, bund)
def _tab_notes(root):
    result = []
    for n in root.iter("note"):
        if n.find("rest") is not None:
            continue
        step = n.findtext("pitch/step") + n.findtext("pitch/octave")
        tie = n.find("tie")
        string_num = n.findtext("notations/technical/string")
        fret = n.findtext("notations/technical/fret")
        result.append((step, tie.get("type") if tie is not None else None, string_num and int(string_num), fret and int(fret)))
    return result


def test_string_and_fret_follow_optimization(tmp_path):
    # szándékosan nem a legalacsonyabb fekvés: E húr 7, A húr 10, D húr 9, G húr 9
    notes = [_note(47, 0.0, 1.0, 6, 7), _note(55, 1.0, 2.0, 5, 10), _note(59, 2.0, 3.0, 4, 9), _note(64, 3.0, 4.0, 3, 9)]
    _, root = _export(tmp_path, notes)
    assert _tab_notes(root) == [("B2", None, 6, 7), ("G3", None, 5, 10), ("B3", None, 4, 9), ("E4", None, 3, 9)]
    assert root.find("part/measure/attributes/clef/sign").text == "TAB"


def test_tuning_is_written(tmp_path):
    _, root = _export(tmp_path, [_note(41, 0.0, 1.0, 6, 3)], tuning="D")
    staff_details = root.find("part/measure/attributes/staff-details")
    assert staff_details.findtext("staff-lines") == "6"
    tuning = [(t.get("line"), t.findtext("tuning-step"), t.findtext("tuning-alter"), t.findtext("tuning-octave")) for t in staff_details.findall("staff-tuning")]
    assert tuning == [("1", "D", None, "2"), ("2", "G", None, "2"), ("3", "C", None, "3"), ("4", "F", None, "3"), ("5", "A", None, "3"), ("6", "D", None, "4")]


def test_sharp_tuning_has_alter(tmp_path):
    _, root = _export(tmp_path, [_note(39, 0.0, 1.0, 6, 0)], tuning="D# / Eb")
    first_string = root.find("part/measure/attributes/staff-details/staff-tuning")
    assert (first_string.findtext("tuning-step"), first_string.findtext("tuning-alter"), first_string.findtext("tuning-octave")) == ("D", "1", "2")


def test_drop_tuning_lowers_only_the_thickest_string(tmp_path):
    # Drop D: mély D húr (D2), a többi húr standard E; a D2 hang a 6. húr üresen
    _, root = _export(tmp_path, [_note(38, 0.0, 1.0, 6, 0)], tuning="Drop D")
    staff_details = root.find("part/measure/attributes/staff-details")
    tuning = [(t.findtext("tuning-step"), t.findtext("tuning-octave")) for t in staff_details.findall("staff-tuning")]
    assert tuning == [("D", "2"), ("A", "2"), ("D", "3"), ("G", "3"), ("B", "3"), ("E", "4")]
    assert _tab_notes(root) == [("D2", None, 6, 0)]


def test_capo_is_written_after_tuning(tmp_path):
    # capo a 2. bundon: a hangolás a capo nélküli E, a bund a capóhoz képest (B2 a 6. húron: 40 + 2 + 5)
    _, root = _export(tmp_path, [_note(47, 0.0, 1.0, 6, 5)], capo=2)
    staff_details = root.find("part/measure/attributes/staff-details")
    assert [child.tag for child in staff_details][-2:] == ["staff-tuning", "capo"]
    assert staff_details.findtext("capo") == "2"
    assert staff_details.find("staff-tuning").findtext("tuning-step") == "E"
    assert _tab_notes(root) == [("B2", None, 6, 5)]


def test_without_capo_no_capo_element(tmp_path):
    _, root = _export(tmp_path, [_note(47, 0.0, 1.0, 6, 7)])
    assert root.find("part/measure/attributes/staff-details/capo") is None


def test_tied_parts_keep_string_and_fret(tmp_path):
    # az első hang átlóg az ütemhatáron (3. negyedtől 2 negyed), a második 1,25 negyed hosszú: mindkettő kötött részekre bomlik
    notes = [_note(50, 2.0, 4.5, 4, 12), _note(57, 5.0, 6.25, 3, 14)]
    _, root = _export(tmp_path, notes)
    tab_notes = _tab_notes(root)
    assert [tie for _, tie, _, _ in tab_notes] == ["start", "stop", "start", "stop"]
    assert [(s, f) for _, _, s, f in tab_notes] == [(4, 12), (4, 12), (3, 14), (3, 14)]


def test_notes_on_same_grid_point_do_not_shift_later_notes(tmp_path):
    # az első két hang ugyanarra a grid pontra esik, a harmadik ettől még a 2. ütem elején marad
    notes = [_note(64, 0.0, 0.06), _note(65, 0.08, 0.9), _note(67, 4.0, 5.0)]
    _, root = _export(tmp_path, notes)
    second_measure = root.findall("part/measure")[1]
    first_note = second_measure.find("note")
    assert first_note.find("rest") is None
    assert first_note.findtext("pitch/step") == "G"


def test_without_optimization_no_string_and_fret(tmp_path):
    _, root = _export(tmp_path, [_note(64, 0.0, 1.0), _note(67, 1.0, 2.0)])
    assert root.find(".//technical") is None
    assert root.find("part/measure/attributes/staff-details") is not None


def test_track_volume_is_written(tmp_path):
    # hangerő nélkül a Guitar Pro néma sávval nyitja meg a fájlt
    _, root = _export(tmp_path, [_note(64, 0.0, 1.0, 1, 0)])
    assert root.findtext("part-list/score-part/midi-instrument/volume") == "100"


def test_title_without_music21_composer(tmp_path):
    output_path, root = _export(tmp_path, [_note(64, 0.0, 1.0, 1, 0)])
    assert root.findtext("movement-title") == "proba"
    assert "Music21" not in output_path.read_text(encoding="utf-8")
