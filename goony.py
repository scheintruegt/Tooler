#!/usr/bin/env python3
"""Neon Anime Downloader mit SSH-Upload."""

import json
import os
import re
import subprocess
import sys
import time
import getpass
import shutil
import unicodedata
from pathlib import Path

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def display_width(text):
    visible = ANSI_ESCAPE.sub("", text)
    return sum(
        0 if unicodedata.combining(char) else
        2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        for char in visible
    )


def center_line(line):
    if not line.strip():
        return line
    width = shutil.get_terminal_size(fallback=(80, 24)).columns
    padding = max(0, (width - display_width(line)) // 2)
    return " " * padding + line


def centered_text(text):
    parts = re.split(r"(\r\n|\n|\r)", text)
    return "".join(
        part if part in ("\r\n", "\n", "\r") else center_line(part)
        for part in parts
    )


def ui_print(*values, sep=" ", end="\n"):
    sys.stdout.write(centered_text(sep.join(str(value) for value in values)) + end)


try:
    import pyfiglet
except ImportError:
    pyfiglet = None

try:
    import paramiko
except ImportError:
    ui_print("Fehler: Das Modul 'paramiko' fehlt.")
    ui_print("Bitte führe zuerst aus: python -m pip install paramiko")
    sys.exit(1)

CMD = [sys.executable, "-m", "reanimdl"]
DEFAULT_DIR = Path.home() / "Videos" / "Anime"
CONFIG_FILE = Path(__file__).parent / "anime_config.json"


if os.name == "nt":
    os.system("")

C = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "cyan": "\033[96m",
    "pink": "\033[95m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "red": "\033[91m",
}


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def style(text, *styles):
    return "".join(C[name] for name in styles) + str(text) + C["reset"]


def divider(char="-", width=48):
    return style(char * width, "dim")


def banner():
    clear()
    ui_print()
    logo = """
▄▄▄▄▄            ▄▄▌  ▄▄▄ .▄▄▄  
•██  ▪     ▪     ██•  ▀▄.▀·▀▄ █·
 ▐█.▪ ▄█▀▄  ▄█▀▄ ██▪  ▐▀▀▪▄▐▀▀▄ 
 ▐█▌·▐█▌.▐▌▐█▌.▐▌▐█▌▐▌▐█▄▄▌▐█•█▌
 ▀▀▀  ▀█▄▀▪ ▀█▄▀▪.▀▀▀  ▀▀▀ .▀  ▀
                                 """
    ui_print(style(logo, "cyan", "bold"))
    ui_print(style("   A N I M E  DOWNLOADER", "pink", "bold"))
    ui_print(divider("="))


def status(message, kind="cyan"):
    icons = {"cyan": "[i]", "green": "[+]", "yellow": "[!]", "red": "[x]"}
    ui_print(style(f"\n  {icons[kind]} {message}", kind))


def section(title):
    ui_print(f"\n  {style(title.upper(), 'cyan', 'bold')}")
    ui_print(divider())


def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "output_dir": str(DEFAULT_DIR),
        "quality": "1080",
        "ssh_host": "",
        "ssh_port": "22",
        "ssh_user": "",
        "ssh_path": ""
    }


def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)


def run(args, capture=True):
    if capture:
        r = subprocess.run(
            CMD + args, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    return subprocess.run(CMD + args).returncode, ""


def ask(prompt, default=""):
    val = input(centered_text(prompt)).strip()
    return val if val else default


def pause():
    input(centered_text(style("\n  [ENTER] ", "pink", "bold") + "Zurück zum Menü..."))


def parse_results(text):
    results, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        m = re.match(r"\s*\d+\.\s+(.+)", lines[i])
        if m:
            # Titel extrahieren und für Ordnernamen bereinigen
            raw_title = m.group(1).strip()
            safe_title = re.sub(r'[<>:"/\\|?*]', '_', raw_title).strip()
            
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            aid = lines[j].strip() if j < len(lines) else ""
            meta = lines[j + 1].strip() if j + 1 < len(lines) else ""
            if re.fullmatch(r"[a-z0-9][a-z0-9\-]+", aid):
                results.append({"title": safe_title, "id": aid, "meta": meta})
                i = j + 1
                continue
        i += 1
    return results


def search_and_pick():
    section("Anime suchen")
    query = ask(style("  > Suchbegriff: ", "pink", "bold"))
    if not query:
        return None

    status("Durchsuche das Anime-Netzwerk...")
    _, out = run(["search", query])
    results = parse_results(out)

    if results:
        section("Suchergebnisse")
        for n, r in enumerate(results, 1):
            ui_print(f"  {style(f'{n:>2}', 'pink', 'bold')}  {style(r['title'], 'bold')}")
            ui_print(f"      {style(r['meta'], 'dim')}")
    else:
        ui_print(out.strip() or "Keine Ergebnisse.")
        status("Liste konnte nicht gelesen werden – ID manuell eingeben.", "yellow")

    ui_print()
    choice = ask(style("  > Nummer oder ID ", "pink", "bold") + "[Enter = zurück]: ")
    if not choice:
        return None
    if choice.isdigit() and results and 1 <= int(choice) <= len(results):
        return results[int(choice) - 1]["id"], results[int(choice) - 1]["title"]
    
    # Fallback, wenn manuell eine ID eingegeben wurde
    return choice, f"Anime_{choice}"


def upload_files(files, anime_title, config):
    if not files:
        status("Keine neuen Dateien zum Hochladen gefunden.", "yellow")
        return

    host = config.get("ssh_host")
    user = config.get("ssh_user")
    port = int(config.get("ssh_port", 22))
    base_path = config.get("ssh_path")

    if not host or not user or not base_path:
        status("SSH ist nicht vollständig konfiguriert. Upload übersprungen.", "yellow")
        return

    section(f"SSH-Upload nach {user}@{host}")
    password = getpass.getpass(centered_text(f"Passwort für {user}@{host}: "))

    try:
        transport = paramiko.Transport((host, port))
        transport.connect(username=user, password=password)
        sftp = paramiko.SFTPClient.from_transport(transport)

        # Zielordner auf dem Server erstellen (basierend auf dem Anime-Titel)
        remote_folder = f"{base_path.rstrip('/')}/{anime_title}"
        
        try:
            sftp.stat(remote_folder)
        except IOError:
            status(f"Erstelle Remote-Ordner: {remote_folder}")
            sftp.mkdir(remote_folder)

        for index, filepath in enumerate(files, 1):
            filename = os.path.basename(filepath)
            remote_file = f"{remote_folder}/{filename}"
            ui_print(f"\n  {style(f'[{index}/{len(files)}]', 'pink', 'bold')} {filename}")
            sftp.put(filepath, remote_file)
            status("Upload abgeschlossen.", "green")
            
            # Datei nach erfolgreichem Upload lokal löschen
            try:
                os.remove(filepath)
                ui_print(style("     Lokale Datei bereinigt.", "dim"))
            except Exception as e:
                status(f"Konnte lokale Datei nicht löschen: {e}", "yellow")

        sftp.close()
        transport.close()
        status(f"{len(files)} Datei(en) erfolgreich synchronisiert.", "green")
    except paramiko.AuthenticationException:
        ui_print("\nFehler: Authentifizierung fehlgeschlagen (falsches Passwort?).")
        ui_print("Die Dateien wurden NICHT gelöscht.")
    except Exception as e:
        ui_print(f"\nFehler beim SSH-Upload: {e}")
        ui_print("Die Dateien wurden NICHT gelöscht.")


def do_download(aid, anime_title, config):
    section(anime_title)
    eps = ask(style("  > Folgen ", "pink", "bold") + "[all / 1-3,7 / latest]: ", "all")

    ui_print(f"\n  {style('Audiospur', 'bold')}")
    ui_print("    " + style("1", "pink", "bold") + "  Englischer Dub  " + style("[Standard]", "dim"))
    ui_print("    " + style("2", "pink", "bold") + "  Untertitel (Japanisch)")
    ui_print("    " + style("3", "pink", "bold") + "  Beide (Dual)")
    audio = ask(style("  > Auswahl ", "pink", "bold") + "[1]: ", "1")

    quality = ask(f"\n  Qualität (1080 / 720 / 480) [{config['quality']}]: ", config['quality'])
    out_dir = ask(f"  Zielordner [{config['output_dir']}]: ", config['output_dir'])

    os.makedirs(out_dir, exist_ok=True)
    start_time = time.time()

    args = ["download", aid]

    if eps and eps.lower() != "all":
        if eps.lower() == "latest":
            n = ask("Wie viele neueste Folgen? [5]: ", "5")
            args += ["--latest", n]
        else:
            args += ["-e", eps]

    if audio == "2":
        pass
    elif audio == "3":
        args += ["--dual"]
    else:
        args += ["--dub"]

    args += ["-q", quality, "-o", out_dir]

    status("Download gestartet...")
    ui_print(divider())
    run(args, capture=False)
    ui_print(divider())
    status("Download abgeschlossen.", "green")

    new_files = []
    for root, _, files in os.walk(out_dir):
        for f in files:
            if f.endswith(".mkv"):
                fp = os.path.join(root, f)
                if os.path.getmtime(fp) >= start_time - 5:
                    new_files.append(fp)

    if new_files:
        upload = ask(f"\n  Dateien in den Remote-Ordner '{anime_title}' synchronisieren? (j/n) [j]: ", "j").lower()
        if upload == "j":
            upload_files(new_files, anime_title, config)
    else:
        ui_print("Keine neuen MKV-Dateien gefunden.")


def do_settings(config):
    section("Einstellungen")
    rows = [
        ("Zielordner", config["output_dir"]),
        ("Qualität", config["quality"]),
        ("SSH Host", config["ssh_host"]),
        ("SSH Port", config["ssh_port"]),
        ("SSH User", config["ssh_user"]),
        ("SSH Zielpfad", config["ssh_path"]),
    ]
    for label, value in rows:
        ui_print(f"  {style(label + ':', 'cyan')}  {value or style('nicht gesetzt', 'dim')}")

    ui_print(style("\n  Zum Ändern Wert eingeben. Enter behält den bisherigen Wert.", "dim"))
    config['output_dir'] = ask(f"Zielordner [{config['output_dir']}]: ", config['output_dir'])
    config['quality'] = ask(f"Qualität [{config['quality']}]: ", config['quality'])
    
    ui_print("\n[ SSH-Server Einstellungen ]")
    config['ssh_host'] = ask(f"IP / Hostname [{config['ssh_host']}]: ", config['ssh_host'])
    config['ssh_port'] = ask(f"Port [{config['ssh_port']}]: ", config['ssh_port'])
    config['ssh_user'] = ask(f"Benutzername [{config['ssh_user']}]: ", config['ssh_user'])
    config['ssh_path'] = ask(f"Zielpfad auf Server (z.B. /home/user/anime) [{config['ssh_path']}]: ", config['ssh_path'])

    save_config(config)
    ui_print("\nEinstellungen gespeichert!")


def main():
    code, out = run(["--version"])
    if code != 0:
        banner()
        status("reanimdl wurde nicht gefunden.", "red")
        ui_print("  Installation: " + style("python -m pip install reanimdl", "yellow"))
        sys.exit(1)

    config = load_config()

    while True:
        banner()
        ui_print(f"  {style('DASHBOARD', 'cyan', 'bold')}")
        ui_print(divider())
        ui_print(f"  {style('1', 'pink', 'bold')}  " + style("Anime entdecken & herunterladen", "bold"))
        ui_print(f"  {style('2', 'pink', 'bold')}  Einstellungen")
        ui_print(f"  {style('3', 'pink', 'bold')}  Beenden")
        ui_print(divider())
        ui_print(f"  {style('Output', 'dim')}: {config['output_dir']}")
        ui_print(f"  {style('SSH', 'dim')}:   {config['ssh_user']}@{config['ssh_host']}" if config['ssh_host'] else "  " + style("SSH nicht konfiguriert", "dim"))
        choice = ask(style("\n  > Auswahl ", "pink", "bold") + "[1]: ", "1")

        try:
            if choice == "1":
                res = search_and_pick()
                if res:
                    aid, title = res
                    do_download(aid, title, config)
                    pause()
            elif choice == "2":
                do_settings(config)
                pause()
            elif choice == "3":
                ui_print("\nTschüss.")
                break
            else:
                ui_print("Ungültige Auswahl.")
        except KeyboardInterrupt:
            ui_print("\n\nAbgebrochen.")
            break


if __name__ == "__main__":
    main()