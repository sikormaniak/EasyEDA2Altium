"""
EasyEDA2Altium - prosty interfejs do easyeda2kicad z podgladem plikow.
Pobiera z LCSC/EasyEDA: model 3D (STEP/WRL), footprint i symbol,
i pokazuje je w oknie:
  - model 3D (.wrl, a dla .step - plik .wrl o tej samej nazwie):
    przeciagnij mysza = obrot, kolko = zoom, dwuklik = widok domyslny
  - footprint (.kicad_mod): pady, otwory, opis
  - inne pliki (.kicad_sym, .e2a, .pas ...): tekst
Kazdy komponent trafia do podfolderu o swojej nazwie (np. folder TS-1187A)
razem z plikiem danych TS-1187A.e2a. W glownym folderze program trzyma JEDEN
skrypt EasyEDA2Altium_Import.pas. W Altium: File > Run Script > ImportNew -
skrypt przeglada wszystkie podfoldery i wgrywa komponenty, ktorych jeszcze nie ma
(do Twoich bibliotek albo do <nazwa>.PcbLib / <nazwa>.SchLib w folderze komponentu).

Jezyki interfejsu: PL, EN, DE, FR, 中文 (menu w prawym gornym rogu). Opis: README.md

Uruchom: dwuklik na pliku (Windows, .pyw = bez okna konsoli)
albo:    python EasyEDA2Altium.pyw
Wymaga:  Python 3.8+ z tkinter (standardowy instalator z python.org).
"""
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

USTAWIENIA = os.path.join(os.path.expanduser("~"), ".easyeda2altium.txt")
USTAWIENIA_STARE = os.path.join(os.path.expanduser("~"), ".easyeda_pobieracz.txt")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
MAKS_SCIAN = 8000          # powyzej - rysowana co n-ta sciana (plynnosc)


# ====================== jezyki / languages ======================
JEZYKI = [("pl", "Polski"), ("en", "English"), ("de", "Deutsch"), ("fr", "Français"), ("cn", "中文")]

TEKSTY = {
    "app": {"pl": "EasyEDA2Altium", "en": "EasyEDA2Altium", "de": "EasyEDA2Altium",
            "fr": "EasyEDA2Altium", "cn": "EasyEDA2Altium"},
    "lang": {"pl": "Język:", "en": "Language:", "de": "Sprache:", "fr": "Langue :", "cn": "语言："},
    "lcsc": {"pl": "Numery LCSC (np. C2988369 C778150):", "en": "LCSC part numbers (e.g. C2988369 C778150):",
             "de": "LCSC-Teilenummern (z. B. C2988369 C778150):",
             "fr": "Références LCSC (ex. C2988369 C778150) :", "cn": "LCSC 编号（例如 C2988369 C778150）："},
    "folder": {"pl": "Folder docelowy:", "en": "Output folder:", "de": "Zielordner:",
               "fr": "Dossier de sortie :", "cn": "输出文件夹："},
    "choose": {"pl": "Wybierz...", "en": "Browse...", "de": "Auswählen...", "fr": "Parcourir...", "cn": "浏览..."},
    "sub_info": {
        "pl": "Każdy komponent trafia do podfolderu o swojej nazwie,\n"
              "a w Altium jeden skrypt {SKRYPT} wgrywa wszystkie nowe.",
        "en": "Each component goes to a subfolder named after it;\n"
              "in Altium one script, {SKRYPT}, imports all new ones.",
        "de": "Jedes Bauteil landet in einem Unterordner mit seinem Namen;\n"
              "in Altium importiert ein Skript, {SKRYPT}, alle neuen.",
        "fr": "Chaque composant est placé dans un sous-dossier portant son nom ;\n"
              "dans Altium, un seul script, {SKRYPT}, importe tous les nouveaux.",
        "cn": "每个元件保存在以其名称命名的子文件夹中；\n在 Altium 中，一个脚本 {SKRYPT} 即可导入所有新元件。"},
    "my_pcb": {"pl": "Moja PcbLib:", "en": "My PcbLib:", "de": "Meine PcbLib:", "fr": "Ma PcbLib :", "cn": "我的 PcbLib："},
    "my_sch": {"pl": "Moja SchLib:", "en": "My SchLib:", "de": "Meine SchLib:", "fr": "Ma SchLib :", "cn": "我的 SchLib："},
    "ws": {"pl": "Do Workspace (Altium 365) – biblioteka online",
           "en": "To Workspace (Altium 365) – online library",
           "de": "In den Workspace (Altium 365) – Online-Bibliothek",
           "fr": "Vers le Workspace (Altium 365) – bibliothèque en ligne",
           "cn": "导入 Workspace（Altium 365）– 在线库"},
    "ws_hint": {
        "pl": "(zaznaczone: przez Library Migrator do Workspace; odznaczone: do Moja PcbLib/SchLib,\n"
              " a gdy puste – do <nazwa>.PcbLib/.SchLib w folderze komponentu)",
        "en": "(checked: via Library Migrator to the Workspace; unchecked: to My PcbLib/SchLib,\n"
              " or, if empty, to <name>.PcbLib/.SchLib in the component folder)",
        "de": "(aktiviert: über den Library Migrator in den Workspace; deaktiviert: in Meine PcbLib/SchLib,\n"
              " oder, wenn leer, in <Name>.PcbLib/.SchLib im Bauteilordner)",
        "fr": "(coché : vers le Workspace via le Library Migrator ; décoché : vers Ma PcbLib/SchLib,\n"
              " ou, si vide, vers <nom>.PcbLib/.SchLib dans le dossier du composant)",
        "cn": "（勾选：通过 Library Migrator 导入 Workspace；不勾选：导入我的 PcbLib/SchLib，\n"
              " 若为空则导入元件文件夹中的 <名称>.PcbLib/.SchLib）"},
    "o_3d": {"pl": "Model 3D", "en": "3D model", "de": "3D-Modell", "fr": "Modèle 3D", "cn": "3D 模型"},
    "o_fp": {"pl": "Footprint", "en": "Footprint", "de": "Footprint", "fr": "Empreinte", "cn": "封装"},
    "o_sym": {"pl": "Symbol", "en": "Symbol", "de": "Symbol", "fr": "Symbole", "cn": "符号"},
    "o_over": {"pl": "Nadpisuj", "en": "Overwrite", "de": "Überschreiben", "fr": "Écraser", "cn": "覆盖"},
    "o_alt": {"pl": "Przygotuj dla Altium po pobraniu", "en": "Prepare for Altium after download",
              "de": "Nach dem Download für Altium vorbereiten", "fr": "Préparer pour Altium après téléchargement",
              "cn": "下载后为 Altium 准备"},
    "b_get": {"pl": "Pobierz", "en": "Download", "de": "Herunterladen", "fr": "Télécharger", "cn": "下载"},
    "b_alt": {"pl": "Do Altium", "en": "To Altium", "de": "Für Altium", "fr": "Vers Altium", "cn": "导出到 Altium"},
    "b_open": {"pl": "Otwórz folder", "en": "Open folder", "de": "Ordner öffnen", "fr": "Ouvrir le dossier",
               "cn": "打开文件夹"},
    "b_inst": {"pl": "Zainstaluj easyeda2kicad", "en": "Install easyeda2kicad", "de": "easyeda2kicad installieren",
               "fr": "Installer easyeda2kicad", "cn": "安装 easyeda2kicad"},
    "start": {"pl": "Wpisz numery LCSC i kliknij Pobierz. Pobrane pliki pojawią się po prawej.\n",
              "en": "Enter LCSC numbers and click Download. Downloaded files appear on the right.\n",
              "de": "LCSC-Nummern eingeben und auf Herunterladen klicken. Die Dateien erscheinen rechts.\n",
              "fr": "Saisissez les références LCSC et cliquez sur Télécharger. Les fichiers apparaissent à droite.\n",
              "cn": "输入 LCSC 编号并点击“下载”。下载的文件显示在右侧。\n"},
    "files": {"pl": "Pobrane pliki:", "en": "Downloaded files:", "de": "Heruntergeladene Dateien:",
              "fr": "Fichiers téléchargés :", "cn": "已下载文件："},
    "b_refresh": {"pl": "Odśwież", "en": "Refresh", "de": "Aktualisieren", "fr": "Actualiser", "cn": "刷新"},
    "b_openf": {"pl": "Otwórz plik...", "en": "Open file...", "de": "Datei öffnen...", "fr": "Ouvrir un fichier...",
                "cn": "打开文件..."},
    "f_models": {"pl": "Modele i footprinty", "en": "Models and footprints", "de": "Modelle und Footprints",
                 "fr": "Modèles et empreintes", "cn": "模型和封装"},
    "f_all": {"pl": "Wszystkie", "en": "All files", "de": "Alle Dateien", "fr": "Tous les fichiers", "cn": "所有文件"},
    # wyszukiwarka LCSC
    "b_find": {"pl": "Szukaj na LCSC…", "en": "Search LCSC…", "de": "LCSC durchsuchen…", "fr": "Rechercher sur LCSC…",
               "cn": "搜索 LCSC…"},
    "clip": {"pl": "Łap numery LCSC ze schowka (kopiuj link lub numer w przeglądarce)",
             "en": "Catch LCSC numbers from clipboard (copy a link or number in the browser)",
             "de": "LCSC-Nummern aus der Zwischenablage übernehmen (Link oder Nummer im Browser kopieren)",
             "fr": "Capturer les références LCSC du presse-papiers (copiez un lien ou un numéro dans le navigateur)",
             "cn": "从剪贴板获取 LCSC 编号（在浏览器中复制链接或编号）"},
    "clip_on": {"pl": "Nasłuch schowka WŁĄCZONY – skopiuj numer lub link produktu z LCSC.\n",
                "en": "Clipboard watch ON – copy an LCSC number or product link.\n",
                "de": "Zwischenablage-Überwachung EIN – LCSC-Nummer oder Produktlink kopieren.\n",
                "fr": "Surveillance du presse-papiers ACTIVÉE – copiez une référence ou un lien LCSC.\n",
                "cn": "剪贴板监听已开启 – 请复制 LCSC 编号或产品链接。\n"},
    "clip_off": {"pl": "Nasłuch schowka wyłączony.\n", "en": "Clipboard watch off.\n",
                 "de": "Zwischenablage-Überwachung aus.\n", "fr": "Surveillance du presse-papiers désactivée.\n",
                 "cn": "剪贴板监听已关闭。\n"},
    "clip_none": {"pl": "Schowek: brak numeru LCSC w „%s”\n", "en": "Clipboard: no LCSC number in “%s”\n",
                  "de": "Zwischenablage: keine LCSC-Nummer in „%s“\n",
                  "fr": "Presse-papiers : aucune référence LCSC dans « %s »\n", "cn": "剪贴板：“%s” 中没有 LCSC 编号\n"},
    "clip_dup": {"pl": "Schowek: %s już jest na liście\n", "en": "Clipboard: %s is already in the list\n",
                 "de": "Zwischenablage: %s ist schon in der Liste\n", "fr": "Presse-papiers : %s est déjà dans la liste\n",
                 "cn": "剪贴板：%s 已在列表中\n"},
    "clip_err": {"pl": "Nie mogę odczytać schowka: %s\n", "en": "Cannot read the clipboard: %s\n",
                 "de": "Zwischenablage kann nicht gelesen werden: %s\n",
                 "fr": "Impossible de lire le presse-papiers : %s\n", "cn": "无法读取剪贴板：%s\n"},
    "clip_add": {"pl": "Ze schowka: %s\n", "en": "From clipboard: %s\n", "de": "Aus Zwischenablage: %s\n",
                 "fr": "Depuis le presse-papiers : %s\n", "cn": "来自剪贴板：%s\n"},
    "s_title": {"pl": "Wyszukiwarka LCSC", "en": "LCSC search", "de": "LCSC-Suche", "fr": "Recherche LCSC",
                "cn": "LCSC 搜索"},
    "s_query": {"pl": "Szukaj (MPN, opis, obudowa, np. „TS-1187A” albo „100nF 0402”):",
                "en": "Search (MPN, description, package, e.g. “TS-1187A” or “100nF 0402”):",
                "de": "Suche (MPN, Beschreibung, Gehäuse, z. B. „TS-1187A“ oder „100nF 0402“):",
                "fr": "Rechercher (MPN, description, boîtier, ex. « TS-1187A » ou « 100nF 0402 ») :",
                "cn": "搜索（型号、描述、封装，例如 “TS-1187A” 或 “100nF 0402”）："},
    "s_go": {"pl": "Szukaj", "en": "Search", "de": "Suchen", "fr": "Rechercher", "cn": "搜索"},
    "s_stock": {"pl": "Tylko dostępne", "en": "In stock only", "de": "Nur auf Lager", "fr": "En stock uniquement",
                "cn": "仅显示有库存"},
    "s_add": {"pl": "Dodaj zaznaczone do pobrania", "en": "Add selected to download",
              "de": "Ausgewählte zum Download hinzufügen", "fr": "Ajouter la sélection au téléchargement",
              "cn": "将选中项加入下载"},
    "s_web": {"pl": "Otwórz wyszukiwanie w przeglądarce", "en": "Open search in browser",
              "de": "Suche im Browser öffnen", "fr": "Ouvrir la recherche dans le navigateur", "cn": "在浏览器中打开搜索"},
    "s_all": {"pl": "Zaznacz wszystko", "en": "Select all", "de": "Alle auswählen", "fr": "Tout sélectionner",
              "cn": "全选"},
    "s_hint": {"pl": "Kliknij wiersz, aby go zaznaczyć. Dwuklik otwiera stronę produktu na lcsc.com.",
               "en": "Click a row to select it. Double-click opens the product page on lcsc.com.",
               "de": "Zeile anklicken zum Auswählen. Doppelklick öffnet die Produktseite auf lcsc.com.",
               "fr": "Cliquez sur une ligne pour la sélectionner. Double-clic : page produit sur lcsc.com.",
               "cn": "单击行以选中。双击在 lcsc.com 打开产品页面。"},
    "c_mfr": {"pl": "Nr producenta", "en": "MPN", "de": "Hersteller-Nr.", "fr": "Réf. fabricant", "cn": "型号"},
    "c_pkg": {"pl": "Obudowa", "en": "Package", "de": "Gehäuse", "fr": "Boîtier", "cn": "封装"},
    "c_desc": {"pl": "Opis", "en": "Description", "de": "Beschreibung", "fr": "Description", "cn": "描述"},
    "c_stock": {"pl": "Stan", "en": "Stock", "de": "Lager", "fr": "Stock", "cn": "库存"},
    "c_price": {"pl": "Cena $", "en": "Price $", "de": "Preis $", "fr": "Prix $", "cn": "价格 $"},
    "c_basic": {"pl": "Basic", "en": "Basic", "de": "Basic", "fr": "Basic", "cn": "基础库"},
    "yes": {"pl": "tak", "en": "yes", "de": "ja", "fr": "oui", "cn": "是"},
    "s_busy": {"pl": "Szukam…", "en": "Searching…", "de": "Suche…", "fr": "Recherche…", "cn": "正在搜索…"},
    "s_found": {"pl": "Znaleziono: %d", "en": "Found: %d", "de": "Gefunden: %d", "fr": "Trouvés : %d", "cn": "找到：%d"},
    "s_none": {"pl": "Nic nie znaleziono.", "en": "Nothing found.", "de": "Nichts gefunden.", "fr": "Aucun résultat.",
               "cn": "未找到结果。"},
    "s_err": {"pl": "Błąd wyszukiwania: %s", "en": "Search error: %s", "de": "Suchfehler: %s",
              "fr": "Erreur de recherche : %s", "cn": "搜索错误：%s"},
    "s_added": {"pl": "Dodano do listy: %s\n", "en": "Added to the list: %s\n", "de": "Zur Liste hinzugefügt: %s\n",
                "fr": "Ajouté à la liste : %s\n", "cn": "已加入列表：%s\n"},
    "s_nosel": {"pl": "Zaznacz co najmniej jeden komponent.", "en": "Select at least one component.",
                "de": "Mindestens ein Bauteil auswählen.", "fr": "Sélectionnez au moins un composant.",
                "cn": "请至少选择一个元件。"},
    # log
    "installing": {"pl": "Instaluję easyeda2kicad...\n", "en": "Installing easyeda2kicad...\n",
                   "de": "Installiere easyeda2kicad...\n", "fr": "Installation d'easyeda2kicad...\n",
                   "cn": "正在安装 easyeda2kicad...\n"},
    "downloading": {"pl": "Pobieram %s...\n", "en": "Downloading %s...\n", "de": "Lade %s herunter...\n",
                    "fr": "Téléchargement de %s...\n", "cn": "正在下载 %s...\n"},
    "moved": {"pl": "%s -> folder %s\n", "en": "%s -> folder %s\n", "de": "%s -> Ordner %s\n",
              "fr": "%s -> dossier %s\n", "cn": "%s -> 文件夹 %s\n"},
    "nothing_got": {"pl": "%s: nic nie pobrano (kod %d)\n", "en": "%s: nothing downloaded (code %d)\n",
                    "de": "%s: nichts heruntergeladen (Code %d)\n", "fr": "%s : rien téléchargé (code %d)\n",
                    "cn": "%s：未下载任何内容（代码 %d）\n"},
    "move_err": {"pl": "%s: BŁĄD przenoszenia plików: %s\n", "en": "%s: ERROR moving files: %s\n",
                 "de": "%s: FEHLER beim Verschieben der Dateien: %s\n",
                 "fr": "%s : ERREUR lors du déplacement des fichiers : %s\n", "cn": "%s：移动文件出错：%s\n"},
    "end": {"pl": "--- koniec ---\n\n", "en": "--- done ---\n\n", "de": "--- fertig ---\n\n",
            "fr": "--- terminé ---\n\n", "cn": "--- 完成 ---\n\n"},
    "end_code": {"pl": "--- koniec (kod %d) ---\n\n", "en": "--- done (code %d) ---\n\n",
                 "de": "--- fertig (Code %d) ---\n\n", "fr": "--- terminé (code %d) ---\n\n",
                 "cn": "--- 完成（代码 %d）---\n\n"},
    "err": {"pl": "BŁĄD: %s\n", "en": "ERROR: %s\n", "de": "FEHLER: %s\n", "fr": "ERREUR : %s\n", "cn": "错误：%s\n"},
    "script_err": {"pl": "Nie zapisano {SKRYPT}: %s\n", "en": "Could not save {SKRYPT}: %s\n",
                   "de": "{SKRYPT} konnte nicht gespeichert werden: %s\n",
                   "fr": "Impossible d'enregistrer {SKRYPT} : %s\n",
                   "cn": "无法保存 {SKRYPT}：%s\n"},
    "data_for": {"pl": "Dane dla Altium: %s\n", "en": "Altium data: %s\n", "de": "Altium-Daten: %s\n",
                 "fr": "Données Altium : %s\n", "cn": "Altium 数据：%s\n"},
    "no_fp_sym": {"pl": "  brak footprintu i symbolu\n", "en": "  no footprint or symbol\n",
                  "de": "  kein Footprint und kein Symbol\n", "fr": "  ni empreinte ni symbole\n",
                  "cn": "  没有封装和符号\n"},
    "conv_err": {"pl": "BŁĄD konwersji %s: %s\n", "en": "Conversion ERROR %s: %s\n",
                 "de": "Konvertierungsfehler %s: %s\n", "fr": "ERREUR de conversion %s : %s\n",
                 "cn": "转换错误 %s：%s\n"},
    "script_info": {
        "pl": "Skrypt: %s\nW Altium: File > Open ten plik, potem File > Run Script > {PROC}\n\n",
        "en": "Script: %s\nIn Altium: File > Open this file, then File > Run Script > {PROC}\n\n",
        "de": "Skript: %s\nIn Altium: File > Open diese Datei, dann File > Run Script > {PROC}\n\n",
        "fr": "Script : %s\nDans Altium : File > Open ce fichier, puis File > Run Script > {PROC}\n\n",
        "cn": "脚本：%s\n在 Altium 中：File > Open 打开此文件，然后 File > Run Script > {PROC}\n\n"},
    "fp_info": {"pl": "  footprint %s: %d padów, model 3D: %s\n", "en": "  footprint %s: %d pads, 3D model: %s\n",
                "de": "  Footprint %s: %d Pads, 3D-Modell: %s\n", "fr": "  empreinte %s : %d pastilles, modèle 3D : %s\n",
                "cn": "  封装 %s：%d 个焊盘，3D 模型：%s\n"},
    "none": {"pl": "brak", "en": "none", "de": "keins", "fr": "aucun", "cn": "无"},
    "note": {"pl": "    uwaga: %s\n", "en": "    note: %s\n", "de": "    Hinweis: %s\n", "fr": "    remarque : %s\n",
             "cn": "    注意：%s\n"},
    "file_err": {"pl": "  BŁĄD %s: %s\n", "en": "  ERROR %s: %s\n", "de": "  FEHLER %s: %s\n",
                 "fr": "  ERREUR %s : %s\n", "cn": "  错误 %s：%s\n"},
    "sym_info": {"pl": "  symbol %s: %d pinów -> %s\n", "en": "  symbol %s: %d pins -> %s\n",
                 "de": "  Symbol %s: %d Pins -> %s\n", "fr": "  symbole %s : %d broches -> %s\n",
                 "cn": "  符号 %s：%d 个引脚 -> %s\n"},
    "no_fp": {"pl": "brak footprintu", "en": "no footprint", "de": "kein Footprint", "fr": "pas d'empreinte",
              "cn": "无封装"},
    # okna dialogowe
    "no_ids_t": {"pl": "Brak numerów", "en": "No part numbers", "de": "Keine Nummern", "fr": "Aucune référence",
                 "cn": "没有编号"},
    "no_ids": {"pl": "Wpisz co najmniej jeden numer LCSC, np. C2988369.",
               "en": "Enter at least one LCSC number, e.g. C2988369.",
               "de": "Mindestens eine LCSC-Nummer eingeben, z. B. C2988369.",
               "fr": "Saisissez au moins une référence LCSC, ex. C2988369.",
               "cn": "请至少输入一个 LCSC 编号，例如 C2988369。"},
    "nothing_t": {"pl": "Nic do pobrania", "en": "Nothing to download", "de": "Nichts herunterzuladen",
                  "fr": "Rien à télécharger", "cn": "没有可下载的内容"},
    "nothing": {"pl": "Zaznacz model 3D, footprint lub symbol.", "en": "Select 3D model, footprint or symbol.",
                "de": "3D-Modell, Footprint oder Symbol auswählen.",
                "fr": "Cochez modèle 3D, empreinte ou symbole.", "cn": "请勾选 3D 模型、封装或符号。"},
    "no_comp": {"pl": "W folderze nie ma pobranych komponentów.", "en": "There are no downloaded components in the folder.",
                "de": "Im Ordner sind keine heruntergeladenen Bauteile.",
                "fr": "Le dossier ne contient aucun composant téléchargé.", "cn": "文件夹中没有已下载的元件。"},
    "alt_done": {
        "pl": "Przygotowano komponentów: %d\n\nW Altium:\n1. File > Open > %s\n2. File > Run Script > {PROC}\n\n"
              "Skrypt wgra wszystkie nowe komponenty %s.\nTe, które już są, pominie.",
        "en": "Components prepared: %d\n\nIn Altium:\n1. File > Open > %s\n2. File > Run Script > {PROC}\n\n"
              "The script imports all new components %s.\nExisting ones are skipped.",
        "de": "Vorbereitete Bauteile: %d\n\nIn Altium:\n1. File > Open > %s\n2. File > Run Script > {PROC}\n\n"
              "Das Skript importiert alle neuen Bauteile %s.\nVorhandene werden übersprungen.",
        "fr": "Composants préparés : %d\n\nDans Altium :\n1. File > Open > %s\n2. File > Run Script > {PROC}\n\n"
              "Le script importe tous les nouveaux composants %s.\nCeux qui existent déjà sont ignorés.",
        "cn": "已准备元件：%d\n\n在 Altium 中：\n1. File > Open > %s\n2. File > Run Script > {PROC}\n\n"
              "脚本会导入所有新元件%s。\n已存在的元件会被跳过。"},
    "where_ws": {
        "pl": "do bibliotek przejściowych w _DoWorkspace i otworzy SchLib.\n"
              "Potem w tej SchLib: Tools > Migrate Library > Migrate – komponenty trafią do Workspace",
        "en": "into temporary libraries in _DoWorkspace and open the SchLib.\n"
              "Then, in that SchLib: Tools > Migrate Library > Migrate – the components go to the Workspace",
        "de": "in temporäre Bibliotheken in _DoWorkspace und öffnet die SchLib.\n"
              "Dann in dieser SchLib: Tools > Migrate Library > Migrate – die Bauteile landen im Workspace",
        "fr": "dans des bibliothèques temporaires dans _DoWorkspace et ouvre la SchLib.\n"
              "Ensuite, dans cette SchLib : Tools > Migrate Library > Migrate – les composants vont dans le Workspace",
        "cn": "到 _DoWorkspace 中的临时库，并打开 SchLib。\n然后在该 SchLib 中：Tools > Migrate Library > Migrate – 元件将进入 Workspace"},
    "where_my": {"pl": "do Twoich bibliotek:\n%s\n%s", "en": "into your libraries:\n%s\n%s",
                 "de": "in Ihre Bibliotheken:\n%s\n%s", "fr": "dans vos bibliothèques :\n%s\n%s",
                 "cn": "到你的库：\n%s\n%s"},
    "where_sep": {"pl": "do <nazwa>.PcbLib i <nazwa>.SchLib w folderze każdego komponentu",
                  "en": "into <name>.PcbLib and <name>.SchLib in each component's folder",
                  "de": "in <Name>.PcbLib und <Name>.SchLib im Ordner jedes Bauteils",
                  "fr": "dans <nom>.PcbLib et <nom>.SchLib dans le dossier de chaque composant",
                  "cn": "到每个元件文件夹中的 <名称>.PcbLib 和 <名称>.SchLib"},
    "lang_t": {"pl": "Język", "en": "Language", "de": "Sprache", "fr": "Langue", "cn": "语言"},
    # podglad
    "no_model": {"pl": "Brak modelu 3D", "en": "No 3D model", "de": "Kein 3D-Modell", "fr": "Aucun modèle 3D",
                 "cn": "没有 3D 模型"},
    "dims3d": {"pl": "%.2f x %.2f x %.2f (jedn. pliku)   mysz: obrót, kółko: zoom, dwuklik: reset",
               "en": "%.2f x %.2f x %.2f (file units)   drag: rotate, wheel: zoom, double-click: reset",
               "de": "%.2f x %.2f x %.2f (Dateieinheiten)   Ziehen: drehen, Rad: Zoom, Doppelklick: zurücksetzen",
               "fr": "%.2f x %.2f x %.2f (unités du fichier)   glisser : rotation, molette : zoom, double-clic : réinitialiser",
               "cn": "%.2f x %.2f x %.2f（文件单位）   拖动：旋转，滚轮：缩放，双击：复位"},
    "no_pads": {"pl": "Brak padów w pliku", "en": "No pads in file", "de": "Keine Pads in der Datei",
                "fr": "Aucune pastille dans le fichier", "cn": "文件中没有焊盘"},
    "dims_fp": {"pl": "%s   %.2f x %.2f mm   pady: %d", "en": "%s   %.2f x %.2f mm   pads: %d",
                "de": "%s   %.2f x %.2f mm   Pads: %d", "fr": "%s   %.2f x %.2f mm   pastilles : %d",
                "cn": "%s   %.2f x %.2f mm   焊盘：%d"},
    "from_wrl": {"pl": "  (podgląd z pliku .wrl o tej samej nazwie)", "en": "  (preview from the .wrl file of the same name)",
                 "de": "  (Vorschau aus der gleichnamigen .wrl-Datei)", "fr": "  (aperçu depuis le fichier .wrl du même nom)",
                 "cn": "  （预览来自同名 .wrl 文件）"},
    "no_wrl": {"pl": "  – brak pliku .wrl do podglądu", "en": "  – no .wrl file for preview",
               "de": "  – keine .wrl-Datei für die Vorschau", "fr": "  – pas de fichier .wrl pour l'aperçu",
               "cn": "  – 没有用于预览的 .wrl 文件"},
    "no_wrl_txt": {
        "pl": "Plik STEP nie ma obok pliku .wrl, więc nie ma podglądu.\nPobierz model ponownie z opcją 'Model 3D' (zapisuje STEP i WRL).",
        "en": "There is no .wrl file next to the STEP file, so there is no preview.\nDownload the model again with '3D model' checked (saves STEP and WRL).",
        "de": "Neben der STEP-Datei gibt es keine .wrl-Datei, daher keine Vorschau.\nModell erneut mit „3D-Modell“ herunterladen (speichert STEP und WRL).",
        "fr": "Aucun fichier .wrl à côté du fichier STEP, donc pas d'aperçu.\nRetéléchargez le modèle avec « Modèle 3D » coché (enregistre STEP et WRL).",
        "cn": "STEP 文件旁没有 .wrl 文件，因此无法预览。\n请勾选“3D 模型”重新下载（会保存 STEP 和 WRL）。"},
    "top_view": {"pl": "  (footprint, widok z góry)", "en": "  (footprint, top view)", "de": "  (Footprint, Draufsicht)",
                 "fr": "  (empreinte, vue de dessus)", "cn": "  （封装，俯视图）"},
    "read_err": {"pl": "  – błąd odczytu", "en": "  – read error", "de": "  – Lesefehler", "fr": "  – erreur de lecture",
                 "cn": "  – 读取错误"},
    "show_err": {"pl": "Nie udało się wyświetlić pliku:\n%s", "en": "Could not display the file:\n%s",
                 "de": "Datei konnte nicht angezeigt werden:\n%s", "fr": "Impossible d'afficher le fichier :\n%s",
                 "cn": "无法显示文件：\n%s"},
    "faces": {"pl": "   ścian: %d", "en": "   faces: %d", "de": "   Flächen: %d", "fr": "   faces : %d", "cn": "   面数：%d"},
    # uwagi konwersji (trafiaja tez do raportu w Altium - bez znakow spoza ASCII dla pl)
    "n_custom": {"pl": "pad %s mial ksztalt dowolny - zastapiony prostokatem %.2f x %.2f mm, sprawdz",
                 "en": "pad %s had a custom shape - replaced by a %.2f x %.2f mm rectangle, check it",
                 "de": "Pad %s hatte eine freie Form - ersetzt durch Rechteck %.2f x %.2f mm, bitte pruefen",
                 "fr": "la pastille %s avait une forme libre - remplacee par un rectangle %.2f x %.2f mm, a verifier",
                 "cn": "pad %s had a custom shape - replaced by a %.2f x %.2f mm rectangle, check it"},
    "n_nostep": {"pl": "brak pliku STEP modelu '%s' - pobierz z opcja Model 3D",
                 "en": "no STEP file for model '%s' - download with '3D model' checked",
                 "de": "keine STEP-Datei fuer Modell '%s' - mit '3D-Modell' herunterladen",
                 "fr": "pas de fichier STEP pour le modele '%s' - telecharger avec 'Modele 3D'",
                 "cn": "no STEP file for model '%s' - download with '3D model' checked"},
    "n_rot": {"pl": "model obrocony w KiCad o (%.0f, %.0f, %.0f) st. - sprawdz obrot w widoku 3D",
              "en": "model rotated in KiCad by (%.0f, %.0f, %.0f) deg - check rotation in 3D view",
              "de": "Modell in KiCad gedreht um (%.0f, %.0f, %.0f) Grad - Drehung in 3D-Ansicht pruefen",
              "fr": "modele tourne dans KiCad de (%.0f, %.0f, %.0f) deg - verifier la rotation en vue 3D",
              "cn": "model rotated in KiCad by (%.0f, %.0f, %.0f) deg - check rotation in 3D view"},
    "n_extends": {"pl": "symbol dziedziczy z innego (extends) - pominiety",
                  "en": "symbol extends another one - skipped",
                  "de": "Symbol erbt von einem anderen (extends) - uebersprungen",
                  "fr": "le symbole herite d'un autre (extends) - ignore",
                  "cn": "symbol extends another one - skipped"},
}

JEZYK = "pl"


def T(klucz, *arg):
    """Tekst w biezacym jezyku (z zapasem: angielski, potem klucz)."""
    d = TEKSTY.get(klucz, {})
    t = d.get(JEZYK) or d.get("en") or klucz
    t = t.replace("{SKRYPT}", "EasyEDA2Altium_Import.pas").replace("{PROC}", PROCEDURA.get(JEZYK, "ImportNew"))
    return t % arg if arg else t


def jezyk_systemu():
    import locale
    try:
        kod = (locale.getlocale()[0] or locale.getdefaultlocale()[0] or "").lower()
    except Exception:
        kod = ""
    for k, pref in (("pl", "pl"), ("de", "de"), ("fr", "fr"), ("cn", "zh"), ("pl", "polish"),
                    ("de", "german"), ("fr", "french"), ("cn", "chinese")):
        if kod.startswith(pref):
            return k
    return "en"


# ====================== wczytywanie plikow ======================
def wczytaj_wrl(sciezka):
    """Zwraca liste (kolor_rgb, punkty[(x,y,z)], sciany[[i,..]]) z pliku VRML 2.0."""
    with open(sciezka, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    ksztalty = []
    for blok in re.split(r"\bShape\s*\{", txt)[1:]:
        m = re.search(r"diffuseColor\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.eE+-]+)", blok)
        kolor = tuple(float(v) for v in m.groups()) if m else (0.6, 0.6, 0.6)
        mp = re.search(r"point\s*\[(.*?)\]", blok, re.S)
        mi = re.search(r"coordIndex\s*\[(.*?)\]", blok, re.S)
        if not mp or not mi:
            continue
        liczby = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", mp.group(1))]
        punkty = [tuple(liczby[i:i + 3]) for i in range(0, len(liczby) - 2, 3)]
        sciany, biez = [], []
        for v in re.findall(r"-?\d+", mi.group(1)):
            v = int(v)
            if v < 0:
                if len(biez) >= 3:
                    sciany.append(biez)
                biez = []
            elif v < len(punkty):
                biez.append(v)
        if len(biez) >= 3:
            sciany.append(biez)
        if sciany:
            ksztalty.append((kolor, punkty, sciany))
    return ksztalty


def _liczby(s):
    return [float(v) for v in re.findall(r"[-+]?\d*\.?\d+", s)]


def wczytaj_kicad_mod(sciezka):
    """Zwraca slownik: pady, linie, kola, luki, nazwa."""
    with open(sciezka, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    wynik = {"pady": [], "linie": [], "kola": [], "nazwa": ""}
    m = re.search(r'\((?:footprint|module)\s+"?([^"\s)]+)', txt)
    if m:
        wynik["nazwa"] = m.group(1)
    # pady
    for m in re.finditer(r'\(pad\s+"?([^"\s]*)"?\s+(\w+)\s+(\w+)(.*?)\(layers', txt, re.S):
        nazwa, typ, ksztalt, reszta = m.groups()
        at = re.search(r"\(at\s+([^)]*)\)", reszta)
        size = re.search(r"\(size\s+([^)]*)\)", reszta)
        drill = re.search(r"\(drill\s+([^)]*)\)", reszta)
        if not at or not size:
            continue
        a = _liczby(at.group(1))
        s = _liczby(size.group(1))
        d = _liczby(drill.group(1)) if drill else []
        wynik["pady"].append({
            "nazwa": nazwa, "typ": typ, "ksztalt": ksztalt,
            "x": a[0], "y": a[1], "rot": a[2] if len(a) > 2 else 0.0,
            "w": s[0], "h": s[1] if len(s) > 1 else s[0],
            "otwor": d,
        })
    # linie i kola (opis, obrys, fab)
    for m in re.finditer(r"\(fp_line\s+\(start\s+([^)]*)\)\s*\(end\s+([^)]*)\)(.*?)\(layer\s+\"?([\w.]+)", txt, re.S):
        a, b = _liczby(m.group(1)), _liczby(m.group(2))
        wynik["linie"].append((a[0], a[1], b[0], b[1], m.group(4)))
    for m in re.finditer(r"\(fp_circle\s+\(center\s+([^)]*)\)\s*\(end\s+([^)]*)\)(.*?)\(layer\s+\"?([\w.]+)", txt, re.S):
        c, e = _liczby(m.group(1)), _liczby(m.group(2))
        wynik["kola"].append((c[0], c[1], math.hypot(e[0] - c[0], e[1] - c[1]), m.group(4)))
    return wynik


# ====================== konwersja do Altium ======================
# Program nie zapisuje plikow .PcbLib/.SchLib bezposrednio (zamkniety format
# binarny Altium). Zamiast tego zapisuje dane kazdego komponentu w pliku .e2a
# (prosty tekst), a jeden skrypt DelphiScript EasyEDA2Altium_Import.pas czyta wszystkie
# pliki .e2a z folderu, rysuje footprinty (pady, otwory, opis, model STEP)
# i symbole (piny, grafika) i laczy symbole z footprintami.

def sexpr(txt):
    """Prosty parser S-wyrazen KiCad -> zagniezdzone listy stringow."""
    stos = [[]]
    for t in re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', txt):
        if t == "(":
            stos.append([])
        elif t == ")":
            if len(stos) > 1:
                w = stos.pop()
                stos[-1].append(w)
        elif t.startswith('"'):
            stos[-1].append(re.sub(r'\\(.)', r'\1', t[1:-1]))
        else:
            stos[-1].append(t)
    return stos[0][0] if stos[0] and isinstance(stos[0][0], list) else []


def _wezel(n, klucz):
    for e in n[1:] if isinstance(n, list) else []:
        if isinstance(e, list) and e and e[0] == klucz:
            return e
    return None


def _wezly(n, klucz):
    return [e for e in n[1:] if isinstance(e, list) and e and e[0] == klucz]


def _f(v, dom=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return dom


def _xy(n, klucz):
    w = _wezel(n, klucz)
    return (_f(w[1]), _f(w[2])) if w and len(w) >= 3 else None


def _szer(n, dom=0.12):
    w = _wezel(n, "width")
    if w is None:
        s = _wezel(n, "stroke")
        w = _wezel(s, "width") if s else None
    v = _f(w[1], dom) if w and len(w) > 1 else dom
    return v if v > 0 else dom


def _ukryte(n):
    if "hide" in n[1:]:
        return True
    h = _wezel(n, "hide")
    return bool(h) and (len(h) == 1 or h[1] == "yes")


def _luk_3pkt(p1, p2, p3):
    """Srodek, promien, kat poczatku i konca (CCW, w stopniach) luku przez 3 punkty (y w gore)."""
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-12:
        return None
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1 = math.degrees(math.atan2(y1 - uy, x1 - ux)) % 360
    a3 = math.degrees(math.atan2(y3 - uy, x3 - ux)) % 360
    ccw = (x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1) > 0
    return (ux, uy, r, a1, a3) if ccw else (ux, uy, r, a3, a1)


WARSTWY = {"F.Cu": 1, "B.Cu": 2, "F.SilkS": 3, "F.Silkscreen": 3, "B.SilkS": 4, "B.Silkscreen": 4,
           "F.Paste": 5, "B.Paste": 6, "F.Mask": 7, "B.Mask": 8,
           "F.Fab": 13, "B.Fab": 13, "F.CrtYd": 15, "B.CrtYd": 15, "F.Courtyard": 15, "B.Courtyard": 15}


def bbox_step(sciezka):
    """(xmin,xmax,ymin,ymax,zmin,zmax) w mm z wierzcholkow pliku STEP albo None."""
    try:
        with open(sciezka, encoding="latin-1", errors="replace") as f:
            txt = f.read()
    except OSError:
        return None
    pkt = {}
    for m in re.finditer(r"#(\d+)\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)", txt):
        v = _liczby(m.group(2).replace("E", "e"))
        if len(v) == 3:
            pkt[m.group(1)] = v
    wierz = [pkt[m.group(1)] for m in re.finditer(r"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)", txt)
             if m.group(1) in pkt] or list(pkt.values())
    if not wierz:
        return None
    k = 25.4 if re.search(r"CONVERSION_BASED_UNIT\s*\(\s*'INCH'", txt, re.I) else 1.0
    xs, ys, zs = zip(*wierz)
    return (min(xs) * k, max(xs) * k, min(ys) * k, max(ys) * k, min(zs) * k, max(zs) * k)


def bbox_wrl(sciezka):
    """(xmin,xmax,ymin,ymax,zmin,zmax) w mm z pliku WRL (1 jednostka = 2.54 mm) albo None."""
    try:
        pts = [p for _, punkty, _ in wczytaj_wrl(sciezka) for p in punkty]
    except OSError:
        return None
    if not pts:
        return None
    xs, ys, zs = zip(*pts)
    return tuple(v * 2.54 for v in (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))


def _znajdz_model(nazwa, foldery):
    step = wrl = None
    for fold in foldery:
        if not os.path.isdir(fold):
            continue
        for ext in (".step", ".stp", ".STEP", ".STP"):
            p = os.path.join(fold, nazwa + ext)
            if step is None and os.path.exists(p):
                step = p
        p = os.path.join(fold, nazwa + ".wrl")
        if wrl is None and os.path.exists(p):
            wrl = p
    return step, wrl


def footprint_do_danych(sciezka, foldery_3d):
    """Czyta .kicad_mod -> slownik z obiektami w ukladzie Altium (mm, os Y w gore)."""
    with open(sciezka, encoding="utf-8", errors="replace") as f:
        root = sexpr(f.read())
    if not root or root[0] not in ("module", "footprint"):
        raise ValueError("to nie jest footprint KiCad")
    nazwa = root[1].split(":")[-1]
    d = {"nazwa": nazwa, "opis": "", "pady": [], "linie": [], "luki": [], "regiony": [],
         "model": None, "uwagi": []}
    w = _wezel(root, "descr")
    if w and len(w) > 1:
        d["opis"] = w[1]
    for e in root[1:]:
        if isinstance(e, list) and e and e[0] == "property" and len(e) > 2 and e[1] in ("LCSC Part", "MPN"):
            d["opis"] = (d["opis"] + " " + e[1] + ": " + e[2]).strip()

    for p in _wezly(root, "pad"):
        if len(p) < 4:
            continue
        num, typ, ksz = p[1], p[2], p[3]
        at = _wezel(p, "at")
        size = _wezel(p, "size")
        if not at or not size:
            continue
        x, y = _f(at[1]), -_f(at[2])
        rot = _f(at[3]) if len(at) > 3 and not isinstance(at[3], list) else 0.0
        sw, sh = _f(size[1]), _f(size[2]) if len(size) > 2 else _f(size[1])
        lay = _wezel(p, "layers") or ["layers"]
        lay = [v for v in lay[1:] if isinstance(v, str)]
        ksztalt = 1 if ksz in ("rect", "roundrect", "trapezoid") else 2
        if ksz == "custom":
            prim = _wezel(p, "primitives")
            pts = []
            for gp in (_wezly(prim, "gr_poly") if prim else []):
                for xy in _wezly(_wezel(gp, "pts") or ["pts"], "xy"):
                    pts.append((_f(xy[1]), _f(xy[2])))
            if pts:
                xs = [q[0] for q in pts] + [sw / 2, -sw / 2]
                ys = [q[1] for q in pts] + [sh / 2, -sh / 2]
                c, s_ = math.cos(math.radians(-rot)), math.sin(math.radians(-rot))
                cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                # srodek prostokata obejmujacego, przeniesiony do ukladu Altium
                x += cx * c - cy * s_
                y -= cx * s_ + cy * c
                sw, sh = max(xs) - min(xs), max(ys) - min(ys)
            ksztalt = 1
            d["uwagi"].append(T("n_custom", num, sw, sh))
        dr = _wezel(p, "drill")
        wiertlo = slot = slot_rot = 0.0
        if typ in ("thru_hole", "np_thru_hole"):
            if dr:
                v = [_f(a) for a in dr[1:] if isinstance(a, str) and a != "oval"]
                if "oval" in dr and len(v) >= 2:
                    a, b = v[0], v[1]
                    wiertlo, slot = min(a, b), max(a, b)
                    slot_rot = 0.0 if a >= b else 90.0
                    if abs(a - b) < 1e-6:
                        slot = 0.0
                elif v:
                    wiertlo = v[0]
            metal = typ == "thru_hole" and not (num == "" and max(sw, sh) <= wiertlo + 1e-6)
            rodzaj = 3
        else:
            metal = True
            rodzaj = 2 if ("B.Cu" in lay and "F.Cu" not in lay) else 1
        d["pady"].append((num, x, y, sw, sh, rot, ksztalt, rodzaj, wiertlo, slot, slot_rot, metal))

    def warstwa(n):
        l = _wezel(n, "layer")
        return WARSTWY.get(l[1], 21) if l and len(l) > 1 else 21

    for n in _wezly(root, "fp_line"):
        a, b = _xy(n, "start"), _xy(n, "end")
        if a and b:
            d["linie"].append((a[0], -a[1], b[0], -b[1], _szer(n), warstwa(n)))
    for n in _wezly(root, "fp_rect"):
        a, b = _xy(n, "start"), _xy(n, "end")
        if a and b:
            x1, y1, x2, y2 = a[0], -a[1], b[0], -b[1]
            for q in ((x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)):
                d["linie"].append(q + (_szer(n), warstwa(n)))
    for n in _wezly(root, "fp_circle"):
        c, e = _xy(n, "center"), _xy(n, "end")
        if c and e:
            d["luki"].append((c[0], -c[1], math.hypot(e[0] - c[0], e[1] - c[1]), 0.0, 360.0, _szer(n), warstwa(n)))
    for n in _wezly(root, "fp_arc"):
        s, m_, e = _xy(n, "start"), _xy(n, "mid"), _xy(n, "end")
        if m_ and s and e:                         # KiCad 6+: poczatek, srodek, koniec luku
            trzy = (s, m_, e)
        elif s and e:                              # KiCad 5: srodek, poczatek, kat
            kat = _f((_wezel(n, "angle") or [0, 0])[1])
            def obr(t):
                r = math.radians(t)
                dx, dy = e[0] - s[0], e[1] - s[1]
                return (s[0] + dx * math.cos(r) - dy * math.sin(r), s[1] + dx * math.sin(r) + dy * math.cos(r))
            trzy = (e, obr(kat / 2), obr(kat))
        else:
            continue
        l = _luk_3pkt(*[(q[0], -q[1]) for q in trzy])
        if l:
            d["luki"].append(l + (_szer(n), warstwa(n)))
    for n in _wezly(root, "fp_poly"):
        pts = [(_f(xy[1]), -_f(xy[2])) for xy in _wezly(_wezel(n, "pts") or ["pts"], "xy")]
        if len(pts) >= 3:
            d["regiony"].append((warstwa(n), pts))

    mod = _wezel(root, "model")
    if mod and len(mod) > 1:
        sciezka_m = mod[1]
        nazwa_m = os.path.splitext(os.path.basename(sciezka_m.replace("\\", "/")))[0]
        foldery = [os.path.dirname(re.sub(r"\$\{[^}]*\}", "", sciezka_m))] + list(foldery_3d)
        step, wrl = _znajdz_model(nazwa_m, foldery)
        off = _wezel(mod, "offset") or _wezel(mod, "at")
        off = [_f(v) for v in _wezel(off, "xyz")[1:4]] if off and _wezel(off, "xyz") else [0, 0, 0]
        rot = _wezel(mod, "rotate")
        rot = [_f(v) for v in _wezel(rot, "xyz")[1:4]] if rot and _wezel(rot, "xyz") else [0, 0, 0]
        rot = [((v + 180) % 360) - 180 for v in rot]
        if step is None:
            d["uwagi"].append(T("n_nostep", nazwa_m))
        else:
            bs = bbox_step(step)
            bw = bbox_wrl(wrl) if wrl else None
            centruj, cx, cy, dz, wys = False, 0.0, 0.0, off[2], 0.0
            if bs:
                centruj = True
                if bw:   # WRL z easyeda2kicad jest juz dobrze polozony wzgledem padow
                    cx, cy = (bw[0] + bw[1]) / 2, (bw[2] + bw[3]) / 2
                    dz = bw[4] - bs[4]
                else:    # bez WRL: poczatek STEP w 0,0 + przesuniecie z KiCad
                    cx, cy = (bs[0] + bs[1]) / 2 + off[0], (bs[2] + bs[3]) / 2 + off[1]
                wys = bs[5] - bs[4] + max(0.0, dz + bs[4])
            if any(abs(v) > 0.01 for v in rot):
                d["uwagi"].append(T("n_rot", *rot))
            d["model"] = (os.path.normpath(os.path.abspath(step)), centruj, cx, cy, dz, rot, wys)
    return d


def symbole_do_danych(sciezka):
    """Czyta .kicad_sym -> lista slownikow symboli (mils, os Y w gore jak w Altium)."""
    with open(sciezka, encoding="utf-8", errors="replace") as f:
        root = sexpr(f.read())
    if not root or root[0] != "kicad_symbol_lib":
        raise ValueError("to nie jest biblioteka symboli KiCad")
    mil = lambda v: int(round(_f(v) / 0.0254))
    wynik = []
    for s in _wezly(root, "symbol"):
        nazwa = s[1].split(":")[-1]
        sym = {"nazwa": nazwa, "param": {}, "piny": [], "grafika": [], "czesci": 1, "uwagi": []}
        for pr in _wezly(s, "property"):
            if len(pr) > 2:
                sym["param"][pr[1]] = pr[2]
        pn = _wezel(s, "pin_names")
        ukryj_nazwy = bool(pn) and _ukryte(pn)
        pnum = _wezel(s, "pin_numbers")
        ukryj_numery = bool(pnum) and _ukryte(pnum)
        if _wezel(s, "extends"):
            sym["uwagi"].append(T("n_extends"))
            continue
        podsym = _wezly(s, "symbol") or [["symbol", nazwa + "_1_1"] + s[2:]]
        max_u = 1
        for ps in podsym:
            m = re.search(r"_(\d+)_(\d+)$", ps[1])
            u, styl = (int(m.group(1)), int(m.group(2))) if m else (1, 1)
            if styl > 1:
                continue      # widok De Morgan - pomijamy
            max_u = max(max_u, u)
            for e in ps[2:]:
                if not isinstance(e, list) or not e:
                    continue
                k = e[0]
                if k == "pin":
                    at = _wezel(e, "at")
                    ln = _f((_wezel(e, "length") or [0, 2.54])[1])
                    nm = (_wezel(e, "name") or ["name", ""])[1]
                    nr = (_wezel(e, "number") or ["number", ""])[1]
                    kat = int(round(_f(at[3]) if len(at) > 3 else 0)) % 360
                    x, y = _f(at[1]), _f(at[2])
                    # KiCad: punkt (at) = koniec elektryczny, kat = kierunek do korpusu;
                    # Altium: Location = koniec przy korpusie, orientacja = kierunek do konca elektrycznego
                    bx = x + ln * math.cos(math.radians(kat))
                    by = y + ln * math.sin(math.radians(kat))
                    sym["piny"].append({"u": u, "nr": nr, "nazwa": "" if nm == "~" else nm,
                                        "x": mil(bx), "y": mil(by), "dl": mil(ln),
                                        "or": ((kat + 180) % 360) // 90, "typ": e[1] if len(e) > 1 else "passive",
                                        "ukryty": _ukryte(e), "pokaz_n": not ukryj_nazwy,
                                        "pokaz_d": not ukryj_numery})
                elif k == "rectangle":
                    a, b = _xy(e, "start"), _xy(e, "end")
                    if a and b:
                        fill = (_wezel(_wezel(e, "fill") or ["fill"], "type") or ["type", "none"])[1]
                        sym["grafika"].append(("prost", u, mil(min(a[0], b[0])), mil(min(a[1], b[1])),
                                               mil(max(a[0], b[0])), mil(max(a[1], b[1])), fill != "none"))
                elif k in ("polyline", "bezier"):
                    pts = [(mil(xy[1]), mil(xy[2])) for xy in _wezly(_wezel(e, "pts") or ["pts"], "xy")]
                    fill = (_wezel(_wezel(e, "fill") or ["fill"], "type") or ["type", "none"])[1]
                    if len(pts) >= 2:
                        sym["grafika"].append(("wielob" if fill != "none" and len(pts) >= 3 else "linia", u, pts))
                elif k == "circle":
                    c = _xy(e, "center")
                    r = _f((_wezel(e, "radius") or [0, 0])[1])
                    if c:
                        sym["grafika"].append(("luk", u, mil(c[0]), mil(c[1]), mil(r), 0.0, 360.0))
                elif k == "arc":
                    a, m_, b = _xy(e, "start"), _xy(e, "mid"), _xy(e, "end")
                    if a and m_ and b:
                        l = _luk_3pkt(a, m_, b)
                        if l:
                            sym["grafika"].append(("luk", u, mil(l[0]), mil(l[1]), mil(l[2]), l[3], l[4]))
                elif k == "text" and len(e) > 1:
                    at = _wezel(e, "at")
                    if at:
                        sym["grafika"].append(("tekst", u, mil(at[1]), mil(at[2]), e[1]))
        sym["czesci"] = max_u
        if max_u == 1:   # jedna czesc: elementy wspolne (_0_) naleza do czesci 1
            for p in sym["piny"]:
                p["u"] = 1
            sym["grafika"] = [(g[0], 1) + tuple(g[2:]) for g in sym["grafika"]]
        wynik.append(sym)
    return wynik


def _pstr(s):
    """String Pascala (apostrofy podwojone, bez znakow nowej linii)."""
    return "'" + str(s).replace("'", "''").replace("\r", " ").replace("\n", " ") + "'"


def _pn(v):
    t = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if t in ("", "-0") else t


def _nazwa_pinu_altium(n):
    # KiCad ~{RST} (kreska nad) -> Altium R\S\T\
    return re.sub(r"~\{([^}]*)\}", lambda m: "".join(ch + "\\" for ch in m.group(1)), n)


TYPY_PINOW = {"input": 1, "output": 2, "bidirectional": 3, "tri_state": 4, "passive": 5,
              "power_in": 6, "power_out": 6, "open_collector": 7, "open_emitter": 8}

PAS_IMPORT = r"""@NAGLOWEK@
Const
  E2A_FOLDER   = @FOLDER_S@;
  E2A_MOJA_PCB = @MOJA_PCB@;
  E2A_MOJA_SCH = @MOJA_SCH@;
  E2A_WORKSPACE = @WORKSPACE@;

Var
  E2A_Raport  : TStringList;
  E2A_PcbDoc  : IServerDocument;
  E2A_SchDoc  : IServerDocument;
  E2A_DefFP   : IPCB_LibComponent;
  E2A_DefSY   : ISch_Component;
  E2A_IleFP   : Integer;
  E2A_IleSym  : Integer;

Procedure E2A_Log(S : String);
Begin
  If E2A_Raport <> Nil Then E2A_Raport.Add(S);
End;

Procedure E2A_Podziel(S : String; L : TStringList);
Var
  T : String;
  P : Integer;
Begin
  L.Clear;
  T := S;
  P := Pos(#9, T);
  While P > 0 Do
  Begin
    L.Add(Copy(T, 1, P - 1));
    T := Copy(T, P + 1, Length(T));
    P := Pos(#9, T);
  End;
  L.Add(T);
End;

{ liczba calkowita z pliku: mikrometry / tysiecne czesci stopnia -> mm / stopnie }
Function E2A_K(S : String) : Double;
Begin
  Result := StrToInt(S) / 1000;
End;

Function E2A_Warstwa(K : Integer) : TLayer;
Begin
  Case K Of
    1  : Result := eTopLayer;
    2  : Result := eBottomLayer;
    3  : Result := eTopOverlay;
    4  : Result := eBottomOverlay;
    5  : Result := eTopPaste;
    6  : Result := eBottomPaste;
    7  : Result := eTopSolder;
    8  : Result := eBottomSolder;
    13 : Result := eMechanical13;
    15 : Result := eMechanical15;
  Else
    Result := eMechanical1;
  End;
End;

{ ---------------- footprint ---------------- }

{ PAD nazwa x y w h rot ksztalt(1 prost, 2 owal) rodzaj(1 SMD gora, 2 SMD dol, 3 THT) wiertlo slot slotrot metal }
Procedure E2A_Pad(Lib : IPCB_Library; FP : IPCB_LibComponent; L : TStringList);
Var
  Pad : IPCB_Pad;
  Sh  : TShape;
  Rodzaj : Integer;
Begin
  Pad := PCBServer.PCBObjectFactory(ePadObject, eNoDimension, eCreate_Default);
  If L[7] = '1' Then Sh := eRectangular Else Sh := eRounded;
  Rodzaj := StrToInt(L[8]);
  Pad.Mode := ePadMode_Simple;
  Pad.X := Lib.Board.XOrigin + MMsToCoord(E2A_K(L[2]));
  Pad.Y := Lib.Board.YOrigin + MMsToCoord(E2A_K(L[3]));
  Pad.TopShape := Sh;
  Pad.TopXSize := MMsToCoord(E2A_K(L[4]));
  Pad.TopYSize := MMsToCoord(E2A_K(L[5]));
  If Rodzaj = 3 Then
  Begin
    Pad.Layer := eMultiLayer;
    Pad.MidShape := Sh;
    Pad.MidXSize := Pad.TopXSize;
    Pad.MidYSize := Pad.TopYSize;
    Pad.BotShape := Sh;
    Pad.BotXSize := Pad.TopXSize;
    Pad.BotYSize := Pad.TopYSize;
    Pad.HoleSize := MMsToCoord(E2A_K(L[9]));
    If StrToInt(L[10]) > 0 Then
    Begin
      Pad.HoleType := eSlotHole;
      Pad.HoleWidth := MMsToCoord(E2A_K(L[10]));
      Pad.HoleRotation := E2A_K(L[11]);
    End;
    Pad.Plated := (L[12] = '1');
  End
  Else
  Begin
    Pad.HoleSize := 0;
    If Rodzaj = 2 Then Pad.Layer := eBottomLayer Else Pad.Layer := eTopLayer;
  End;
  Pad.Rotation := E2A_K(L[6]);
  Pad.Name := L[1];
  FP.AddPCBObject(Pad);
  PCBServer.SendMessageToRobots(FP.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, Pad.I_ObjectAddress);
End;

{ LINE x1 y1 x2 y2 szer warstwa }
Procedure E2A_Linia(Lib : IPCB_Library; FP : IPCB_LibComponent; L : TStringList);
Var
  T : IPCB_Track;
Begin
  T := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
  T.X1 := Lib.Board.XOrigin + MMsToCoord(E2A_K(L[1]));
  T.Y1 := Lib.Board.YOrigin + MMsToCoord(E2A_K(L[2]));
  T.X2 := Lib.Board.XOrigin + MMsToCoord(E2A_K(L[3]));
  T.Y2 := Lib.Board.YOrigin + MMsToCoord(E2A_K(L[4]));
  T.Width := MMsToCoord(E2A_K(L[5]));
  T.Layer := E2A_Warstwa(StrToInt(L[6]));
  FP.AddPCBObject(T);
  PCBServer.SendMessageToRobots(FP.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, T.I_ObjectAddress);
End;

{ ARC xc yc r kat1 kat2 szer warstwa }
Procedure E2A_Luk(Lib : IPCB_Library; FP : IPCB_LibComponent; L : TStringList);
Var
  A : IPCB_Arc;
Begin
  A := PCBServer.PCBObjectFactory(eArcObject, eNoDimension, eCreate_Default);
  A.XCenter := Lib.Board.XOrigin + MMsToCoord(E2A_K(L[1]));
  A.YCenter := Lib.Board.YOrigin + MMsToCoord(E2A_K(L[2]));
  A.Radius := MMsToCoord(E2A_K(L[3]));
  A.StartAngle := E2A_K(L[4]);
  A.EndAngle := E2A_K(L[5]);
  A.LineWidth := MMsToCoord(E2A_K(L[6]));
  A.Layer := E2A_Warstwa(StrToInt(L[7]));
  FP.AddPCBObject(A);
  PCBServer.SendMessageToRobots(FP.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, A.I_ObjectAddress);
End;

{ REG warstwa x1;y1;x2;y2;... }
Procedure E2A_Region(Lib : IPCB_Library; FP : IPCB_LibComponent; L : TStringList);
Var
  Reg  : IPCB_Region;
  Cont : IPCB_Contour;
  P    : TStringList;
  I    : Integer;
Begin
  P := TStringList.Create;
  Try
    P.Delimiter := ';';
    P.DelimitedText := L[2];
    Reg := PCBServer.PCBObjectFactory(eRegionObject, eNoDimension, eCreate_Default);
    Cont := PCBServer.PCBContourFactory;
    I := 0;
    While I + 1 < P.Count Do
    Begin
      Cont.AddPoint(Lib.Board.XOrigin + MMsToCoord(E2A_K(P[I])), Lib.Board.YOrigin + MMsToCoord(E2A_K(P[I + 1])));
      I := I + 2;
    End;
    Reg.SetOutlineContour(Cont);
    Reg.Layer := E2A_Warstwa(StrToInt(L[1]));
    FP.AddPCBObject(Reg);
    PCBServer.SendMessageToRobots(FP.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, Reg.I_ObjectAddress);
  Except
    E2A_Log(FP.Name + ': nie udalo sie dodac wypelnionego ksztaltu');
  End;
  P.Free;
End;

{ STEP plik centruj cx cy dz rx ry rz }
Procedure E2A_Step(Lib : IPCB_Library; FP : IPCB_LibComponent; L : TStringList; Kat : String);
Var
  Body  : IPCB_ComponentBody;
  Model : IPCB_Model;
  R     : TCoordRect;
  Plik  : String;
Begin
  Plik := L[1];
  If (Pos(':', Plik) = 0) And (Copy(Plik, 1, 1) <> '\') Then Plik := Kat + Plik;
  If Not FileExists(Plik) Then
  Begin
    E2A_Log(FP.Name + ': brak pliku modelu ' + Plik);
    Exit;
  End;
  Try
    Body := PCBServer.PCBObjectFactory(eComponentBodyObject, eNoDimension, eCreate_Default);
    Model := Body.ModelFactory_FromFilename(Plik, False);
    Body.SetState_FromModel;
    Model.SetState(E2A_K(L[6]), E2A_K(L[7]), E2A_K(L[8]), MMsToCoord(E2A_K(L[5])));
    Body.Model := Model;
    FP.AddPCBObject(Body);
    PCBServer.SendMessageToRobots(FP.I_ObjectAddress, c_Broadcast, PCBM_BoardRegisteration, Body.I_ObjectAddress);
    If L[2] = '1' Then
    Begin
      R := Body.BoundingRectangle;
      Body.MoveByXY(Lib.Board.XOrigin + MMsToCoord(E2A_K(L[3])) - (R.Left + R.Right) Div 2,
                    Lib.Board.YOrigin + MMsToCoord(E2A_K(L[4])) - (R.Bottom + R.Top) Div 2);
    End;
  Except
    E2A_Log(FP.Name + ': model STEP nie zostal wstawiony - dodaj recznie: Place > 3D Body > ' + Plik);
  End;
End;

Function E2A_JestFP(Lib : IPCB_Library; Nazwa : String) : Boolean;
Begin
  Result := False;
  Try
    Result := Lib.GetComponentByName(Nazwa) <> Nil;
  Except
  End;
End;

Function E2A_NowyFP(Lib : IPCB_Library; L : TStringList) : IPCB_LibComponent;
Var
  FP : IPCB_LibComponent;
Begin
  FP := PCBServer.CreatePCBLibComp;
  FP.Name := L[1];
  FP.Description := L[2];
  If StrToInt(L[3]) > 0 Then FP.Height := MMsToCoord(E2A_K(L[3]));
  Lib.RegisterComponent(FP);
  PCBServer.PreProcess;
  FP.BeginModify;
  Result := FP;
End;

{ ---------------- symbol ---------------- }

{ PIN czesc nr nazwa x y dl orient typ ukryty pokazNazwe pokazNumer }
Procedure E2A_Pin(C : ISch_Component; L : TStringList);
Var
  Pin : ISch_Pin;
Begin
  Pin := SchServer.SchObjectFactory(ePin, eCreate_Default);
  Pin.Designator := L[2];
  Pin.Name := L[3];
  Pin.Location := Point(MilsToCoord(StrToInt(L[4])), MilsToCoord(StrToInt(L[5])));
  Case StrToInt(L[7]) Of
    0 : Pin.Orientation := eRotate0;
    1 : Pin.Orientation := eRotate90;
    2 : Pin.Orientation := eRotate180;
  Else
    Pin.Orientation := eRotate270;
  End;
  Pin.PinLength := MilsToCoord(StrToInt(L[6]));
  Case StrToInt(L[8]) Of
    1 : Pin.Electrical := eElectricInput;
    2 : Pin.Electrical := eElectricOutput;
    3 : Pin.Electrical := eElectricIO;
    4 : Pin.Electrical := eElectricHiZ;
    6 : Pin.Electrical := eElectricPower;
    7 : Pin.Electrical := eElectricOpenCollector;
    8 : Pin.Electrical := eElectricOpenEmitter;
  Else
    Pin.Electrical := eElectricPassive;
  End;
  Pin.ShowName := (L[10] = '1');
  Pin.ShowDesignator := (L[11] = '1');
  If L[9] = '1' Then Pin.IsHidden := True;
  Pin.OwnerPartId := StrToInt(L[1]);
  Pin.OwnerPartDisplayMode := C.DisplayMode;
  C.AddSchObject(Pin);
End;

{ RECT czesc x1 y1 x2 y2 wypelnienie }
Procedure E2A_Prost(C : ISch_Component; L : TStringList);
Var
  R : ISch_Rectangle;
Begin
  R := SchServer.SchObjectFactory(eRectangle, eCreate_Default);
  R.Location := Point(MilsToCoord(StrToInt(L[2])), MilsToCoord(StrToInt(L[3])));
  R.Corner := Point(MilsToCoord(StrToInt(L[4])), MilsToCoord(StrToInt(L[5])));
  R.LineWidth := eSmall;
  R.Color := $000080;
  R.AreaColor := $B0FFFF;
  R.IsSolid := (L[6] = '1');
  R.OwnerPartId := StrToInt(L[1]);
  R.OwnerPartDisplayMode := C.DisplayMode;
  C.AddSchObject(R);
End;

{ POLY czesc wypelnienie x1;y1;x2;y2;... }
Procedure E2A_Lamana(C : ISch_Component; L : TStringList);
Var
  PL : ISch_Polyline;
  P  : TStringList;
  I, N : Integer;
Begin
  P := TStringList.Create;
  P.Delimiter := ';';
  P.DelimitedText := L[3];
  N := P.Count Div 2;
  If L[2] = '1' Then
  Begin
    PL := SchServer.SchObjectFactory(ePolygon, eCreate_Default);
    PL.IsSolid := True;
    PL.AreaColor := $B0FFFF;
  End
  Else
    PL := SchServer.SchObjectFactory(ePolyline, eCreate_Default);
  PL.VerticesCount := N;
  For I := 1 To N Do
    PL.Vertex[I] := Point(MilsToCoord(StrToInt(P[2 * I - 2])), MilsToCoord(StrToInt(P[2 * I - 1])));
  PL.LineWidth := eSmall;
  PL.Color := $000080;
  PL.OwnerPartId := StrToInt(L[1]);
  PL.OwnerPartDisplayMode := C.DisplayMode;
  C.AddSchObject(PL);
  P.Free;
End;

{ SARC czesc x y r kat1 kat2 }
Procedure E2A_SLuk(C : ISch_Component; L : TStringList);
Var
  A : ISch_Arc;
Begin
  A := SchServer.SchObjectFactory(eArc, eCreate_Default);
  A.Location := Point(MilsToCoord(StrToInt(L[2])), MilsToCoord(StrToInt(L[3])));
  A.Radius := MilsToCoord(StrToInt(L[4]));
  A.StartAngle := E2A_K(L[5]);
  A.EndAngle := E2A_K(L[6]);
  A.LineWidth := eSmall;
  A.Color := $000080;
  A.OwnerPartId := StrToInt(L[1]);
  A.OwnerPartDisplayMode := C.DisplayMode;
  C.AddSchObject(A);
End;

{ TEXT czesc x y tekst }
Procedure E2A_Tekst(C : ISch_Component; L : TStringList);
Var
  T : ISch_Label;
Begin
  T := SchServer.SchObjectFactory(eLabel, eCreate_Default);
  T.Location := Point(MilsToCoord(StrToInt(L[2])), MilsToCoord(StrToInt(L[3])));
  T.Text := L[4];
  T.OwnerPartId := StrToInt(L[1]);
  T.OwnerPartDisplayMode := C.DisplayMode;
  C.AddSchObject(T);
End;

{ PARAM nazwa wartosc }
Procedure E2A_Param(C : ISch_Component; L : TStringList);
Var
  P : ISch_Parameter;
Begin
  P := SchServer.SchObjectFactory(eParameter, eCreate_Default);
  P.Name := L[1];
  P.Text := L[2];
  P.IsHidden := True;
  C.AddSchObject(P);
End;

Function E2A_JestSymbol(SchLib : ISch_Lib; Nazwa : String) : Boolean;
Var
  It : ISch_Iterator;
  C  : ISch_Component;
Begin
  Result := False;
  It := SchLib.SchLibIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eSchComponent));
  Try
    C := It.FirstSchObject;
    While C <> Nil Do
    Begin
      If AnsiCompareText(C.LibReference, Nazwa) = 0 Then
      Begin
        Result := True;
        Break;
      End;
      C := It.NextSchObject;
    End;
  Finally
    SchLib.SchIterator_Destroy(It);
  End;
End;

{ SYM nazwa prefiks wartosc opis czesci footprint }
Function E2A_NowySymbol(SchLib : ISch_Lib; L : TStringList) : ISch_Component;
Var
  C : ISch_Component;
Begin
  C := SchServer.SchObjectFactory(eSchComponent, eCreate_Default);
  SchServer.ProcessControl.PreProcess(SchLib, '');
  C.LibReference := L[1];
  C.ComponentDescription := L[4];
  Try
    C.Designator.Text := L[2] + '?';
    C.Comment.Text := L[3];
  Except
  End;
  If StrToInt(L[5]) > 1 Then C.PartCount := StrToInt(L[5]);
  C.CurrentPartID := 1;
  C.DisplayMode := 0;
  Result := C;
End;

Procedure E2A_KoniecSymbolu(SchLib : ISch_Lib; C : ISch_Component; Footprint, PcbLibSciezka : String);
Var
  Impl : ISch_Implementation;
Begin
  If Footprint <> '' Then
  Begin
    Try
      Impl := C.AddSchImplementation;
      Impl.ClearAllDatafileLinks;
      Impl.ModelName := Footprint;
      Impl.ModelType := 'PCBLIB';
      Impl.AddDataFileLink(Footprint, PcbLibSciezka, 'PCBLIB');
      Impl.IsCurrent := True;
    Except
      E2A_Log(C.LibReference + ': nie podpieto footprintu ' + Footprint + ' - dodaj recznie');
    End;
  End;
  SchLib.AddSchComponent(C);
  SchServer.RobotManager.SendMessage(SchLib.I_ObjectAddress, c_BroadCast, SCHM_PrimitiveRegistration, C.I_ObjectAddress);
  SchServer.ProcessControl.PostProcess(SchLib, '');
  SchLib.CurrentSchComponent := C;
End;

{ ---------------- wczytanie jednego pliku .e2a ---------------- }

Procedure E2A_ImportPliku(Plik : String; PLib : IPCB_Library; SLib : ISch_Lib; PcbSciezka : String);
Var
  F     : TextFile;
  S, Kat, Cmd, Fpn : String;
  L     : TStringList;
  FP    : IPCB_LibComponent;
  C     : ISch_Component;
Begin
  Kat := ExtractFilePath(Plik);
  L := TStringList.Create;
  FP := Nil;
  C := Nil;
  Fpn := '';
  AssignFile(F, Plik);
  Reset(F);
  While Not EOF(F) Do
  Begin
    ReadLn(F, S);
    If S = '' Then Continue;
    E2A_Podziel(S, L);
    Cmd := L[0];
    Try
      If Cmd = 'FP' Then
      Begin
        FP := Nil;
        If PLib <> Nil Then
        Begin
          If E2A_JestFP(PLib, L[1]) Then
            E2A_Log('  footprint ' + L[1] + ' juz jest - pominiety')
          Else
            FP := E2A_NowyFP(PLib, L);
        End;
      End
      Else If Cmd = 'ENDFP' Then
      Begin
        If FP <> Nil Then
        Begin
          FP.EndModify;
          PCBServer.PostProcess;
          PLib.CurrentComponent := FP;
          E2A_IleFP := E2A_IleFP + 1;
          E2A_Log('  + footprint ' + FP.Name);
        End;
        FP := Nil;
      End
      Else If Cmd = 'SYM' Then
      Begin
        C := Nil;
        If SLib <> Nil Then
        Begin
          If E2A_JestSymbol(SLib, L[1]) Then
            E2A_Log('  symbol ' + L[1] + ' juz jest - pominiety')
          Else
          Begin
            C := E2A_NowySymbol(SLib, L);
            Fpn := L[6];
          End;
        End;
      End
      Else If Cmd = 'ENDSYM' Then
      Begin
        If C <> Nil Then
        Begin
          E2A_KoniecSymbolu(SLib, C, Fpn, PcbSciezka);
          E2A_IleSym := E2A_IleSym + 1;
          E2A_Log('  + symbol ' + C.LibReference + ' -> ' + Fpn);
        End;
        C := Nil;
      End
      Else If FP <> Nil Then
      Begin
        If Cmd = 'PAD' Then E2A_Pad(PLib, FP, L)
        Else If Cmd = 'LINE' Then E2A_Linia(PLib, FP, L)
        Else If Cmd = 'ARC' Then E2A_Luk(PLib, FP, L)
        Else If Cmd = 'REG' Then E2A_Region(PLib, FP, L)
        Else If Cmd = 'STEP' Then E2A_Step(PLib, FP, L, Kat)
        Else If Cmd = 'LOG' Then E2A_Log('  uwaga: ' + L[1]);
      End
      Else If C <> Nil Then
      Begin
        If Cmd = 'PIN' Then E2A_Pin(C, L)
        Else If Cmd = 'RECT' Then E2A_Prost(C, L)
        Else If Cmd = 'POLY' Then E2A_Lamana(C, L)
        Else If Cmd = 'SARC' Then E2A_SLuk(C, L)
        Else If Cmd = 'TEXT' Then E2A_Tekst(C, L)
        Else If Cmd = 'PARAM' Then E2A_Param(C, L)
        Else If Cmd = 'LOG' Then E2A_Log('  uwaga: ' + L[1]);
      End;
    Except
      E2A_Log('  BLAD w linii: ' + S);
    End;
  End;
  CloseFile(F);
  L.Free;
End;

{ ---------------- otwieranie / tworzenie bibliotek ---------------- }

Function E2A_OtworzPcb(Sciezka : String) : IPCB_Library;
Var
  Nowa : Boolean;
Begin
  Result := Nil;
  E2A_DefFP := Nil;
  Nowa := Not FileExists(Sciezka);
  If Nowa Then
  Begin
    E2A_PcbDoc := Client.OpenNewDocument('PCBLIB', 'Footprinty', 'Footprinty', False);
    If E2A_PcbDoc = Nil Then Exit;
    If Not E2A_PcbDoc.DoSafeChangeFileNameAndSave(Sciezka, 'PCBLIB') Then Exit;
  End
  Else
  Begin
    E2A_PcbDoc := Client.OpenDocument('PCBLIB', Sciezka);
    If E2A_PcbDoc = Nil Then Exit;
    Client.ShowDocument(E2A_PcbDoc);
  End;
  Result := PCBServer.GetPCBLibraryByPath(Sciezka);
  If Nowa And (Result <> Nil) Then E2A_DefFP := Result.CurrentComponent;
End;

Function E2A_OtworzSch(Sciezka : String) : ISch_Lib;
Var
  Nowa : Boolean;
Begin
  Result := Nil;
  E2A_DefSY := Nil;
  Nowa := Not FileExists(Sciezka);
  If Nowa Then
  Begin
    E2A_SchDoc := Client.OpenNewDocument('SCHLIB', 'Symbole', 'Symbole', False);
    If E2A_SchDoc = Nil Then Exit;
    If Not E2A_SchDoc.DoSafeChangeFileNameAndSave(Sciezka, 'SCHLIB') Then Exit;
  End
  Else
  Begin
    E2A_SchDoc := Client.OpenDocument('SCHLIB', Sciezka);
    If E2A_SchDoc = Nil Then Exit;
    Client.ShowDocument(E2A_SchDoc);
  End;
  Result := SchServer.GetSchDocumentByPath(Sciezka);
  If Nowa And (Result <> Nil) Then E2A_DefSY := Result.CurrentSchComponent;
End;

Procedure E2A_ZapiszPcb(PLib : IPCB_Library; IleNowych : Integer);
Begin
  If PLib = Nil Then Exit;
  If (E2A_DefFP <> Nil) And (IleNowych > 0) Then
  Begin
    Try
      PLib.DeRegisterComponent(E2A_DefFP);
      PLib.RemoveComponent(E2A_DefFP);
    Except
    End;
  End;
  E2A_DefFP := Nil;
  PLib.Board.ViewManager_FullUpdate;
  E2A_PcbDoc.DoFileSave('PCBLIB');
End;

Procedure E2A_ZapiszSch(SLib : ISch_Lib; IleNowych : Integer);
Begin
  If SLib = Nil Then Exit;
  If (E2A_DefSY <> Nil) And (IleNowych > 0) Then
  Begin
    Try
      SLib.RemoveSchComponent(E2A_DefSY);
    Except
    End;
  End;
  E2A_DefSY := Nil;
  SLib.GraphicallyInvalidate;
  E2A_SchDoc.DoFileSave('SCHLIB');
End;

{ ---------------- procedura do uruchomienia ---------------- }

Procedure @PROC@;
Var
  Lista : TStringList;
  I, Fp0, Sym0, Pominiete : Integer;
  Plik, Kat, N, PcbS, SchS, Stempel, Znacznik : String;
  PLib  : IPCB_Library;
  SLib  : ISch_Lib;
  Zn    : TStringList;
Begin
  E2A_Raport := TStringList.Create;
  E2A_IleFP := 0;
  E2A_IleSym := 0;
  Pominiete := 0;
  Lista := TStringList.Create;
  If Not DirectoryExists(E2A_FOLDER) Then
  Begin
    ShowMessage('Nie ma folderu ' + E2A_FOLDER);
    Exit;
  End;
  FindFiles(E2A_FOLDER + '\', '*.e2a', faAnyFile, True, Lista);
  Lista.Sort;
  If Lista.Count = 0 Then
  Begin
    ShowMessage('W folderze ' + E2A_FOLDER + ' nie ma plikow .e2a.' + #13#10 +
                'Pobierz komponenty w programie EasyEDA2Altium.');
    Exit;
  End;

  If E2A_WORKSPACE Then
  Begin
    { nowe komponenty do bibliotek przejsciowych, potem Library Migrator -> Workspace }
    Stempel := FormatDateTime('yyyy-mm-dd_hhnn', Now);
    Kat := E2A_FOLDER + '\_DoWorkspace\';
    PcbS := Kat + 'EasyEDA_' + Stempel + '.PcbLib';
    SchS := Kat + 'EasyEDA_' + Stempel + '.SchLib';
    PLib := Nil;
    SLib := Nil;
    For I := 0 To Lista.Count - 1 Do
    Begin
      Plik := Lista[I];
      N := ChangeFileExt(ExtractFileName(Plik), '');
      Znacznik := ExtractFilePath(Plik) + N + '.workspace';
      If FileExists(Znacznik) Then
      Begin
        Pominiete := Pominiete + 1;
        Continue;
      End;
      If (PLib = Nil) And (SLib = Nil) Then
      Begin
        ForceDirectories(Kat);
        PLib := E2A_OtworzPcb(PcbS);
        SLib := E2A_OtworzSch(SchS);
        If (PLib = Nil) Or (SLib = Nil) Then
        Begin
          ShowMessage('Nie udalo sie utworzyc bibliotek przejsciowych w ' + Kat);
          Exit;
        End;
      End;
      E2A_Log(N);
      E2A_ImportPliku(Plik, PLib, SLib, PcbS);
      Zn := TStringList.Create;
      Zn.Add('Przeniesiony do ' + SchS);
      Zn.SaveToFile(Znacznik);
      Zn.Free;
    End;
    If SLib = Nil Then
    Begin
      ShowMessage('Brak nowych komponentow (juz przygotowanych: ' + IntToStr(Pominiete) + ').' + #13#10 +
                  'Aby wgrac komponent ponownie, usun plik <nazwa>.workspace w jego folderze.');
      Exit;
    End;
    E2A_ZapiszPcb(PLib, E2A_IleFP);
    E2A_ZapiszSch(SLib, E2A_IleSym);
    Client.ShowDocument(E2A_SchDoc);
    ShowMessage('Przygotowano symboli: ' + IntToStr(E2A_IleSym) + ', footprintow: ' + IntToStr(E2A_IleFP) +
                ' (pominieto wczesniejszych: ' + IntToStr(Pominiete) + ')' + #13#10#13#10 +
                'TERAZ, w otwartej bibliotece ' + ExtractFileName(SchS) + ':' + #13#10 +
                '   Tools > Migrate Library  ->  Migrate' + #13#10 +
                '(albo prawy klik na plik w panelu Projects > Migrate Library)' + #13#10 +
                'Footprinty i modele 3D przejda razem z symbolami.' + #13#10#13#10 + E2A_Raport.Text);
    Lista.Free;
    E2A_Raport.Free;
    E2A_Raport := Nil;
    Exit;
  End;

  If (E2A_MOJA_PCB <> '') Or (E2A_MOJA_SCH <> '') Then
  Begin
    { wszystko do moich bibliotek }
    PLib := Nil;
    SLib := Nil;
    If E2A_MOJA_PCB <> '' Then PLib := E2A_OtworzPcb(E2A_MOJA_PCB);
    If E2A_MOJA_SCH <> '' Then SLib := E2A_OtworzSch(E2A_MOJA_SCH);
    If (E2A_MOJA_PCB <> '') And (PLib = Nil) Then E2A_Log('Nie udalo sie otworzyc ' + E2A_MOJA_PCB);
    If (E2A_MOJA_SCH <> '') And (SLib = Nil) Then E2A_Log('Nie udalo sie otworzyc ' + E2A_MOJA_SCH);
    For I := 0 To Lista.Count - 1 Do
    Begin
      E2A_Log(ChangeFileExt(ExtractFileName(Lista[I]), ''));
      E2A_ImportPliku(Lista[I], PLib, SLib, E2A_MOJA_PCB);
    End;
    E2A_ZapiszPcb(PLib, E2A_IleFP);
    E2A_ZapiszSch(SLib, E2A_IleSym);
  End
  Else
  Begin
    { kazdy komponent do wlasnych bibliotek <nazwa>.PcbLib / <nazwa>.SchLib }
    For I := 0 To Lista.Count - 1 Do
    Begin
      Plik := Lista[I];
      Kat := ExtractFilePath(Plik);
      N := ChangeFileExt(ExtractFileName(Plik), '');
      PcbS := Kat + N + '.PcbLib';
      SchS := Kat + N + '.SchLib';
      If FileExists(PcbS) And FileExists(SchS) Then
      Begin
        Pominiete := Pominiete + 1;
        Continue;
      End;
      E2A_Log(N);
      Fp0 := E2A_IleFP;
      Sym0 := E2A_IleSym;
      PLib := E2A_OtworzPcb(PcbS);
      SLib := E2A_OtworzSch(SchS);
      If PLib = Nil Then E2A_Log('  nie udalo sie utworzyc ' + PcbS);
      If SLib = Nil Then E2A_Log('  nie udalo sie utworzyc ' + SchS);
      E2A_ImportPliku(Plik, PLib, SLib, PcbS);
      E2A_ZapiszPcb(PLib, E2A_IleFP - Fp0);
      E2A_ZapiszSch(SLib, E2A_IleSym - Sym0);
    End;
  End;

  ShowMessage('Dodano footprintow: ' + IntToStr(E2A_IleFP) + ', symboli: ' + IntToStr(E2A_IleSym) +
              ', komponentow juz wgranych wczesniej: ' + IntToStr(Pominiete) + #13#10#13#10 + E2A_Raport.Text);
  Lista.Free;
  E2A_Raport.Free;
  E2A_Raport := Nil;
End;
"""


def _t(s):
    return str(s).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def _i(v):
    """mm -> mikrometry albo stopnie -> tysieczne czesci stopnia (liczba calkowita)."""
    return str(int(round(v * 1000)))


def zapisz_e2a(folder, nazwa, log=print):
    """Zapisuje <folder>/<nazwa>.e2a (dane footprintow i symboli dla EasyEDA2Altium_Import.pas).
    Zwraca sciezke albo None."""
    folder = os.path.normpath(folder)
    pretty = os.path.join(folder, nazwa + ".pretty")
    symf = os.path.join(folder, nazwa + ".kicad_sym")
    foldery_3d = [os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".3dshapes")] \
        if os.path.isdir(folder) else []
    fps, syms = [], []
    if os.path.isdir(pretty):
        for n in sorted(os.listdir(pretty)):
            if n.endswith(".kicad_mod"):
                try:
                    d = footprint_do_danych(os.path.join(pretty, n), foldery_3d)
                    fps.append(d)
                    log(T("fp_info", d["nazwa"], len(d["pady"]),
                          os.path.basename(d["model"][0]) if d["model"] else T("none")))
                    for u in d["uwagi"]:
                        log(T("note", u))
                except Exception as e:
                    log(T("file_err", n, e))
    if os.path.exists(symf):
        try:
            syms = symbole_do_danych(symf)
            for s in syms:
                log(T("sym_info", s["nazwa"], len(s["piny"]),
                      s["param"].get("Footprint", "").split(":")[-1] or T("no_fp")))
        except Exception as e:
            log(T("file_err", os.path.basename(symf), e))
    if not fps and not syms:
        return None
    W = []
    for d in fps:
        wys = d["model"][6] if d["model"] else 0.0
        W.append("FP\t%s\t%s\t%s" % (_t(d["nazwa"]), _t(d["opis"][:250]), _i(wys)))
        for (num, x, y, w, h, rot, ksz, rodz, wi, sl, slr, met) in d["pady"]:
            W.append("\t".join(["PAD", _t(num), _i(x), _i(y), _i(w), _i(h), _i(rot), str(ksz), str(rodz),
                                _i(wi), _i(sl), _i(slr), "1" if met else "0"]))
        for (x1, y1, x2, y2, w, k) in d["linie"]:
            W.append("\t".join(["LINE", _i(x1), _i(y1), _i(x2), _i(y2), _i(w), str(k)]))
        for (xc, yc, r, a1, a2, w, k) in d["luki"]:
            W.append("\t".join(["ARC", _i(xc), _i(yc), _i(r), _i(a1), _i(a2), _i(w), str(k)]))
        for (k, pts) in d["regiony"]:
            W.append("REG\t%d\t%s" % (k, ";".join("%s;%s" % (_i(a), _i(b)) for a, b in pts)))
        if d["model"]:
            step, centr, cx, cy, dz, rot, _ = d["model"]
            try:
                rel = os.path.relpath(step, folder)
                if rel.startswith(".."):
                    rel = step
            except ValueError:
                rel = step
            W.append("\t".join(["STEP", _t(rel), "1" if centr else "0", _i(cx), _i(cy), _i(dz),
                                _i(rot[0]), _i(rot[1]), _i(rot[2])]))
        for u in d["uwagi"]:
            W.append("LOG\t" + _t(d["nazwa"] + ": " + u))
        W.append("ENDFP")
    for s in syms:
        pr = s["param"]
        fp = pr.get("Footprint", "").split(":")[-1]
        opis = pr.get("Description") or pr.get("ki_description") or pr.get("Value", s["nazwa"])
        pref = re.sub(r"[?\d]+$", "", pr.get("Reference", "U")) or "U"
        W.append("\t".join(["SYM", _t(s["nazwa"]), _t(pref), _t(pr.get("Value", s["nazwa"])), _t(opis[:250]),
                            str(s["czesci"]), _t(fp)]))
        for g in s["grafika"]:
            if g[0] == "prost":
                W.append("\t".join(["RECT", str(g[1]), str(g[2]), str(g[3]), str(g[4]), str(g[5]), "1" if g[6] else "0"]))
            elif g[0] in ("linia", "wielob"):
                W.append("\t".join(["POLY", str(g[1]), "1" if g[0] == "wielob" else "0",
                                    ";".join("%d;%d" % q for q in g[2])]))
            elif g[0] == "luk":
                W.append("\t".join(["SARC", str(g[1]), str(g[2]), str(g[3]), str(g[4]), _i(g[5]), _i(g[6])]))
            elif g[0] == "tekst":
                W.append("\t".join(["TEXT", str(g[1]), str(g[2]), str(g[3]), _t(g[4])]))
        for p in s["piny"]:
            W.append("\t".join(["PIN", str(p["u"]), _t(p["nr"]), _t(_nazwa_pinu_altium(p["nazwa"])),
                                str(p["x"]), str(p["y"]), str(p["dl"]), str(p["or"]),
                                str(TYPY_PINOW.get(p["typ"], 5)), "1" if p["ukryty"] else "0",
                                "1" if p["pokaz_n"] and p["nazwa"] else "0", "1" if p["pokaz_d"] else "0"]))
        for k, v in pr.items():
            if k not in ("Reference", "Value", "Footprint", "Description", "ki_description",
                         "ki_keywords", "ki_fp_filters") and v and v != "~":
                W.append("PARAM\t%s\t%s" % (_t(k), _t(v)))
        for u in s["uwagi"]:
            W.append("LOG\t" + _t(s["nazwa"] + ": " + u))
        W.append("ENDSYM")
    wyj = os.path.join(folder, nazwa + ".e2a")
    with open(wyj, "w", encoding=KODOWANIE_ALTIUM, errors="replace", newline="\r\n") as f:
        f.write("\n".join(W) + "\n")
    return wyj


KODOWANIE_ALTIUM = "mbcs" if os.name == "nt" else "utf-8"   # Altium czyta pliki w kodowaniu systemowym


# ---------- skrypt Altium w wybranym jezyku ----------
SKRYPT = "EasyEDA2Altium_Import.pas"
PROCEDURA = {"pl": "ImportNew", "en": "ImportNew", "de": "ImportNew", "fr": "ImportNew",
             "cn": "ImportNew"}   # nazwa procedury zawsze po angielsku; komunikaty w jezyku programu

# komunikaty skryptu: tekst polski (jak w szablonie) -> inne jezyki.
# de/fr bez znakow diakrytycznych (Altium czyta skrypt w kodowaniu systemowym),
# chinski zapisywany jako kody znakow Pascala (#20013...), wiec plik zostaje w ASCII.
PAS_MSG = {
    ": nie udalo sie dodac wypelnionego ksztaltu": {
        "en": ": could not add filled shape", "de": ": gefuellte Form konnte nicht hinzugefuegt werden",
        "fr": ": impossible d'ajouter la forme pleine", "cn": "：无法添加填充形状"},
    ": brak pliku modelu ": {"en": ": model file missing ", "de": ": Modelldatei fehlt ",
                             "fr": ": fichier du modele manquant ", "cn": "：缺少模型文件 "},
    ": model STEP nie zostal wstawiony - dodaj recznie: Place > 3D Body > ": {
        "en": ": STEP model not inserted - add manually: Place > 3D Body > ",
        "de": ": STEP-Modell nicht eingefuegt - manuell hinzufuegen: Place > 3D Body > ",
        "fr": ": modele STEP non insere - ajoutez-le manuellement : Place > 3D Body > ",
        "cn": "：未插入 STEP 模型 - 请手动添加：Place > 3D Body > "},
    ": nie podpieto footprintu ": {"en": ": footprint not linked ", "de": ": Footprint nicht verknuepft ",
                                    "fr": ": empreinte non liee ", "cn": "：未关联封装 "},
    " - dodaj recznie": {"en": " - add it manually", "de": " - manuell hinzufuegen",
                         "fr": " - ajoutez-la manuellement", "cn": " - 请手动添加"},
    "  footprint ": {"en": "  footprint ", "de": "  Footprint ", "fr": "  empreinte ", "cn": "  封装 "},
    "  + footprint ": {"en": "  + footprint ", "de": "  + Footprint ", "fr": "  + empreinte ", "cn": "  + 封装 "},
    "  symbol ": {"en": "  symbol ", "de": "  Symbol ", "fr": "  symbole ", "cn": "  符号 "},
    "  + symbol ": {"en": "  + symbol ", "de": "  + Symbol ", "fr": "  + symbole ", "cn": "  + 符号 "},
    " juz jest - pominiety": {"en": " already exists - skipped", "de": " existiert bereits - uebersprungen",
                              "fr": " existe deja - ignore", "cn": " 已存在 - 已跳过"},
    "  uwaga: ": {"en": "  note: ", "de": "  Hinweis: ", "fr": "  remarque : ", "cn": "  注意："},
    "  BLAD w linii: ": {"en": "  ERROR in line: ", "de": "  FEHLER in Zeile: ", "fr": "  ERREUR a la ligne : ",
                         "cn": "  行错误："},
    "Nie ma folderu ": {"en": "Folder does not exist: ", "de": "Ordner existiert nicht: ",
                        "fr": "Le dossier n'existe pas : ", "cn": "文件夹不存在："},
    "W folderze ": {"en": "Folder ", "de": "Der Ordner ", "fr": "Le dossier ", "cn": "文件夹 "},
    " nie ma plikow .e2a.": {"en": " contains no .e2a files.", "de": " enthaelt keine .e2a-Dateien.",
                             "fr": " ne contient aucun fichier .e2a.", "cn": " 中没有 .e2a 文件。"},
    "Pobierz komponenty w programie EasyEDA2Altium.": {
        "en": "Download components with EasyEDA2Altium first.",
        "de": "Zuerst Bauteile mit EasyEDA2Altium herunterladen.",
        "fr": "Telechargez d'abord des composants avec EasyEDA2Altium.",
        "cn": "请先用 EasyEDA2Altium 下载元件。"},
    "Nie udalo sie utworzyc bibliotek przejsciowych w ": {
        "en": "Could not create temporary libraries in ", "de": "Temporaere Bibliotheken konnten nicht erstellt werden in ",
        "fr": "Impossible de creer les bibliotheques temporaires dans ", "cn": "无法创建临时库于 "},
    "Przeniesiony do ": {"en": "Moved to ", "de": "Verschoben nach ", "fr": "Deplace vers ", "cn": "已移至 "},
    "Brak nowych komponentow (juz przygotowanych: ": {
        "en": "No new components (already prepared: ", "de": "Keine neuen Bauteile (bereits vorbereitet: ",
        "fr": "Aucun nouveau composant (deja prepares : ", "cn": "没有新元件（已准备："},
    "Aby wgrac komponent ponownie, usun plik <nazwa>.workspace w jego folderze.": {
        "en": "To import a component again, delete <name>.workspace in its folder.",
        "de": "Um ein Bauteil erneut zu importieren, <Name>.workspace in seinem Ordner loeschen.",
        "fr": "Pour importer a nouveau un composant, supprimez <nom>.workspace dans son dossier.",
        "cn": "如需重新导入元件，请删除其文件夹中的 <名称>.workspace。"},
    "Przygotowano symboli: ": {"en": "Symbols prepared: ", "de": "Vorbereitete Symbole: ",
                               "fr": "Symboles prepares : ", "cn": "已准备符号："},
    ", footprintow: ": {"en": ", footprints: ", "de": ", Footprints: ", "fr": ", empreintes : ", "cn": "，封装："},
    " (pominieto wczesniejszych: ": {"en": " (skipped earlier ones: ", "de": " (frueher uebersprungen: ",
                                     "fr": " (ignores precedemment : ", "cn": "（跳过之前的："},
    "TERAZ, w otwartej bibliotece ": {"en": "NOW, in the open library ", "de": "JETZT in der geoeffneten Bibliothek ",
                                      "fr": "MAINTENANT, dans la bibliotheque ouverte ", "cn": "现在，在打开的库 "},
    "(albo prawy klik na plik w panelu Projects > Migrate Library)": {
        "en": "(or right-click the file in the Projects panel > Migrate Library)",
        "de": "(oder Rechtsklick auf die Datei im Projects-Panel > Migrate Library)",
        "fr": "(ou clic droit sur le fichier dans le panneau Projects > Migrate Library)",
        "cn": "（或在 Projects 面板中右键点击文件 > Migrate Library）"},
    "Footprinty i modele 3D przejda razem z symbolami.": {
        "en": "Footprints and 3D models are migrated together with the symbols.",
        "de": "Footprints und 3D-Modelle werden zusammen mit den Symbolen migriert.",
        "fr": "Les empreintes et modeles 3D sont migres avec les symboles.",
        "cn": "封装和 3D 模型会随符号一起迁移。"},
    "Nie udalo sie otworzyc ": {"en": "Could not open ", "de": "Konnte nicht geoeffnet werden: ",
                                "fr": "Impossible d'ouvrir ", "cn": "无法打开 "},
    "  nie udalo sie utworzyc ": {"en": "  could not create ", "de": "  konnte nicht erstellt werden: ",
                                  "fr": "  impossible de creer ", "cn": "  无法创建 "},
    "Dodano footprintow: ": {"en": "Footprints added: ", "de": "Hinzugefuegte Footprints: ",
                             "fr": "Empreintes ajoutees : ", "cn": "已添加封装："},
    ", symboli: ": {"en": ", symbols: ", "de": ", Symbole: ", "fr": ", symboles : ", "cn": "，符号："},
    ", komponentow juz wgranych wczesniej: ": {
        "en": ", components imported earlier: ", "de": ", bereits frueher importierte Bauteile: ",
        "fr": ", composants deja importes : ", "cn": "，之前已导入的元件："},
}

PAS_NAGLOWKI = {
    "pl": """{ ------------------------------------------------------------------
  @SKRYPT@ - wygenerowane przez EasyEDA2Altium (@DATA@)

  Skrypt przeglada folder:
     @FOLDER@
  (razem z podfolderami), znajduje pliki <komponent>.e2a zapisane przez
  program i wgrywa do Altium wszystkie komponenty, ktorych jeszcze nie ma.

  JAK URUCHOMIC (za kazdym razem tak samo):
    1. File -> Open -> ten plik (wystarczy raz, Altium pamieta ostatnie pliki)
    2. File -> Run Script -> @PROC@

  Gdzie trafiaja komponenty:
    - tryb Workspace (Altium 365, zaznaczony w programie): nowe komponenty
        trafiaja do bibliotek przejsciowych _DoWorkspace\\EasyEDA_<data>.SchLib/.PcbLib,
        skrypt otwiera SchLib, a Ty wybierasz Tools > Migrate Library > Migrate.
        Komponent przeniesiony do biblioteki przejsciowej dostaje plik
        <nazwa>.workspace - przy nastepnym uruchomieniu jest pomijany
        (usun ten plik, jesli chcesz wgrac komponent jeszcze raz),
    - jesli w programie wskazano Moja PcbLib / Moja SchLib:
        do tych bibliotek (elementy o tej samej nazwie sa pomijane),
    - jesli nie: do <komponent>.PcbLib i <komponent>.SchLib w folderze
        komponentu (komponent z oboma plikami jest uznany za wgrany).
  Warstwy: Fab -> Mechanical 13, Courtyard -> Mechanical 15, inne -> Mechanical 1.
  Sprawdz kazdy footprint w widoku 3D (klawisz 3) przed zamowieniem plytki.
  ------------------------------------------------------------------ }
""",
    "en": """{ ------------------------------------------------------------------
  @SKRYPT@ - generated by EasyEDA2Altium (@DATA@)

  The script scans the folder
     @FOLDER@
  (including subfolders), finds the <component>.e2a files written by the
  program and imports into Altium every component that is not there yet.

  HOW TO RUN (always the same):
    1. File -> Open -> this file (once; Altium remembers recent files)
    2. File -> Run Script -> @PROC@

  Where components go:
    - Workspace mode (Altium 365, checked in the program): new components
        go to temporary libraries _DoWorkspace\\EasyEDA_<date>.SchLib/.PcbLib,
        the script opens the SchLib and you choose Tools > Migrate Library > Migrate.
        A component moved to the temporary library gets a <name>.workspace
        file and is skipped next time (delete that file to import it again),
    - if My PcbLib / My SchLib are set in the program:
        into those libraries (items with the same name are skipped),
    - otherwise: into <component>.PcbLib and <component>.SchLib in the
        component folder (a component with both files counts as imported).
  Layers: Fab -> Mechanical 13, Courtyard -> Mechanical 15, others -> Mechanical 1.
  Check every footprint in 3D view (key 3) before ordering the board.
  ------------------------------------------------------------------ }
""",
    "de": """{ ------------------------------------------------------------------
  @SKRYPT@ - erzeugt von EasyEDA2Altium (@DATA@)

  Das Skript durchsucht den Ordner
     @FOLDER@
  (mit Unterordnern), findet die vom Programm geschriebenen Dateien
  <Bauteil>.e2a und importiert alle Bauteile, die noch nicht in Altium sind.

  AUSFUEHREN (immer gleich):
    1. File -> Open -> diese Datei (einmalig; Altium merkt sich die Datei)
    2. File -> Run Script -> @PROC@

  Wohin die Bauteile gehen:
    - Workspace-Modus (Altium 365, im Programm aktiviert): neue Bauteile
        kommen in temporaere Bibliotheken _DoWorkspace\\EasyEDA_<Datum>.SchLib/.PcbLib,
        das Skript oeffnet die SchLib, dann Tools > Migrate Library > Migrate.
        Ein Bauteil in der temporaeren Bibliothek erhaelt die Datei
        <Name>.workspace und wird beim naechsten Mal uebersprungen
        (Datei loeschen, um es erneut zu importieren),
    - wenn im Programm Meine PcbLib / Meine SchLib gesetzt sind:
        in diese Bibliotheken (gleichnamige Elemente werden uebersprungen),
    - sonst: in <Bauteil>.PcbLib und <Bauteil>.SchLib im Bauteilordner
        (ein Bauteil mit beiden Dateien gilt als importiert).
  Lagen: Fab -> Mechanical 13, Courtyard -> Mechanical 15, andere -> Mechanical 1.
  Jeden Footprint vor der Bestellung in der 3D-Ansicht (Taste 3) pruefen.
  ------------------------------------------------------------------ }
""",
    "fr": """{ ------------------------------------------------------------------
  @SKRYPT@ - genere par EasyEDA2Altium (@DATA@)

  Le script parcourt le dossier
     @FOLDER@
  (avec ses sous-dossiers), trouve les fichiers <composant>.e2a ecrits par
  le programme et importe dans Altium tous les composants absents.

  EXECUTION (toujours pareil) :
    1. File -> Open -> ce fichier (une fois ; Altium memorise le fichier)
    2. File -> Run Script -> @PROC@

  Destination des composants :
    - mode Workspace (Altium 365, coche dans le programme) : les nouveaux
        composants vont dans des bibliotheques temporaires
        _DoWorkspace\\EasyEDA_<date>.SchLib/.PcbLib ; le script ouvre la SchLib,
        puis choisissez Tools > Migrate Library > Migrate.
        Un composant place dans la bibliotheque temporaire recoit un fichier
        <nom>.workspace et est ignore la fois suivante
        (supprimez ce fichier pour l'importer a nouveau),
    - si Ma PcbLib / Ma SchLib sont definies dans le programme :
        dans ces bibliotheques (les elements de meme nom sont ignores),
    - sinon : dans <composant>.PcbLib et <composant>.SchLib dans le dossier
        du composant (un composant avec les deux fichiers est considere importe).
  Couches : Fab -> Mechanical 13, Courtyard -> Mechanical 15, autres -> Mechanical 1.
  Verifiez chaque empreinte en vue 3D (touche 3) avant de commander la carte.
  ------------------------------------------------------------------ }
""",
}


def pas_tekst(t):
    """Literal Pascala w czystym ASCII: znaki spoza ASCII jako #kod (np. #20013)."""
    czesci, biez = [], ""
    for ch in t:
        if 32 <= ord(ch) < 127:
            biez += "''" if ch == "'" else ch
        else:
            if biez:
                czesci.append("'" + biez + "'")
                biez = ""
            czesci.append("#%d" % ord(ch))
    if biez or not czesci:
        czesci.append("'" + biez + "'")
    return " + ".join(czesci)


def proc_importu(jezyk=None):
    return PROCEDURA.get(jezyk or JEZYK, "ImportNew")


def zapisz_skrypt_importu(folder, moja_pcb="", moja_sch="", workspace=False):
    """Zapisuje <folder>/EasyEDA2Altium_Import.pas - jeden skrypt do wgrywania wszystkich nowych komponentow."""
    import time
    folder = os.path.normpath(folder)
    jez = JEZYK if JEZYK in PAS_NAGLOWKI else "en"
    t = PAS_IMPORT.replace("@NAGLOWEK@", PAS_NAGLOWKI[jez])
    if JEZYK != "pl":
        for pl_, tl in PAS_MSG.items():
            t = t.replace("'" + pl_ + "'", pas_tekst(tl.get(JEZYK) or tl["en"]))
    t = t.replace("@PROC@", proc_importu()).replace("@SKRYPT@", SKRYPT)
    t = (t.replace("@DATA@", time.strftime("%Y-%m-%d %H:%M"))
         .replace("@FOLDER_S@", _pstr(folder)).replace("@FOLDER@", folder)
         .replace("@MOJA_PCB@", _pstr(os.path.normpath(moja_pcb) if moja_pcb else ""))
         .replace("@MOJA_SCH@", _pstr(os.path.normpath(moja_sch) if moja_sch else ""))
         .replace("@WORKSPACE@", "True" if workspace else "False"))
    wyj = os.path.join(folder, SKRYPT)
    os.makedirs(folder, exist_ok=True)
    stary = os.path.join(folder, "ImportujEasyEDA.pas")   # nazwa z poprzedniej wersji
    if os.path.exists(stary):
        try:
            os.remove(stary)
        except OSError:
            pass
    with open(wyj, "w", encoding=KODOWANIE_ALTIUM, errors="replace", newline="\r\n") as f:
        f.write(t)
    return wyj


# ====================== podglad 3D ======================
class Podglad3D:
    def __init__(self, canvas):
        self.c = canvas
        self.ksztalty = []
        self.reset()
        canvas.bind("<ButtonPress-1>", self._start)
        canvas.bind("<B1-Motion>", self._ruch)
        canvas.bind("<MouseWheel>", self._kolko)          # Windows/macOS
        canvas.bind("<Button-4>", lambda e: self._zoom(1.1))  # Linux
        canvas.bind("<Button-5>", lambda e: self._zoom(1 / 1.1))
        canvas.bind("<Double-Button-1>", lambda e: (self.reset(), self.rysuj()))
        canvas.bind("<Configure>", lambda e: self.rysuj())

    def reset(self):
        self.ax, self.ay, self.skala = -55.0, 35.0, 1.0

    def ustaw(self, ksztalty):
        # srodek i rozmiar modelu
        pts = [p for _, pkt, _ in ksztalty for p in pkt]
        if not pts:
            self.ksztalty = []
            return
        mn = [min(p[i] for p in pts) for i in range(3)]
        mx = [max(p[i] for p in pts) for i in range(3)]
        self.srodek = [(mn[i] + mx[i]) / 2 for i in range(3)]
        self.rozmiar = max(mx[i] - mn[i] for i in range(3)) or 1.0
        self.wymiary = [mx[i] - mn[i] for i in range(3)]
        self.ksztalty = ksztalty
        self.reset()
        self.rysuj()

    def _start(self, e):
        self.mx, self.my = e.x, e.y

    def _ruch(self, e):
        self.ay += (e.x - self.mx) * 0.6
        self.ax += (e.y - self.my) * 0.6
        self.mx, self.my = e.x, e.y
        self.rysuj()

    def _kolko(self, e):
        self._zoom(1.1 if e.delta > 0 else 1 / 1.1)

    def _zoom(self, k):
        self.skala = max(0.1, min(20.0, self.skala * k))
        self.rysuj()

    def rysuj(self):
        c = self.c
        c.delete("all")
        W, H = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
        if not self.ksztalty:
            c.create_text(W / 2, H / 2, text=T("no_model"), fill="#888")
            return
        ax, ay = math.radians(self.ax), math.radians(self.ay)
        cx, sx, cy, sy = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay)
        k = 0.8 * min(W, H) / self.rozmiar * self.skala
        sc = self.srodek
        swiatlo = (0.3, -0.5, 0.8)
        dl = math.sqrt(sum(v * v for v in swiatlo))
        swiatlo = tuple(v / dl for v in swiatlo)

        lista = []
        suma = sum(len(s) for _, _, s in self.ksztalty)
        krok = max(1, suma // MAKS_SCIAN)
        for kolor, pkt, sciany in self.ksztalty:
            # obrot: najpierw wokol Z (obrot w poziomie), potem wokol X (pochylenie)
            tp = []
            for x, y, z in pkt:
                x, y, z = x - sc[0], y - sc[1], z - sc[2]
                x1 = x * cy - y * sy
                y1 = x * sy + y * cy
                y2 = y1 * cx - z * sx
                z2 = y1 * sx + z * cx
                tp.append((x1, y2, z2))
            for n, f in enumerate(sciany):
                if n % krok:
                    continue
                a, b, d = tp[f[0]], tp[f[1]], tp[f[2]]
                ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
                vx, vy, vz = d[0] - a[0], d[1] - a[1], d[2] - a[2]
                nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                jas = 0.35 + 0.65 * abs((nx * swiatlo[0] + ny * swiatlo[1] + nz * swiatlo[2]) / nl)
                r, g, bb = (min(255, int(255 * kolor[i] * jas)) for i in range(3))
                glebia = sum(tp[i][1] for i in f) / len(f)
                xy = []
                for i in f:
                    xy += [W / 2 + tp[i][0] * k, H / 2 - tp[i][2] * k]
                lista.append((glebia, xy, "#%02x%02x%02x" % (r, g, bb)))
        lista.sort(key=lambda t: -t[0])
        for _, xy, col in lista:
            c.create_polygon(xy, fill=col, outline=col)
        w = self.wymiary
        c.create_text(8, H - 8, anchor="sw", fill="#666",
                      text=T("dims3d", w[0], w[1], w[2]))


# ====================== podglad footprintu ======================
KOLORY_WARSTW = {"F.SilkS": "#d8c03a", "F.Silkscreen": "#d8c03a", "F.Fab": "#7a7aa0",
                 "F.CrtYd": "#b05ad0", "F.Courtyard": "#b05ad0"}


def rysuj_footprint(c, fp):
    c.delete("all")
    W, H = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
    xs, ys = [], []
    for p in fp["pady"]:
        xs += [p["x"] - p["w"] / 2, p["x"] + p["w"] / 2]
        ys += [p["y"] - p["h"] / 2, p["y"] + p["h"] / 2]
    for x1, y1, x2, y2, _ in fp["linie"]:
        xs += [x1, x2]; ys += [y1, y2]
    if not xs:
        c.create_text(W / 2, H / 2, text=T("no_pads"), fill="#888")
        return
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    k = 0.85 * min(W / max(maxx - minx, 0.1), H / max(maxy - miny, 0.1))
    ox, oy = W / 2 - k * (minx + maxx) / 2, H / 2 - k * (miny + maxy) / 2

    def P(x, y):
        return ox + k * x, oy + k * y

    c.create_rectangle(0, 0, W, H, fill="#101418", outline="")
    for x1, y1, x2, y2, warstwa in fp["linie"]:
        col = KOLORY_WARSTW.get(warstwa)
        if col:
            c.create_line(*P(x1, y1), *P(x2, y2), fill=col, width=max(1, k * 0.12))
    for cx, cy, r, warstwa in fp["kola"]:
        col = KOLORY_WARSTW.get(warstwa)
        if col:
            (a, b), (d, e) = P(cx - r, cy - r), P(cx + r, cy + r)
            c.create_oval(a, b, d, e, outline=col, width=max(1, k * 0.12))
    for p in fp["pady"]:
        kat = math.radians(-p["rot"])
        hw, hh = p["w"] / 2, p["h"] / 2
        rogi = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        pts = []
        for x, y in rogi:
            xr = p["x"] + x * math.cos(kat) - y * math.sin(kat)
            yr = p["y"] + x * math.sin(kat) + y * math.cos(kat)
            pts += P(xr, yr)
        npth = p["typ"] == "np_thru_hole"
        kolor = "#20262c" if npth else "#c83737"
        if p["ksztalt"] in ("circle", "oval") and abs(p["rot"]) % 90 == 0:
            if abs(p["rot"]) % 180 == 90:
                hw, hh = hh, hw
            (a, b), (d, e) = P(p["x"] - hw, p["y"] - hh), P(p["x"] + hw, p["y"] + hh)
            c.create_oval(a, b, d, e, fill=kolor, outline="#888" if npth else kolor)
        else:
            c.create_polygon(pts, fill=kolor, outline=kolor)
        if p["otwor"]:
            dw = p["otwor"][0] / 2
            dh = (p["otwor"][1] if len(p["otwor"]) > 1 else p["otwor"][0]) / 2
            (a, b), (d, e) = P(p["x"] - dw, p["y"] - dh), P(p["x"] + dw, p["y"] + dh)
            c.create_oval(a, b, d, e, fill="#000", outline="#000")
        if p["nazwa"] and k * min(p["w"], p["h"]) > 10:
            c.create_text(*P(p["x"], p["y"]), text=p["nazwa"], fill="white",
                          font=("Segoe UI", max(7, min(11, int(k * min(p["w"], p["h"]) / 2)))))
    c.create_text(8, H - 8, anchor="sw", fill="#999",
                  text=T("dims_fp", fp["nazwa"], maxx - minx, maxy - miny, len(fp["pady"])))


# ====================== wyszukiwarka LCSC ======================
# Zrodla danych (bez logowania):
#  - jlcsearch.tscircuit.com - spolecznosciowa wyszukiwarka czesci JLCPCB/LCSC (MPN, opis, obudowa)
#  - wmsc.lcsc.com/ftps/wm/product/detail - szczegoly jednej czesci po numerze Cxxxx
# Format odpowiedzi tych serwisow moze sie zmienic - wtedy zostaje przycisk
# "Otworz w przegladarce" i lapanie numerow ze schowka.
SZUKAJ_URL = "https://jlcsearch.tscircuit.com/api/search?q=%s&limit=%d"
SZUKAJ_URL2 = "https://jlcsearch.tscircuit.com/components/list.json?search=%s&limit=%d"
DETAL_URL = "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=%s"
STRONA_LCSC = "https://www.lcsc.com/product-detail/%s.html"
SZUKAJ_LCSC_WWW = "https://www.lcsc.com/search?q=%s"


def _pobierz_json(url, timeout=15):
    import json
    import urllib.request
    zad = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (EasyEDA2Altium)", "Accept": "application/json"})
    with urllib.request.urlopen(zad, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def _kod_lcsc(v):
    v = str(v or "").strip().upper()
    if not v:
        return ""
    return v if v.startswith("C") else "C" + v


def _wiersz_jlc(c):
    """Komponent z jlcsearch -> slownik wiersza."""
    cena = c.get("price")
    if isinstance(cena, list) and cena:
        cena = cena[0].get("price") if isinstance(cena[0], dict) else cena[0]
    try:
        cena = "%.4f" % float(cena)
    except (TypeError, ValueError):
        cena = str(cena or "")
    return {"kod": _kod_lcsc(c.get("lcsc") or (c.get("extra") or {}).get("number")),
            "mfr": str(c.get("mfr") or ""), "pkg": str(c.get("package") or ""),
            "opis": str(c.get("description") or ""), "stan": c.get("stock") or 0, "cena": cena,
            "basic": bool(c.get("is_basic") or c.get("basic"))}


def _wiersz_lcsc(r):
    """Wynik wmsc.lcsc.com product/detail -> slownik wiersza."""
    ceny = r.get("productPriceList") or []
    cena = ""
    if ceny and isinstance(ceny[0], dict):
        cena = ceny[0].get("usdPrice") or ceny[0].get("productPrice") or ""
    return {"kod": _kod_lcsc(r.get("productCode")), "mfr": str(r.get("productModel") or ""),
            "pkg": str(r.get("encapStandard") or ""),
            "opis": str(r.get("productIntroEn") or r.get("productDescEn") or r.get("productNameEn") or ""),
            "stan": r.get("stockNumber") or 0, "cena": str(cena), "basic": False}


def szukaj_lcsc(fraza, limit=50):
    """Zwraca liste wierszy (slownikow) dla frazy; numer Cxxxx sprawdza bezposrednio w LCSC."""
    from urllib.parse import quote
    fraza = fraza.strip()
    wyniki, bledy = [], []
    if re.fullmatch(r"[Cc]\d{3,}", fraza):
        try:
            d = _pobierz_json(DETAL_URL % fraza.upper())
            if isinstance(d, dict) and isinstance(d.get("result"), dict):
                wyniki.append(_wiersz_lcsc(d["result"]))
        except Exception as e:
            bledy.append(e)
    if not wyniki:
        for url in (SZUKAJ_URL, SZUKAJ_URL2):
            try:
                d = _pobierz_json(url % (quote(fraza), limit))
                lista = d.get("components") if isinstance(d, dict) else d
                if isinstance(lista, list):
                    wyniki = [_wiersz_jlc(c) for c in lista if isinstance(c, dict)]
                    break
            except Exception as e:
                bledy.append(e)
    wyniki = [w for w in wyniki if w["kod"]]
    if not wyniki and bledy:
        raise bledy[-1]
    return wyniki


def schowek_windows():
    """Tekst ze schowka Windows (CF_UNICODETEXT) przez WinAPI; None gdy nie Windows."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.OpenClipboard.restype = wintypes.BOOL
    u32.GetClipboardData.argtypes = [wintypes.UINT]
    u32.GetClipboardData.restype = wintypes.HANDLE
    u32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = wintypes.LPVOID
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    CF_UNICODETEXT = 13
    if not u32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return ""
    for _ in range(5):                       # schowek moze byc chwilowo zajety przez inny program
        if u32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        raise OSError("OpenClipboard")
    try:
        h = u32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return ""
        p = k32.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def numery_z_tekstu(t):
    """Numery LCSC z tekstu: 'C778150', linki lcsc.com/..._C778150.html, jlcpcb ...C778150."""
    return list(dict.fromkeys(m.upper() for m in re.findall(r"(?<![A-Za-z0-9])[Cc]\d{3,9}(?![0-9])", t)))


class OknoLCSC(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(T("s_title"))
        self.geometry("980x520")
        self.wiersze = []
        self.zazn = set()
        gora = tk.Frame(self, padx=8, pady=8)
        gora.pack(fill="x")
        tk.Label(gora, text=T("s_query")).grid(row=0, column=0, columnspan=4, sticky="w")
        self.fraza = tk.StringVar()
        e = tk.Entry(gora, textvariable=self.fraza, font=("Segoe UI", 10))
        e.grid(row=1, column=0, sticky="we")
        e.bind("<Return>", lambda _e: self.szukaj())
        e.focus_set()
        self.btn = tk.Button(gora, text=T("s_go"), width=12, command=self.szukaj, bg="#1D9E75", fg="white")
        self.btn.grid(row=1, column=1, padx=6)
        self.vstan = tk.BooleanVar(value=True)
        tk.Checkbutton(gora, text=T("s_stock"), variable=self.vstan, command=self.pokaz).grid(row=1, column=2)
        tk.Button(gora, text=T("s_web"), command=self.www).grid(row=1, column=3, padx=6)
        gora.columnconfigure(0, weight=1)

        kol = ("z", "kod", "mfr", "pkg", "opis", "stan", "cena", "basic")
        ram = tk.Frame(self)
        ram.pack(fill="both", expand=True, padx=8)
        self.tab = ttk.Treeview(ram, columns=kol, show="headings", selectmode="none")
        for k, nag, sz, anc in (("z", "", 30, "center"), ("kod", "LCSC", 85, "w"), ("mfr", T("c_mfr"), 170, "w"),
                                ("pkg", T("c_pkg"), 110, "w"), ("opis", T("c_desc"), 330, "w"),
                                ("stan", T("c_stock"), 80, "e"), ("cena", T("c_price"), 70, "e"),
                                ("basic", T("c_basic"), 55, "center")):
            self.tab.heading(k, text=nag)
            self.tab.column(k, width=sz, anchor=anc, stretch=(k == "opis"))
        sb = ttk.Scrollbar(ram, orient="vertical", command=self.tab.yview)
        self.tab.configure(yscrollcommand=sb.set)
        self.tab.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tab.bind("<Button-1>", self.klik)
        self.tab.bind("<Double-1>", self.dwuklik)

        dol = tk.Frame(self, padx=8, pady=8)
        dol.pack(fill="x")
        self.info = tk.Label(dol, text=T("s_hint"), fg="#666", anchor="w")
        self.info.pack(side="left", fill="x", expand=True)
        tk.Button(dol, text=T("s_all"), command=self.wszystkie).pack(side="right")
        tk.Button(dol, text=T("s_add"), command=self.dodaj, bg="#A32D2D", fg="white").pack(side="right", padx=6)

    def szukaj(self):
        fraza = self.fraza.get().strip()
        if not fraza:
            return
        self.btn.configure(state="disabled")
        self.info.configure(text=T("s_busy"))

        def praca():
            try:
                w, blad = szukaj_lcsc(fraza), None
            except Exception as e:
                w, blad = [], e
            self.after(0, lambda: self.wyniki(w, blad))
        threading.Thread(target=praca, daemon=True).start()

    def wyniki(self, w, blad):
        self.btn.configure(state="normal")
        self.wiersze = w
        self.zazn = set()
        self.pokaz()
        if blad is not None:
            self.info.configure(text=T("s_err", blad))
        else:
            self.info.configure(text=(T("s_found", len(w)) + "   " + T("s_hint")) if w else T("s_none"))

    def pokaz(self):
        self.tab.delete(*self.tab.get_children())
        for w in self.wiersze:
            try:
                stan = int(float(w["stan"]))
            except (TypeError, ValueError):
                stan = 0
            if self.vstan.get() and stan <= 0:
                continue
            self.tab.insert("", "end", iid=w["kod"], values=(
                "☑" if w["kod"] in self.zazn else "☐", w["kod"], w["mfr"], w["pkg"], w["opis"],
                stan, w["cena"], T("yes") if w["basic"] else ""))

    def klik(self, ev):
        iid = self.tab.identify_row(ev.y)
        if not iid or self.tab.identify_region(ev.x, ev.y) == "heading":
            return
        if iid in self.zazn:
            self.zazn.discard(iid)
        else:
            self.zazn.add(iid)
        self.tab.set(iid, "z", "☑" if iid in self.zazn else "☐")
        return "break"

    def dwuklik(self, ev):
        iid = self.tab.identify_row(ev.y)
        if iid:
            import webbrowser
            webbrowser.open(STRONA_LCSC % iid)
        return "break"

    def wszystkie(self):
        widoczne = list(self.tab.get_children())
        if widoczne and all(i in self.zazn for i in widoczne):
            self.zazn.difference_update(widoczne)
        else:
            self.zazn.update(widoczne)
        for i in widoczne:
            self.tab.set(i, "z", "☑" if i in self.zazn else "☐")

    def www(self):
        import webbrowser
        from urllib.parse import quote
        webbrowser.open(SZUKAJ_LCSC_WWW % quote(self.fraza.get().strip()))

    def dodaj(self):
        if not self.zazn:
            messagebox.showwarning(T("s_title"), T("s_nosel"), parent=self)
            return
        kolejnosc = [w["kod"] for w in self.wiersze if w["kod"] in self.zazn]
        self.app.dodaj_numery(kolejnosc)
        self.zazn = set()
        self.pokaz()


# ====================== okno ======================
def nazwa_komponentu(baza):
    """Nazwa komponentu z plikow easyeda2kicad (baza = sciezka bez rozszerzenia)."""
    n = ""
    try:
        if os.path.exists(baza + ".kicad_sym"):
            with open(baza + ".kicad_sym", encoding="utf-8", errors="replace") as f:
                m = re.search(r'\(symbol\s+"([^"]+)"', f.read())
                n = m.group(1).split(":")[-1] if m else ""
        if not n and os.path.isdir(baza + ".pretty"):
            mods = sorted(x for x in os.listdir(baza + ".pretty") if x.endswith(".kicad_mod"))
            n = os.path.splitext(mods[0])[0] if mods else ""
        if not n and os.path.isdir(baza + ".3dshapes"):
            st = sorted(os.listdir(baza + ".3dshapes"))
            n = os.path.splitext(st[0])[0] if st else ""
    except OSError:
        pass
    return re.sub(r'[<>:"/\\|?*\s]+', "_", n).strip("._ ")


def przenies_komponent(tmp, lcsc, folder):
    """Przenosi pliki z folderu tymczasowego do <folder>/<nazwa>/<nazwa>.* ; zwraca nazwe albo ''."""
    zrodlo = os.path.join(tmp, lcsc)
    n = nazwa_komponentu(zrodlo) or lcsc
    cel_dir = os.path.join(folder, n)
    cel = os.path.join(cel_dir, n)
    os.makedirs(cel_dir, exist_ok=True)
    stary_3d = (zrodlo + ".3dshapes").replace("\\", "/")
    nowy_3d = (cel + ".3dshapes").replace("\\", "/")
    if os.path.exists(zrodlo + ".kicad_sym"):
        with open(zrodlo + ".kicad_sym", encoding="utf-8", errors="replace") as f:
            txt = f.read()
        with open(cel + ".kicad_sym", "w", encoding="utf-8") as f:
            f.write(txt.replace(lcsc + ":", n + ":"))
    for ext in (".pretty", ".3dshapes"):
        if os.path.isdir(zrodlo + ext):
            os.makedirs(cel + ext, exist_ok=True)
            for plik in os.listdir(zrodlo + ext):
                z, c = os.path.join(zrodlo + ext, plik), os.path.join(cel + ext, plik)
                if plik.endswith(".kicad_mod"):
                    with open(z, encoding="utf-8", errors="replace") as f:
                        txt = f.read()
                    txt = txt.replace(stary_3d, nowy_3d).replace(lcsc + ".3dshapes", n + ".3dshapes")
                    with open(c, "w", encoding="utf-8") as f:
                        f.write(txt)
                else:
                    os.replace(z, c)
    return n


def wczytaj_ustawienia():
    """Linie pliku ustawien: folder, PcbLib docelowa, SchLib docelowa, workspace (1/0), jezyk."""
    u = [os.path.join(os.path.expanduser("~"), "Documents", "EasyEDA_modele"), "", "", "1", jezyk_systemu()]
    try:
        plik = USTAWIENIA if os.path.exists(USTAWIENIA) else USTAWIENIA_STARE
        with open(plik, encoding="utf-8") as f:
            for i, l in enumerate(f.read().splitlines()[:5]):
                if l.strip():
                    u[i] = l.strip()
    except OSError:
        pass
    return u


def zapisz_ustawienia(folder, pcblib, schlib, workspace=True, jezyk=None):
    try:
        with open(USTAWIENIA, "w", encoding="utf-8") as f:
            f.write("\n".join([folder, pcblib or " ", schlib or " ", "1" if workspace else "0", jezyk or JEZYK]))
    except OSError:
        pass


def domyslny_folder():
    return wczytaj_ustawienia()[0]


class App(tk.Tk):
    def __init__(self):
        global JEZYK
        super().__init__()
        ust = wczytaj_ustawienia()
        JEZYK = ust[4] if ust[4] in dict(JEZYKI) else "en"
        self.geometry("1100x660")
        self.minsize(820, 500)
        self.proc = None
        self.pliki = []
        self.fp = None
        self._clip_petla = False
        self._clip_gen = 0
        self._clip_stan = False
        self._clip_ost = ""
        self._clip_blad = False
        self._okno_lcsc = None
        self.zbuduj(ust)

    def zmien_jezyk(self, _e=None):
        """Przebudowuje okno w wybranym jezyku, zachowujac wpisane dane."""
        global JEZYK
        nowy = dict((n, k) for k, n in JEZYKI).get(self.vjez.get(), "en")
        if nowy == JEZYK:
            return
        ids = self.ids.get("1.0", "end").strip()
        log = self.log.get("1.0", "end")
        opcje = (self.v3d.get(), self.vfp.get(), self.vsym.get(), self.vover.get(), self.valt.get())
        self._clip_stan = self.vclip.get()
        JEZYK = nowy
        self.zapisz_ust()
        self._clip_petla = False
        for w in self.winfo_children():
            w.destroy()
        self.zbuduj(wczytaj_ustawienia(), ids, log, opcje)

    def zbuduj(self, ust, ids="", log="", opcje=(True, True, True, True, True)):
        self.title("%s (easyeda2kicad)" % T("app"))
        podzial = tk.PanedWindow(self, orient="horizontal", sashwidth=6)
        podzial.pack(fill="both", expand=True)
        lewy = tk.Frame(podzial)
        prawy = tk.Frame(podzial)
        podzial.add(lewy, minsize=440)
        podzial.add(prawy, minsize=360)

        # ---- lewa strona: pobieranie ----
        ram = tk.Frame(lewy, padx=10, pady=8)
        ram.pack(fill="x")
        tk.Label(ram, text=T("lcsc"), anchor="w").grid(row=0, column=0, columnspan=2, sticky="w")
        jez = tk.Frame(ram)
        jez.grid(row=0, column=2, sticky="e")
        tk.Label(jez, text=T("lang")).pack(side="left")
        self.vjez = tk.StringVar(value=dict(JEZYKI)[JEZYK])
        m = tk.OptionMenu(jez, self.vjez, *[n for _, n in JEZYKI], command=self.zmien_jezyk)
        m.configure(width=8)
        m.pack(side="left")
        self.ids = tk.Text(ram, height=3, font=("Consolas", 10))
        self.ids.grid(row=1, column=0, columnspan=3, sticky="we", pady=(2, 8))
        if ids:
            self.ids.insert("1.0", ids)

        tk.Label(ram, text=T("folder")).grid(row=2, column=0, sticky="w")
        self.folder = tk.StringVar(value=ust[0])
        tk.Entry(ram, textvariable=self.folder).grid(row=2, column=1, sticky="we", padx=4)
        tk.Button(ram, text=T("choose"), command=self.wybierz).grid(row=2, column=2)

        lc = tk.Frame(ram)
        lc.grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 4))
        tk.Button(lc, text=T("b_find"), command=self.okno_lcsc, bg="#185FA5", fg="white").pack(side="left")
        self.vclip = tk.BooleanVar(value=getattr(self, "_clip_stan", False))
        tk.Checkbutton(lc, text=T("clip"), variable=self.vclip, command=self.schowek_przelacz).pack(side="left", padx=6)
        self.clip_lampka = tk.Label(lc, text="●", fg="#bbb", font=("Segoe UI", 12))
        self.clip_lampka.pack(side="left")
        self.schowek_start()

        tk.Label(ram, text=T("sub_info"), fg="#777", justify="left").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))

        self.pcblib = tk.StringVar(value=ust[1])
        self.schlib = tk.StringVar(value=ust[2])
        tk.Label(ram, text=T("my_pcb")).grid(row=6, column=0, sticky="w", pady=(6, 0))
        tk.Entry(ram, textvariable=self.pcblib).grid(row=6, column=1, sticky="we", padx=4, pady=(6, 0))
        tk.Button(ram, text=T("choose"), command=lambda: self.wybierz_bib(self.pcblib, "PcbLib")).grid(
            row=6, column=2, pady=(6, 0))
        tk.Label(ram, text=T("my_sch")).grid(row=7, column=0, sticky="w")
        tk.Entry(ram, textvariable=self.schlib).grid(row=7, column=1, sticky="we", padx=4)
        tk.Button(ram, text=T("choose"), command=lambda: self.wybierz_bib(self.schlib, "SchLib")).grid(
            row=7, column=2)
        self.vws = tk.BooleanVar(value=ust[3] == "1")
        tk.Checkbutton(ram, text=T("ws"), variable=self.vws,
                       command=self.zapisz_ust).grid(row=8, column=0, columnspan=3, sticky="w")
        tk.Label(ram, text=T("ws_hint"), fg="#777", justify="left").grid(row=10, column=0, columnspan=3, sticky="w")

        op = tk.Frame(ram)
        op.grid(row=4, column=0, columnspan=3, sticky="w", pady=8)
        self.v3d, self.vfp, self.vsym, self.vover, self.valt = [tk.BooleanVar(value=v) for v in opcje]
        tk.Checkbutton(op, text=T("o_3d"), variable=self.v3d).pack(side="left")
        tk.Checkbutton(op, text=T("o_fp"), variable=self.vfp).pack(side="left", padx=6)
        tk.Checkbutton(op, text=T("o_sym"), variable=self.vsym).pack(side="left")
        tk.Checkbutton(op, text=T("o_over"), variable=self.vover).pack(side="left", padx=6)
        tk.Checkbutton(op, text=T("o_alt"), variable=self.valt).pack(side="left")

        przyciski = tk.Frame(ram)
        przyciski.grid(row=9, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.btn = tk.Button(przyciski, text=T("b_get"), width=12, command=self.pobierz,
                             bg="#1D9E75", fg="white")
        self.btn.pack(side="left")
        tk.Button(przyciski, text=T("b_alt"), command=self.do_altium,
                  bg="#A32D2D", fg="white").pack(side="left", padx=6)
        tk.Button(przyciski, text=T("b_open"), command=self.otworz).pack(side="left")
        tk.Button(przyciski, text=T("b_inst"), command=self.instaluj).pack(side="left", padx=6)
        ram.columnconfigure(1, weight=1)

        self.log = scrolledtext.ScrolledText(lewy, height=10, font=("Consolas", 9), state="disabled")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.pisz(log.rstrip("\n") + "\n" if log.strip() else T("start"))

        # ---- prawa strona: pliki i podglad ----
        gora = tk.Frame(prawy, padx=6, pady=8)
        gora.pack(fill="x")
        tk.Label(gora, text=T("files")).pack(side="left")
        tk.Button(gora, text=T("b_refresh"), command=self.odswiez).pack(side="right")
        tk.Button(gora, text=T("b_openf"), command=self.otworz_plik).pack(side="right", padx=4)
        self.lista = tk.Listbox(prawy, height=7, font=("Consolas", 9), exportselection=False)
        self.lista.pack(fill="x", padx=6)
        self.lista.bind("<<ListboxSelect>>", self.wybrano)

        self.info = tk.Label(prawy, text="", anchor="w", fg="#555")
        self.info.pack(fill="x", padx=6, pady=(4, 0))
        self.ramka = tk.Frame(prawy)
        self.ramka.pack(fill="both", expand=True, padx=6, pady=6)
        self.canvas = tk.Canvas(self.ramka, bg="#f4f4f0", highlightthickness=0)
        self.tekst = scrolledtext.ScrolledText(self.ramka, font=("Consolas", 9))
        self.p3d = Podglad3D(self.canvas)
        self.tryb = None
        self.pokaz_canvas()
        self.odswiez()

    # ---------- LCSC: wyszukiwarka i schowek ----------
    def okno_lcsc(self):
        o = getattr(self, "_okno_lcsc", None)
        if o is not None:
            try:
                if o.winfo_exists():
                    o.lift()
                    o.focus_force()
                    return
            except tk.TclError:
                pass
        self._okno_lcsc = OknoLCSC(self)

    def dodaj_numery(self, nowe, zrodlo="s_added"):
        """Dopisuje numery LCSC do pola (bez powtorzen); zwraca faktycznie dodane."""
        jest = set(self.numery())
        dod = [n for n in nowe if n not in jest]
        if dod:
            tekst = self.ids.get("1.0", "end").rstrip()
            self.ids.delete("1.0", "end")
            self.ids.insert("1.0", (tekst + " " if tekst else "") + " ".join(dod))
            self.pisz(T(zrodlo, " ".join(dod)))
        return dod

    def czytaj_schowek(self):
        t = schowek_windows()
        if t is None:                         # nie Windows - przez tkinter
            try:
                t = self.clipboard_get()
            except tk.TclError:
                t = ""
        return t or ""

    def schowek_przelacz(self):
        self.pisz(T("clip_on") if self.vclip.get() else T("clip_off"))
        self.schowek_start()

    def schowek_start(self):
        try:
            self.clip_lampka.configure(fg="#1D9E75" if self.vclip.get() else "#bbb")
        except (AttributeError, tk.TclError):
            pass
        if self.vclip.get() and not getattr(self, "_clip_petla", False):
            self._clip_petla = True
            self._clip_gen = getattr(self, "_clip_gen", 0) + 1
            self._clip_blad = False
            try:
                self._clip_ost = self.czytaj_schowek()   # to, co juz bylo w schowku, pomijamy
            except Exception:
                self._clip_ost = ""
            g = self._clip_gen
            self.after(500, lambda: self.schowek_krok(g))

    def schowek_krok(self, g):
        if g != self._clip_gen:
            return                       # stara petla (np. po zmianie jezyka)
        if not self.vclip.get():
            self._clip_petla = False
            return
        try:
            t = self.czytaj_schowek()
            self._clip_blad = False
        except Exception as e:
            if not self._clip_blad:      # blad zglaszamy raz, potem probujemy dalej
                self.pisz(T("clip_err", e))
                self._clip_blad = True
            t = None
        if t is not None and t != self._clip_ost:
            self._clip_ost = t
            if t.strip():
                num = numery_z_tekstu(t[:5000])
                if not num:
                    skrot = " ".join(t.split())
                    self.pisz(T("clip_none", skrot[:60] + ("…" if len(skrot) > 60 else "")))
                elif not self.dodaj_numery(num, "clip_add"):
                    self.pisz(T("clip_dup", " ".join(num)))
                try:
                    self.clip_lampka.configure(fg="#E8A33D")
                    self.after(400, lambda: self.vclip.get() and self.clip_lampka.configure(fg="#1D9E75"))
                except tk.TclError:
                    pass
        self.after(500, lambda: self.schowek_krok(g))

    # ---------- pomocnicze ----------
    def pisz(self, tekst):
        self.log.configure(state="normal")
        self.log.insert("end", tekst)
        self.log.see("end")
        self.log.configure(state="disabled")

    def pisz_bezp(self, tekst):
        self.after(0, self.pisz, tekst)

    def wybierz(self):
        p = filedialog.askdirectory(initialdir=self.folder.get() or os.path.expanduser("~"))
        if p:
            self.folder.set(p)
            self.odswiez()

    def otworz(self):
        p = self.folder.get()
        os.makedirs(p, exist_ok=True)
        if os.name == "nt":
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])

    def numery(self):
        tekst = self.ids.get("1.0", "end").upper()
        return list(dict.fromkeys(re.findall(r"C\d{3,}", tekst)))

    def wykonaj(self, argv):
        """Uruchamia polecenie i przepisuje wyjscie do logu; zwraca kod wyjscia (wywolywac w watku)."""
        try:
            self.proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace",
                                         creationflags=NO_WINDOW)
            for linia in self.proc.stdout:
                self.pisz_bezp(linia)
            return self.proc.wait()
        except FileNotFoundError as e:
            self.pisz_bezp(T("err", e))
            return -1
        finally:
            self.proc = None

    def uruchom(self, argv, po=None):
        def praca():
            try:
                self.proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             text=True, encoding="utf-8", errors="replace",
                                             creationflags=NO_WINDOW)
                for linia in self.proc.stdout:
                    self.pisz_bezp(linia)
                kod = self.proc.wait()
                self.pisz_bezp(T("end_code", kod))
            except FileNotFoundError as e:
                self.pisz_bezp(T("err", e))
            finally:
                self.proc = None
                self.after(0, lambda: self.btn.configure(state="normal"))
                if po:
                    self.after(0, po)
        self.btn.configure(state="disabled")
        threading.Thread(target=praca, daemon=True).start()

    # ---------- pobieranie ----------
    def instaluj(self):
        self.pisz(T("installing"))
        self.uruchom([sys.executable, "-m", "pip", "install", "--upgrade", "easyeda2kicad"])

    def pobierz(self):
        ids = self.numery()
        if not ids:
            messagebox.showwarning(T("no_ids_t"), T("no_ids"))
            return
        if not (self.v3d.get() or self.vfp.get() or self.vsym.get()):
            messagebox.showwarning(T("nothing_t"), T("nothing"))
            return
        folder = os.path.normpath(self.folder.get().strip())
        os.makedirs(folder, exist_ok=True)
        self.zapisz_ust()
        opcje = []
        if self.v3d.get() and self.vfp.get() and self.vsym.get():
            opcje.append("--full")
        else:
            if self.v3d.get():
                opcje.append("--3d")
            if self.vfp.get():
                opcje.append("--footprint")
            if self.vsym.get():
                opcje.append("--symbol")
        self.btn.configure(state="disabled")
        threading.Thread(target=self._pobierz_watek, args=(ids, folder, opcje), daemon=True).start()

    def _pobierz_watek(self, ids, folder, opcje):
        gotowe = []
        for cid in ids:
            self.pisz_bezp(T("downloading", cid))
            tmp = os.path.join(folder, "_pobieranie_" + cid)
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            kod = self.wykonaj([sys.executable, "-m", "easyeda2kicad", "--lcsc_id", cid,
                                "--output", os.path.join(tmp, cid), "--overwrite"] + opcje)
            try:
                n = przenies_komponent(tmp, cid, folder)
                if os.listdir(os.path.join(folder, n)):
                    gotowe.append(n)
                    self.pisz_bezp(T("moved", cid, os.path.join(folder, n)))
                else:
                    os.rmdir(os.path.join(folder, n))
                    self.pisz_bezp(T("nothing_got", cid, kod))
            except Exception as e:
                self.pisz_bezp(T("move_err", cid, e))
            shutil.rmtree(tmp, ignore_errors=True)
        self.pisz_bezp(T("end"))
        self.after(0, lambda: self.btn.configure(state="normal"))
        self.after(0, lambda: self.po_pobraniu(gotowe))

    def wybierz_bib(self, zmienna, ext):
        p = filedialog.askopenfilename(
            initialdir=os.path.dirname(zmienna.get()) or self.folder.get(),
            filetypes=[("Altium " + ext, "*." + ext), ("Wszystkie", "*.*")])
        if p:
            zmienna.set(os.path.normpath(p))
            self.zapisz_ust()

    def zapisz_ust(self):
        folder = self.folder.get().strip()
        zapisz_ustawienia(folder, self.pcblib.get().strip(), self.schlib.get().strip(), self.vws.get(), JEZYK)
        try:   # jeden skrypt importu w glownym folderze - zawsze z aktualnymi ustawieniami
            if folder and os.path.isdir(folder):
                zapisz_skrypt_importu(folder, self.pcblib.get().strip(), self.schlib.get().strip(),
                                      self.vws.get())
        except OSError as e:
            self.pisz(T("script_err", e))

    def komponenty(self):
        """Podfoldery komponentow: <folder>/<n>/<n>.kicad_sym albo <n>.pretty."""
        folder = self.folder.get().strip()
        wynik = []
        if os.path.isdir(folder):
            for n in sorted(os.listdir(folder)):
                b = os.path.join(folder, n, n)
                if os.path.exists(b + ".kicad_sym") or os.path.isdir(b + ".pretty"):
                    wynik.append(n)
        return wynik

    def konwertuj(self, nazwy):
        folder = self.folder.get().strip()
        self.zapisz_ust()
        dane = []
        for n in nazwy:
            self.pisz(T("data_for", n))
            try:
                w = zapisz_e2a(os.path.join(folder, n), n, log=self.pisz)
                if w:
                    dane.append(w)
                else:
                    self.pisz(T("no_fp_sym"))
            except Exception as e:
                self.pisz(T("conv_err", n, e))
        skrypt = os.path.join(os.path.normpath(folder), SKRYPT)
        self.pisz(T("script_info", skrypt))
        self.odswiez()
        return dane

    def do_altium(self):
        nazwy = self.komponenty()
        if not nazwy:
            messagebox.showwarning(T("b_alt"), T("no_comp"))
            return
        dane = self.konwertuj(nazwy)
        if not dane:
            return
        if self.vws.get():
            gdzie = T("where_ws")
        elif self.pcblib.get().strip() or self.schlib.get().strip():
            gdzie = T("where_my", self.pcblib.get(), self.schlib.get())
        else:
            gdzie = T("where_sep")
        messagebox.showinfo(T("b_alt"), T("alt_done", len(dane), os.path.join(
            os.path.normpath(self.folder.get().strip()), SKRYPT), gdzie))

    def po_pobraniu(self, gotowe=()):
        if self.valt.get() and gotowe:
            self.konwertuj(gotowe)
        stare = set(self.pliki)
        self.odswiez()
        nowe = [i for i, p in enumerate(self.pliki) if p not in stare]
        idx = nowe[0] if nowe else (0 if self.pliki else None)
        if idx is not None:
            self.lista.selection_clear(0, "end")
            self.lista.selection_set(idx)
            self.lista.see(idx)
            self.pokaz(self.pliki[idx])

    # ---------- lista plikow i podglad ----------
    def odswiez(self):
        folder = self.folder.get()
        pliki = []
        if os.path.isdir(folder):
            for kat, _, nazwy in os.walk(folder):
                for n in nazwy:
                    if n.lower().endswith((".step", ".stp", ".wrl", ".kicad_mod", ".kicad_sym", ".pas", ".e2a")):
                        pliki.append(os.path.join(kat, n))
        pliki.sort(key=lambda p: (-os.path.getmtime(p), p))
        self.pliki = pliki
        self.lista.delete(0, "end")
        for p in pliki:
            self.lista.insert("end", os.path.relpath(p, folder))

    def wybrano(self, _e=None):
        sel = self.lista.curselection()
        if sel:
            self.pokaz(self.pliki[sel[0]])

    def otworz_plik(self):
        p = filedialog.askopenfilename(
            initialdir=self.folder.get(),
            filetypes=[(T("f_models"), "*.wrl *.step *.stp *.kicad_mod *.kicad_sym"),
                       (T("f_all"), "*.*")])
        if p:
            self.pokaz(p)

    def pokaz_canvas(self):
        if self.tryb != "canvas":
            self.tekst.pack_forget()
            self.canvas.pack(fill="both", expand=True)
            self.tryb = "canvas"

    def pokaz_tekst(self, tresc):
        if self.tryb != "tekst":
            self.canvas.pack_forget()
            self.tekst.pack(fill="both", expand=True)
            self.tryb = "tekst"
        self.tekst.delete("1.0", "end")
        self.tekst.insert("1.0", tresc)

    def pokaz(self, sciezka):
        nazwa = os.path.basename(sciezka)
        low = nazwa.lower()
        try:
            if low.endswith((".step", ".stp")):
                wrl = os.path.splitext(sciezka)[0] + ".wrl"
                if os.path.exists(wrl):
                    self.info.configure(text=nazwa + T("from_wrl"))
                    self.pokaz_3d(wrl)
                else:
                    self.info.configure(text=nazwa + T("no_wrl"))
                    self.pokaz_tekst(T("no_wrl_txt"))
            elif low.endswith(".wrl"):
                self.info.configure(text=nazwa)
                self.pokaz_3d(sciezka)
            elif low.endswith(".kicad_mod"):
                self.fp = wczytaj_kicad_mod(sciezka)
                self.info.configure(text=nazwa + T("top_view"))
                self.pokaz_canvas()
                self.canvas.bind("<Configure>", lambda e: rysuj_footprint(self.canvas, self.fp))
                self.canvas.update_idletasks()
                rysuj_footprint(self.canvas, self.fp)
            else:
                with open(sciezka, encoding="utf-8", errors="replace") as f:
                    self.info.configure(text=nazwa)
                    self.pokaz_tekst(f.read(200000))
        except Exception as e:  # zly plik - nie wywracaj programu
            self.info.configure(text=nazwa + T("read_err"))
            self.pokaz_tekst(T("show_err", e))

    def pokaz_3d(self, wrl):
        self.pokaz_canvas()
        self.canvas.bind("<Configure>", lambda e: self.p3d.rysuj())
        self.canvas.update_idletasks()
        ksztalty = wczytaj_wrl(wrl)
        n = sum(len(s) for _, _, s in ksztalty)
        self.info.configure(text=self.info.cget("text") + T("faces", n))
        self.p3d.ustaw(ksztalty)


if __name__ == "__main__":
    App().mainloop()
