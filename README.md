# Gitár kotta és tabulatúra generálása az ujjrend optimalizálásával

## Program célja

A program célja, hogy egy gitárjátékot tartalmazó audio fájlból értelmes, használható kottát és tabulatúrát tudjon generálni. Legfőbb feladatai a jel szűrése, az alaphangok pontos felismerése, valamint ezek optimalizálása a helyes gitáros ujjrend szerint.

## Főbb funkciók

- **Zajszűrés:** Sáváteresztő (bandpass) szűrő alkalmazása az alapvető frekvenciatartományon kívüli zajok eltávolítására.
- **Időzítés (Onset és Offset detektálás):** Spectral Flux módszer alkalmazása STFT alapon. A felismerést Gauss-simítás teszi robusztussá, kiküszöbölve a pengetési mikrozajokból adódó duplikációkat (fals pozitív találatokat). Az offseteket adaptív salience-követés határozza meg.
- **Hangfelismerés:** STFT és Harmonic Summation (HS) módszerek kombinálása a legstabilabb alaphang (F0) kiválasztására.
- **Hangolás választás:** Standard E hangolástól F-ig lefelé hangolt gitárok, valamint ezek drop változatainak (Drop D-től Drop D# / Eb-ig, a vastag húr egy egész hanggal mélyebb) támogatása, a hangfelismerés, a szűrő és a tabulatúra a választott hangoláshoz igazodik.
- **Capo:** Az 1–12. bundra tett capo megadható. A hangfelismerés csak a capónál megszólaló legmélyebb hangtól felfelé keres, a tabulatúrán (kotta és MusicXML) a bundok a capóhoz képest értendők, ahogy a tabokon szokás.
- **Tempó becslés:** Inter-Onset Interval (IOI) hisztogram alapú BPM kalkuláció.
- **Kotta és MIDI export:** A felismert hangokból automatikus MIDI fájl, valamint LilyPond és music21 segítségével formázott PDF kotta generálása.
- **MusicXML export:** Tabulatúra MusicXML fájlba, hangonként az ujjrend optimalizálás szerinti húrral és bunddal, a választott hangolással és capóval. Guitar Pro-ban (File → Import → MusicXML) a hangok így a saját ujjrend szerint jelennek meg (MIDI importnál a Guitar Pro maga választja a lefogást).
- **Ujjrend optimalizálás:** Saját, kézpozíciós költségmodellen és dinamikus programozáson alapuló ujjrend optimalizálás (C++). Összehasonlításként a Viterbi, a PSO és a Saját + Viterbi algoritmus is választható.
- **Ujjrend benchmark:** Kézzel ellenőrzött lefogásokat tartalmazó tesztek, amelyeken mind a négy optimalizáló pontossága mérhető és összesíthető.
- **Hangfelismerés benchmark:** A repó felvételein és az IDMT-SMT-Guitar adathalmazon a felismert hangok összevetése a jelölt hangokkal (TP/FP/FN, Precision, Recall, F1, onset és offset eltérés).
- **Futásidő mérés:** Mind a négy optimalizáló futásideje mérhető a benchmark tesztjein egyenként, valamint egyre hosszabb (100–10 000 hangos) bemeneteken a skálázódás vizsgálatához.
- **Grafikus felület:** Egyelőre kezdetleges Tkinter alapú GUI a fájlok betöltéséhez, a spektrogramok összehasonlításához és a funkciók futtatásához.

## Használt technológiák

- Python
- NumPy
- Librosa
- SciPy
- SoundFile
- Tkinter
- Mido (MIDI generáláshoz)
- music21 és LilyPond (Kotta és MusicXML generáláshoz)
- C++ és CMake (Ujjrend optimalizáláshoz)

## Telepítés és futtatás

### Windows: kész csomag (ajánlott)

1. A [Releases](../../releases) oldalról töltsd le a `GitarProjekt-<verzió>-windows-x64.zip` fájlt.
2. Csomagold ki egy tetszőleges mappába.
3. Indítsd el a `GitarProjekt.exe` fájlt.

A kész csomag csak Windowsra készül. macOS-en és Linuxon a lenti „Futtatás forrásból” rész alapján indítható a program.

A csomag mindent tartalmaz (Python, könyvtárak, lefordított C++ optimalizálók, LilyPond 2.24), külön semmit nem kell telepíteni. A program a kimeneteket (`MIDI_files`, `MusicXML_files`, `sheet_music`, `benchmark_results`) az exe melletti mappákba menti. A konzolablakban jelennek meg a program üzenetei.

Az exe nincs digitálisan aláírva, ezért első indításkor a Windows kiírhatja, hogy „A Windows megvédte a számítógépet”. Ilyenkor: **További információ** → **Futtatás mindenképp**.

A csomagolt LilyPond GPL licencű, a licencei a csomag `lilypond/licenses` mappájában vannak, forráskódja: https://gitlab.com/lilypond/lilypond.

### Futtatás forrásból

1. Python csomagok telepítése (Python 3.11 vagy újabb):
   ```bash
   pip install -r requirements.txt
   ```
2. LilyPond 2.24 telepítése. Az elérési utat a program a `LILYPOND_PATH` környezeti változóból, a projekt gyökerében lévő `lilypond_path.txt` fájlból vagy a PATH-ról olvassa be.
3. A C++ ujjrend optimalizálók fordítása (a `main.exe` fájlok az algoritmusok mappáiba kerülnek):
   ```bash
   cmake -S backend/cpp -B backend/cpp/build
   cmake --build backend/cpp/build --config Release
   ```
4. A program indítása:
   ```bash
   python backend/python/main.py
   ```
5. Ujjrend benchmark parancssorból (`main`, `viterbi`, `pso`, `main_plus_viterbi` vagy `all`):
   ```bash
   python backend/python/run_fing_opt_benchmark.py -a all
   ```
6. Hangfelismerés benchmark. A `-d` kapcsolóval választható, mely felvételeken fusson: `repo` az `audio_files` mappa felvételein (ez az alapértelmezett), `idmt` az IDMT-SMT-Guitar V2 adathalmazon (helye: `IDMT_DATASET_DIR` környezeti változó vagy `idmt_path.txt`), `all` mindkettőn. A `-c <felvétel>` csak egy felvételt futtat:
   ```bash
   python backend/python/run_note_rec_benchmark.py -d all
   ```
   - A hangolás a benchmark fájl `# tuning:` sorából jön, benchmark fájl nélkül a felvétel nevének végéből (pl. `diadems_clean_D#`, drop hangolásnál `valami_clean_DropD`), ennek hiányában standard E. A capót a név végi `_CapoN` jelölés adja meg (pl. `youthanasia_clean_Capo3`, hangolással együtt `valami_clean_DropD_Capo3`). Capós felvétel benchmark fájljában a `# tuning:` sor a capóval megemelt húrokat tartalmazza, a lefogások a capóhoz képest értendők.
   - Találat: azonos MIDI hang és legfeljebb 150 ms onset eltérés. A benchmark fájl `# idozites:` sora szerint `felvetel` esetén az időzítés is, `tab` esetén csak a hangsorrend értékelődik ki, benchmark fájl nélkül csak az, hogy lefut-e.
   - Az összesítés a `benchmark_results/hangfelismeres_osszesitett.txt` (IDMT: `hangfelismeres_idmt_osszesitett.txt`), a hibás hangok listája a `hangfelismeres_benchmark_results.txt` fájlba kerül, felvételenként egy Excelben megnyitható CSV a `benchmark_results/hangfelismeres_csv` mappába.
7. Ujjrend optimalizálók futásidejének mérése (`-a`: mint a benchmarknál, `-r`: hány futás átlaga legyen egy mérés, alapértelmezetten 10). Az eredmények a `benchmark_results/futasido_eredmenyek.txt` fájlba kerülnek:
   ```bash
   python backend/python/run_fing_opt_timing.py -a all -r 10
   ```
8. Tesztek futtatása (a C++ optimalizálókat előtte le kell fordítani):
   ```bash
   python -m pytest -q backend/python/tests
   ```

   - **Hangfelismerés regressziós teszt:** a benchmark felvételein a felismert hangoknak (onset, offset, MIDI) pontosan egyezniük kell a `backend/python/tests/data/recognition_golden.json` fájlban eltárolt eredménnyel. A két IDMT-SMT-Guitar lick csak akkor fut, ha az adathalmaz mappáját az `IDMT_DATASET_DIR` környezeti változó vagy a projekt gyökerében lévő `idmt_path.txt` megadja, különben kimarad.
   - **Ujjrend regressziós teszt:** a Saját, a Saját + Viterbi és a Viterbi eljárásnak a benchmarkon pontosan ugyanannyi kedvenc és elfogadható lefogást kell adnia, mint eddig. A PSO véletlenszerű, nála csak azt ellenőrzi, hogy lefut.
   - Ha a hangfelismerés szándékosan változik, és a hangfelismerés benchmark alapján jobb lett (az eredményfájlok változását a `git diff` mutatja), a golden fájlt újra kell generálni:
     ```bash
     python backend/python/tests/update_recognition_golden.py
     ```

## Mappastruktúra

```text
gitar-projekt/
├── audio_files/                                      # Tesztelhető audio fájlok
├── backend/                                          # Program fő fájlai
│    ├── python/
│    │   ├── audio_files.py                           # Audio adatok kezelése
│    │   ├── config_parameters.py                     # A kotta generálásának beállításai (LilyPond elérési út, ütemmutató)
│    │   ├── config_paths.py                          # Projekt mappák és fájlok elérési útjai
│    │   ├── cpp_optimizer.py                         # A C++ ujjrend optimalizálók hívása (bemenet írása, futtatás, kimenet feldolgozása)
│    │   ├── data_to_txt_converter.py                 # Felismert hangok mentése Excelbe másolható formában
│    │   ├── filter.py                                # Sáváteresztő szűrő
│    │   ├── guitar_note_freqs.py                     # Gitár hangok frekvenciái, hangolások (standard, drop) és capo
│    │   ├── lilypond_locator.py                      # A LilyPond megkeresése (környezeti változó, lilypond_path.txt, csomagolt, PATH stb.)
│    │   ├── main.py                                  # GUI és a program belépési pontja
│    │   ├── midi.py                                  # MIDI fájl exportálása
│    │   ├── musicxml_tab_exporter.py                 # Tabulatúra MusicXML exportja (húr, bund, hangolás, capo)
│    │   ├── note_event.py                            # Felismert hangok adatmodellje
│    │   ├── note_rec_evaluation.py                   # Hangfelismerés kiértékelése (párosítás, metrikák, benchmark fájlok beolvasása)
│    │   ├── note_recognition.py                      # STFT és HS alapú hangfelismerés, offset detektálás
│    │   ├── onset_detect.py                          # Spectral Flux alapú onset detektálás
│    │   ├── onset_histogram.py                       # IOI hisztogram és BPM becslés
│    │   ├── quantizing.py                            # Hangok kvantálása a kottához
│    │   ├── recognition_pipeline.py                  # A teljes hangfelismerés (szűrés, felismerés, BPM) egy függvényben
│    │   ├── run_fing_opt_benchmark.py                # Ujjrend benchmark futtatása parancssorból
│    │   ├── run_fing_opt_timing.py                   # Ujjrend optimalizálók futásidejének mérése parancssorból
│    │   ├── run_note_rec_benchmark.py                # Hangfelismerés benchmark futtatása parancssorból
│    │   ├── sheet_music_tab_exporter.py              # Kotta és tabulatúra generálása (music21/LilyPond)
│    │   ├── spectrograms.py                          # Spektrogramok vizualizációja
│    │   └── tests/                                   # Tesztek (pytest), benne a regressziós tesztek és a golden fájl
│    ├── cpp/
│    │   ├── common/                                  # Közös kód (belépési pont, fogólap, bemenet, benchmark)
│    │   ├── main_fingering_optimization/             # C++ alapú saját ujjrend optimalizáló
│    │   ├── main_plus_viterbi_fingering_optimization/ # C++ alapú Saját + Viterbi ujjrend optimalizáló (összehasonlításhoz)
│    │   ├── pso_fingering_optimization/              # C++ alapú PSO ujjrend optimalizáló (összehasonlításhoz)
│    │   ├── viterbi_fingering_optimization/          # C++ alapú Viterbi ujjrend optimalizáló (összehasonlításhoz)
│    │   └── CMakeLists.txt                           # A C++ optimalizálók fordítása
├── benchmarks/                                       # Benchmark tesztek (elvárt hangok és lefogások)
├── benchmark_results/                                # Benchmark eredmények és összesítés
├── MIDI_files/                                       # Eddigi tesztek során a legutóbbi generált MIDI fájlok
├── MusicXML_files/                                   # A generált MusicXML fájlok
├── sheet_music/                                      # Eddigi tesztek során a legutóbbi generált kották
├── packaging/                                        # Windowsos release csomag (PyInstaller spec, build szkript)
├── .github/workflows/                                # CI (tesztek, benchmark) és release csomag készítése
├── .gitignore
├── requirements.txt
└── README.md
```
