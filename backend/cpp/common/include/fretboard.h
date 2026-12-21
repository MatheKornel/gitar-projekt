#pragma once

#include <vector>
#include <memory>
#include "note_position.h"

class FretBoard
{
public:
    static const std::vector<NotePosition> GetPositions(const int midiNote); // visszaadja egy MIDI hanghoz tartozó lehetséges lefogásokat
    static void SetTuning(const std::vector<int> &newOpenStrings);           // a 6 üres húr MIDI hangmagasságának beállítása, a fogólapot újragenerálja
    static std::vector<int> GetTuning();
    static void SetMaxFret(const int newMaxFret);                            // a legmagasabb használható bund (capóval 24 - capo), a fogólapot újragenerálja

private:
    static std::vector<std::vector<NotePosition>> GenerateFretBoard(); // legenerálja a hangokhoz tartozó lefogási pontokat
    static std::vector<int> openStrings;                               // a 6 üres húr MIDI hangmagassága, alapértelmezetten standard EADGBE
    static int maxFret;                                                // a legmagasabb használható bund, alapértelmezetten 24
    static std::vector<std::vector<NotePosition>> fretboard;           // a legenerált fogólap (MIDI hang -> lefogások), üres, ha még nincs legenerálva
};