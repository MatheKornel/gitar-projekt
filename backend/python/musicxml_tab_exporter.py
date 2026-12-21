import copy
import re

from music21 import articulations, clef, duration, instrument, metadata, note, pitch, stream, tempo
from music21.meter.base import TimeSignature

from config_parameters import ProjectConfig
from config_paths import ProjectPaths
from guitar_note_freqs import GuitarNoteFreqs
from quantizing import Quantizing


# a hangolás MusicXML formában: <staff-tuning line="1"> a legalsó vonal, vagyis a 6. (vastag) húr
# capóval a hangolás a capo nélküli marad, utána a <capo> elem: a hangmagasság = hangolás + capo + bund
# (a music21 ezt nem írja ki, ezért utólag kerül a fájlba)
def _staff_details_xml(tuning_midi, capo=0):
    lines = ["<staff-details>", f"<staff-lines>{len(tuning_midi)}</staff-lines>"]
    for line, midi in enumerate(tuning_midi, start=1):
        p = pitch.Pitch(midi=midi)
        if p.alter < 0:
            p = p.getEnharmonic()  # egységesen keresztes nevek (pl. D#)
        alter = f"<tuning-alter>{int(p.alter)}</tuning-alter>" if p.alter else ""
        lines.append(f'<staff-tuning line="{line}"><tuning-step>{p.step}</tuning-step>{alter}<tuning-octave>{p.octave}</tuning-octave></staff-tuning>')
    if capo > 0:
        lines.append(f"<capo>{capo}</capo>")
    lines.append("</staff-details>")
    return "".join(lines)

# a music21 a kötéssel folytatott hangrészekről (ütemhatár, összetett hossz) elhagyja a húrt és a bundot,
# ezért ezek az első rész jelölését kapják meg (különben a Guitar Pro más húrra is tehetné őket)
def _copy_positions_to_tied_notes(final_part):
    last_marks = []
    for n in final_part.recurse().notes:
        if n.tie is not None and n.tie.type in ("stop", "continue") and not n.articulations:
            n.articulations.extend(copy.deepcopy(last_marks))
        last_marks = [a for a in n.articulations if isinstance(a, (articulations.StringIndication, articulations.FretIndication))]


# tabulatúra exportálása MusicXML fájlba --> hangonként a húr és a bund az ujjrend optimalizálás eredménye
class MusicXmlTabExporter:
    def __init__(self, audio_tempo=120, paths=None, config=None):
        self.sec_per_beat = 60 / audio_tempo
        self.audio_tempo = audio_tempo
        self.paths = paths or ProjectPaths()
        self.config = config or ProjectConfig()

    # capo: hányadik bundon van a capo (0 = nincs), a húr és a bund az ujjrend optimalizálás szerint a capóhoz képest értendő
    def create_musicxml(self, notes, file_basename="output", tuning="E", capo=0):
        tuning_midi = GuitarNoteFreqs.open_string_midis(tuning)
        part = stream.Part()
        part.insert(0, instrument.ElectricGuitar())

        part.append(TimeSignature(self.config.default_time_signature))
        part.append(tempo.MetronomeMark(number=self.audio_tempo))
        part.append(clef.TabClef())

        quantizer = Quantizing(notes)
        current_beat = 0.0
        for i, note_event in enumerate(notes):
            quant_onset, quant_offset = quantizer.quantize(note_event, i, self.sec_per_beat)

            rest_duration = quant_onset - current_beat
            if rest_duration > 0:
                rest = note.Rest(quarterLength=rest_duration)
                part.append(rest)

            n = note.Note()
            n.pitch.midi = note_event.midi_note  # a valódi hangmagasság, a húr és a bund ehhez tartozik
            note_duration = quant_offset - quant_onset
            n.duration = duration.Duration(quarterLength=note_duration)

            # húr és bund, ha az ujjrend optimalizálás már lefutott
            if note_event.opt_string_num is not None and note_event.opt_fret_num is not None:
                n.articulations.append(articulations.StringIndication(note_event.opt_string_num))
                n.articulations.append(articulations.FretIndication(note_event.opt_fret_num))
            part.append(n)
            current_beat = quant_offset

        final_part = part.makeNotation()  # ütemekre bontás és kötések
        final_part.splitAtDurations(recurse=True)  # az összetett hosszú hangok (pl. 1,25 negyed) kötött részekre bontása
        _copy_positions_to_tied_notes(final_part)

        score = stream.Score()
        score.metadata = metadata.Metadata(title=file_basename)
        score.insert(0, final_part)

        output_path = self.paths.output_path(f"{file_basename}.musicxml", kind="musicxml")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            score.write("musicxml", fp=str(output_path))

            xml = output_path.read_text(encoding="utf-8")
            xml = xml.replace("</clef>", "</clef>" + _staff_details_xml(tuning_midi, capo), 1)  # a TAB kulcs után a hangolás
            xml = re.sub(r'\s*<creator type="composer">Music21</creator>', "", xml)  # a music21 alapértelmezett szerzője
            # a sáv hangereje (0-100): enélkül a Guitar Pro néma sávval nyitja meg a fájlt, a music21 ezt nem írja ki
            xml = xml.replace("</midi-program>", "</midi-program>\n        <volume>100</volume>", 1)
            output_path.write_text(xml, encoding="utf-8")

            print(f"MusicXML fájl sikeresen elmentve: {output_path}")
            return output_path
        except Exception as e:
            print(f"Hiba a MusicXML fájl mentésekor: {e}")
            return None
