# EasyEDA2Altium

A small desktop tool that downloads component data from **LCSC / EasyEDA** (3D model, footprint and symbol), shows a preview, and gets the components into **Altium Designer**. Components can go into your own libraries, into separate per-component libraries, or into an **Altium 365 Workspace**.

The program is available in **English, Polski, Deutsch, Français and 中文**. You can change the language from the menu in the top-right corner of the window.

> 🇵🇱 The Polish version is below: [przejdź do wersji polskiej](#wersja-polska).

---

## Features

- Download by LCSC part number (e.g. `C2988369`, `C778150`), several at once.
- **Pick components from LCSC:**
  - **Search LCSC…** opens a search window: type an MPN, description or package (e.g. `TS-1187A`, `100nF 0402`). Results show LCSC number, MPN, package, description, stock, price and *Basic* status.
  - Click rows to tick them, then **Add selected to download**. Double-click a row to open the product page on lcsc.com.
  - **Catch LCSC numbers from clipboard:** browse lcsc.com or jlcpcb.com as usual. Every LCSC number or product link you copy (`…_C318884.html`) is added to the list automatically.
- Each component is saved in **its own folder named after the component**, e.g. `TS-1187A\`.
- Built-in preview:
  - **3D model** (`.wrl`; a `.step` file is previewed using the `.wrl` of the same name). Drag to rotate, scroll to zoom, double-click to reset.
  - **Footprint** (`.kicad_mod`): pads, holes and silkscreen, with dimensions.
  - Other files (`.kicad_sym`, `.e2a`, `.pas`) are shown as text.
- **One Altium script for everything** (`EasyEDA2Altium_Import.pas`). It scans the folder and imports only the components that are not in Altium yet.
- What gets transferred to Altium:
  - SMD and through-hole pads, oval slots and non-plated holes
  - silkscreen, Fab and courtyard layers
  - the **STEP model**, placed automatically on the footprint
  - the symbol, with pin types and overbars (`~{RST}` → `R\S\T\`) and its parameters (LCSC, Datasheet…)
  - the symbol **linked to its footprint**

## Requirements

- Windows 10/11 (also runs on Linux/macOS, but the Altium part is Windows-only).
- **Python 3.8+** with tkinter. The standard installer from [python.org](https://www.python.org) includes it. Tick *“Add Python to PATH”* during installation.
- [easyeda2kicad](https://pypi.org/project/easyeda2kicad/). It can be installed from the program with **Install easyeda2kicad**, or with:
  ```
  pip install easyeda2kicad
  ```
- Internet access to LCSC/EasyEDA.
- Altium Designer. For Workspace mode you must be signed in to an Altium 365 Workspace, and *Tools » Migrate Library* must be available.

## Running the program

Double-click `EasyEDA2Altium.pyw` (no console window), or run:

```
python EasyEDA2Altium.pyw
```

## Usage

1. Enter one or more LCSC numbers, separated by spaces or new lines.
2. Choose the **output folder** (default: `Documents\EasyEDA_modele`).
3. Choose what to download: **3D model**, **Footprint**, **Symbol**. The symbol provides the component name, so keep it checked.
4. Click **Download**. The files appear in the list on the right. Click a file to preview it.
5. When **Prepare for Altium after download** is checked, the program also writes:
   - `<name>.e2a` in the component folder (data for Altium),
   - `EasyEDA2Altium_Import.pas` in the main folder (the import script).

   The **To Altium** button does the same for every component already in the folder.

### Folder layout

```
EasyEDA_modele\
  EasyEDA2Altium_Import.pas        ← one script for all components
  _DoWorkspace\              ← temporary libraries (Workspace mode only)
  TS-1187A\
    TS-1187A.kicad_sym       ← symbol (KiCad)
    TS-1187A.pretty\         ← footprint(s) (KiCad)
    TS-1187A.3dshapes\       ← 3D model: .step + .wrl
    TS-1187A.e2a             ← data for the Altium script
    TS-1187A.PcbLib/.SchLib  ← created by the script (separate-libraries mode)
    TS-1187A.workspace       ← marker: already sent to the Workspace
```

### Search data sources

The search window uses public services that need no login:
- [jlcsearch](https://jlcsearch.tscircuit.com), a community search index of JLCPCB/LCSC parts, for text searches;
- LCSC's product-detail endpoint, when you search for an exact number such as `C318884`.

These are not official, documented APIs, and their format can change. If the search stops working, use **Open search in browser** together with clipboard catching.

## Importing into Altium

The steps are the same every time:

1. **File » Open** → `EasyEDA2Altium_Import.pas`. You only do this once, because Altium remembers recent files.
2. **File » Run Script** → **`ImportNew`**.

Where the components go depends on the settings in the program:

| Setting in the program | Result |
|---|---|
| **To Workspace (Altium 365)** checked | New components are collected in `_DoWorkspace\EasyEDA_<date>.SchLib/.PcbLib` and the SchLib opens. Then choose **Tools » Migrate Library » Migrate**. The Library Migrator moves the symbols to the Workspace, together with their footprints and 3D models. |
| **My PcbLib / My SchLib** set | Components are added to those libraries. Items with the same name are skipped. |
| Neither | Each component gets `<name>.PcbLib` and `<name>.SchLib` in its own folder. |

When the script finishes, it shows a report of what was added, what was skipped, and any notes.

**Avoiding duplicates**
- **Workspace mode:** after a component goes into the temporary library, its folder gets a `<name>.workspace` file. The component is skipped on later runs. To send it again, delete that file.
- **Separate-libraries mode:** a component that already has both `.PcbLib` and `.SchLib` is skipped.
- **Your-libraries mode:** footprints and symbols are matched by name.

### Notes and limitations

- **Custom-shape pads** (EasyEDA polygons) are replaced by a rectangle the size of the shape, and a note is written to the log. Check them.
- 3D models are positioned automatically. Still check every footprint in 3D view (key **3**) before ordering a board.
- Layer mapping: Fab → Mechanical 13, Courtyard → Mechanical 15, other drawing layers → Mechanical 1.
- The program does not write Altium binary files (`.PcbLib`/`.SchLib`) directly, because the format is closed. The Altium script creates them.
- The Altium script is generated in the program language: header comment and all messages (the procedure is always called `ImportNew`). Changing the language in the program rewrites the script.
  - The script file is pure ASCII because Altium reads scripts in the system code page. German and French messages are written without accents (e.g. *ue*, *e*). Polish ones are written without diacritics.
  - Chinese messages are stored as Unicode character codes (`#20013`…), so they display correctly regardless of the Windows code page. If they look garbled in an older Altium version, switch the program to English.
- The Altium script has not been tested in every Altium version. If it stops with an error, note the line number and message.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named easyeda2kicad` | Click **Install easyeda2kicad**, or run `pip install easyeda2kicad`. |
| `No module named tkinter` | Reinstall Python from python.org with the *tcl/tk* option. |
| Nothing is downloaded | Check the LCSC number and your internet connection. Some parts have no 3D model or symbol in EasyEDA. |
| *Another script is executing* in Altium | Stop the previous script with **Run » Stop** (Ctrl+F3). |
| No *Migrate Library* in Altium | You must be signed in to a Workspace, and older Altium versions may not have it. Turn off Workspace mode, or use your own libraries. |
| The STEP model is not inserted | The report shows the path. Add the model manually with **Place » 3D Body » Generic** and load the `.step` file. |

## Settings

Settings are stored in `%USERPROFILE%\.easyeda2altium.txt`, one item per line: folder, PcbLib, SchLib, Workspace mode, language.

## License and credits

- Downloading and conversion to KiCad files is done by **[easyeda2kicad](https://github.com/uPesy/easyeda2kicad.py)** (AGPL-3.0). It runs as a separate program.
- Component data comes from LCSC/EasyEDA. Check the footprint against the manufacturer's datasheet before production.

---

## Wersja polska

Program pobiera z **LCSC / EasyEDA** model 3D, footprint i symbol komponentu, pokazuje podgląd i wgrywa komponenty do **Altium Designer**. Mogą trafić do Twoich bibliotek, do osobnych bibliotek dla każdego komponentu albo do **Workspace Altium 365** (biblioteka online).

Język zmienisz w menu w prawym górnym rogu okna (PL, EN, DE, FR, 中文).

### Wymagania

- **Python 3.8+** z python.org. Przy instalacji zaznacz *„Add Python to PATH”*.
- **easyeda2kicad**: przycisk **Zainstaluj easyeda2kicad** w programie albo `pip install easyeda2kicad`.
- Altium Designer. Tryb Workspace wymaga zalogowania do Workspace Altium 365.

### Jak używać

1. Uruchom `EasyEDA2Altium.pyw` dwuklikiem.
2. Wpisz numery LCSC (np. `C778150`), wybierz folder i kliknij **Pobierz**.
   - Komponenty możesz też wybrać z LCSC. **Szukaj na LCSC…** otwiera wyszukiwarkę: zaznaczasz wiersze i klikasz **Dodaj zaznaczone do pobrania**.
   - Albo włącz **Łap numery LCSC ze schowka**. Wtedy każdy numer lub link produktu skopiowany w przeglądarce sam trafia na listę.
3. Każdy komponent trafia do folderu o swojej nazwie, np. `TS-1187A\`. Obok powstaje plik `TS-1187A.e2a`, a w głównym folderze skrypt `EasyEDA2Altium_Import.pas`.
4. W Altium wybierz **File » Open** → `EasyEDA2Altium_Import.pas` (wystarczy raz). Potem **File » Run Script** → **ImportNew**.

Procedura zawsze nazywa się **ImportNew**, a komentarze i komunikaty skryptu są w języku programu. Po zmianie języka program sam przepisuje skrypt.

### Gdzie lądują komponenty

- **„Do Workspace (Altium 365)” zaznaczone:**
  - Skrypt zbiera nowe komponenty w `_DoWorkspace\EasyEDA_<data>.SchLib/.PcbLib` i otwiera tę SchLib.
  - Następnie wybierz **Tools » Migrate Library » Migrate**. Symbole trafią do Workspace razem z footprintami i modelami 3D.
  - Komponent przygotowany do Workspace dostaje znacznik `<nazwa>.workspace`. Żeby wgrać go ponownie, usuń ten plik.
- **Ustawione Moja PcbLib / Moja SchLib:** komponenty są dopisywane do tych bibliotek. Elementy o tej samej nazwie są pomijane.
- **Nic nie ustawione:** każdy komponent dostaje `<nazwa>.PcbLib` i `<nazwa>.SchLib` w swoim folderze.

Skrypt wgrywa tylko nowe komponenty, więc możesz go uruchamiać po każdym pobraniu.

### Uwagi

- Pady o dowolnym kształcie są zastępowane prostokątem. Program zapisuje o tym uwagę w raporcie, więc sprawdź takie pady.
- Przed zamówieniem płytki obejrzyj każdy footprint w widoku 3D (klawisz **3**).
- Warstwy: Fab → Mechanical 13, Courtyard → Mechanical 15, pozostałe → Mechanical 1.
- Gdy Altium pokazuje *„Another script executing”*, zatrzymaj poprzedni skrypt: **Run » Stop** (Ctrl+F3).
- Dane komponentów pochodzą z LCSC/EasyEDA. Footprint zawsze porównaj z kartą katalogową.
