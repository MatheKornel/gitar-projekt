#include "input_notes.h"
#include <fstream>
#include <iostream>
#include <sstream>

InputNotes::InputNotes(const int newMidiNote, const double newOnset, const double newDuration, const std::string &newNoteName) : midiNote(newMidiNote), onset(newOnset), duration(newDuration), noteName(newNoteName) {}

int InputNotes::GetMidiNote() const { return midiNote; }

double InputNotes::GetOnset() const { return onset; }

double InputNotes::GetDuration() const { return duration; }

std::string InputNotes::GetNoteName() const { return noteName; }

const std::vector<InputNotes> InputNotes::LoadNotes(const std::string &filename)
{
    std::vector<InputNotes> notes;
    std::ifstream inputFile(filename);
    if (!inputFile.is_open())
    {
        std::cerr << "Fajl betoltese sikertelen!" << std::endl;
        return notes;
    }

    std::string tuningLine;
    std::getline(inputFile, tuningLine);

    int numNotes;
    inputFile >> numNotes;
    notes.reserve(numNotes);

    int midiNote;
    double onset, duration;
    std::string noteName;
    while (inputFile >> midiNote >> onset >> duration >> noteName)
    {
        notes.emplace_back(midiNote, onset, duration, noteName);
    }
    std::cout << "Sikeres fajlbetoltes!" << std::endl;
    return notes;
}

std::vector<int> InputNotes::LoadTuning(const std::string &filename)
{
    std::vector<int> tuning(6);
    std::ifstream inputFile(filename);
    if (!inputFile.is_open())
    {
        std::cerr << "Fajl betoltese sikertelen (hangolas beolvasasa)!" << std::endl;
        return {};
    }

    for (int i = 0; i < 6; i++)
    {
        if (!(inputFile >> tuning[i]))
        {
            std::cerr << "Nem talalhato ervenyes hangolas a fajl elejen!" << std::endl;
            return {};
        }
    }
    return tuning;
}

// az első sor 7. száma a legmagasabb használható bund (capóval 24 - capo), ha nincs megadva, 24
int InputNotes::LoadMaxFret(const std::string &filename)
{
    std::ifstream inputFile(filename);
    std::string tuningLine;
    if (!inputFile.is_open() || !std::getline(inputFile, tuningLine))
    {
        return 24;
    }

    std::istringstream lineStream(tuningLine);
    int value;
    int count = 0;
    while (lineStream >> value)
    {
        count++;
        if (count == 7)
        {
            return value;
        }
    }
    return 24;
}