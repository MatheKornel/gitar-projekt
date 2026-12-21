from collections import deque

class GuitarNoteFreqs:
    TUNING_STEPS = {
                    "E": 0, "D# / Eb": 1, "D": 2, "C# / Db": 3,
                    "C": 4, "B": 5, "A# / Bb": 6, "A": 7,
                    "G# / Ab": 8, "G": 9, "F# / Gb": 10, "F": 11,
                    "Mély E": 12  # egy oktávval a standard E alatt
                    }

    DROP_TUNING_STEPS = {
                    "Drop D": 0, "Drop C# / Db": 1, "Drop C": 2, "Drop B": 3,
                    "Drop A# / Bb": 4, "Drop A": 5, "Drop G# / Ab": 6, "Drop G": 7,
                    "Drop F# / Gb": 8, "Drop F": 9, "Drop E": 10, "Drop D# / Eb": 11,
                    "Mély Drop D": 12  # a mély E hangolás drop változata
                    }

    STANDARD_TUNING_MIDI = [40, 45, 50, 55, 59, 64]
    DROP_STEPS = 2            # ennyi félhanggal mélyebb drop hangolásnál a vastag húr
    MAX_FRET = 24             # a legmagasabb bund
    MAX_CAPO = 12             # a capo legfeljebb ennyiedik bundra tehető
    LOWEST_NOTE_MIDI = 26     # a frekvencia táblázat legmélyebb hangja (D1, a Mély Drop D vastag húrja)

    # az összes választható hangolás neve: előbb a standardok, utána a drop hangolások
    @classmethod
    def tuning_names(cls):
        return list(cls.TUNING_STEPS) + list(cls.DROP_TUNING_STEPS)

    # a 6 üres húr MIDI hangja; capóval a capo bundjánál megszólaló hang (ehhez képest számít a bund)
    @classmethod
    def open_string_midis(cls, tuning, capo=0):
        if tuning in cls.DROP_TUNING_STEPS:
            steps = cls.DROP_TUNING_STEPS[tuning]
            open_strings = [midi - steps for midi in cls.STANDARD_TUNING_MIDI]
            open_strings[0] -= cls.DROP_STEPS
        else:
            steps = cls.TUNING_STEPS.get(tuning, 0)
            open_strings = [midi - steps for midi in cls.STANDARD_TUNING_MIDI]
        return [midi + capo for midi in open_strings]

    def __init__(self):
        self.guitar_notes = deque([
                    82.41, 87.31, 92.50, 98.00, 103.83, 110.00, 116.54, 123.47, 130.81,
                    138.59, 146.83, 155.56, 164.81, 174.61, 185.00, 196.00, 207.65,
                    220.00, 233.08, 246.94, 261.63, 277.18, 293.66, 311.13, 329.63,
                    349.23, 369.99, 392.00, 415.30, 440.00, 466.16, 493.88, 523.25,
                    554.37, 587.33, 622.25, 659.25, 698.46, 739.99, 783.99, 830.61,
                    880.00, 932.33, 987.77, 1046.50, 1108.73, 1174.66, 1244.51, 1318.51], maxlen=49)

    # a hangolásban megszólaltatható hangok frekvenciái mélyről felfelé:
    # a legmélyebb üres húrtól a legmagasabb húr 24. bundjáig (standard hangolásoknál 49 hang)
    # capóval a legmélyebb hang a capónál megszólaló hang, a legmagasabb nem változik (a capo nem ad új bundot)
    def select_tuning(self, tuning, capo=0):
                lower_notes = [77.78, 73.42, 69.30, 65.41, 61.74, 58.27, 55.00, 51.91, 49.00, 46.25, 43.65, 41.20, 38.89, 36.71]
                all_notes = list(reversed(lower_notes)) + list(self.guitar_notes)

                lowest = min(self.open_string_midis(tuning, capo)) - self.LOWEST_NOTE_MIDI
                highest = max(self.open_string_midis(tuning)) + self.MAX_FRET - self.LOWEST_NOTE_MIDI
                return deque(all_notes[lowest:highest + 1])
