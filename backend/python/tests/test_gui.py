# A GUI (main.py) néhány viselkedésének tesztje ablak megjelenítése nélkül.
import sys
import tkinter as tk
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config_paths import ProjectPaths
from guitar_note_freqs import GuitarNoteFreqs
from main import GuitarProjectApp, fd
from note_event import NoteEvent
from recognition_pipeline import RecognitionResult


# egy hangfelismerés eredménye a megadott hangokkal
def _recognition(notes, tuning="E", capo=0):
    return RecognitionResult(filtered=np.zeros(100), notes=notes, bpm=120, tuning=tuning, capo=capo)


# egyetlen közös alkalmazás a modul összes tesztjéhez: Windowson ha egy folyamat sokszor hoz létre Tk ablakot,
# az időnként "Can't find a usable tk.tcl" hibával elszáll; ezért minden teszt maga állítja be a szükséges állapotot
@pytest.fixture(scope="module")
def app():
    try:
        application = GuitarProjectApp()
    except tk.TclError as e:
        pytest.skip(f"nincs elérhető grafikus felület (Tk): {e}")
    application.root.withdraw()  # az ablak ne jelenjen meg
    yield application
    application.root.destroy()


def test_refresh_ui_does_not_create_new_widgets(app):
    widget_count = len(app.root.winfo_children())
    for recognition in (None, _recognition([NoteEvent(0.0, 0.5, 440.0)]), None):
        app.recognition = recognition
        app.refresh_ui()
    assert len(app.root.winfo_children()) == widget_count


def test_refresh_ui_updates_status_texts(app):
    app.original_audio = None
    app.recognition = _recognition([NoteEvent(0.0, 0.5, 440.0)])
    app.refresh_ui()
    assert app.note_rec_status_label.cget("text") == "Hangfelismerés: kész"
    assert app.loaded_file_label.cget("text") == "Betöltött fájl: nincs"


def test_status_text_without_recognized_notes(app):
    for recognition in (None, _recognition([])):
        app.recognition = recognition
        app.refresh_ui()
        assert app.note_rec_status_label.cget("text") == "Hangfelismerés: nincs"


# új fájl betöltésekor az előző fájl eredménye törlődik (korábban a spektrogram az előző fájlé maradt)
def test_file_load_clears_previous_recognition(app, tmp_path, monkeypatch):
    path = tmp_path / "uj_fajl.wav"
    sf.write(path, np.zeros(1000), 44100)
    monkeypatch.setattr(fd, "askopenfilename", lambda **kwargs: str(path))
    shown = []
    monkeypatch.setattr("main.Spectrogram", lambda *args: shown.append(args))

    app.recognition = _recognition([NoteEvent(0.0, 0.5, 440.0)])
    app.file_load()
    assert app.recognition is None
    assert app.note_rec_status_label.cget("text") == "Hangfelismerés: nincs"
    app.show_spectrogram()
    assert shown == []


def test_tuning_list_has_standard_and_drop_tunings(app):
    values = list(app.tunings_combobox.cget("values"))
    assert values == GuitarNoteFreqs.tuning_names()
    assert values[0] == "E" and "Drop D" in values


def test_capo_list_and_default(app):
    assert list(app.capo_combobox.cget("values")) == ["Nincs"] + [str(fret) for fret in range(1, 13)]
    app.capo_combobox.current(0)
    assert app.capo_combobox.get() == "Nincs"
    assert app._read_capo() == 0  # alapértelmezetten nincs capo
    app.capo_combobox.set("5")
    assert app._read_capo() == 5
    app.capo_combobox.current(0)


@pytest.mark.parametrize("text, expected", [("120", 120), (" 95 ", 95), ("abc", None), ("", None), ("12.5", None), ("0", None), ("-40", None)])
def test_read_bpm(app, text, expected):
    app.bpm_entry.delete(0, tk.END)
    app.bpm_entry.insert(0, text)
    assert app._read_bpm() == expected


def test_save_midi_with_invalid_bpm_does_not_crash(app, tmp_path):
    app.recognition = _recognition([NoteEvent(0.0, 0.5, 440.0)])
    app.original_filepath = str(tmp_path / "proba_gui_teszt.wav")
    app.bpm_entry.delete(0, tk.END)
    app.bpm_entry.insert(0, "abc")
    app.save_midi()  # korábban itt ValueError kivétel keletkezett
    assert not app.paths.output_path("proba_gui_teszt.mid", kind="midi").exists()


# a hangolás vagy a capo a hangfelismerés után átállítva: az export a hangfelismerés beállításaival készül
# (ehhez tartoznak a lefogások), és figyelmeztet
def test_export_uses_note_rec_settings(app, tmp_path, capsys):
    original_paths = app.paths
    app.paths = ProjectPaths(repo_root=str(tmp_path))
    try:
        note = NoteEvent(0.0, 0.5, 440.0 * 2 ** ((47 - 69) / 12))  # B2: Drop D, capo 3 mellett a 6. húr 6. bundja
        note.opt_string_num, note.opt_fret_num = 6, 6
        app.recognition = _recognition([note], tuning="Drop D", capo=3)
        app.original_filepath = str(tmp_path / "proba_gui_capo.wav")
        app.bpm_entry.delete(0, tk.END)
        app.bpm_entry.insert(0, "120")
        app.tunings_combobox.current(0)
        app.capo_combobox.set("5")

        app.save_musicxml()
        assert "Figyelem: a hangfelismerés Drop D hangolással, 3. bundon lévő capóval futott" in capsys.readouterr().out
        root = ET.parse(app.paths.output_path("proba_gui_capo.musicxml", kind="musicxml")).getroot()
        staff_details = root.find("part/measure/attributes/staff-details")
        assert staff_details.findtext("capo") == "3"
        assert staff_details.find("staff-tuning").findtext("tuning-step") == "D"
    finally:
        app.paths = original_paths
        app.capo_combobox.current(0)


def test_no_warning_when_settings_unchanged(app, capsys):
    app.recognition = _recognition([])
    app.tunings_combobox.current(0)
    app.capo_combobox.current(0)
    app._warn_if_settings_changed()
    assert capsys.readouterr().out == ""
