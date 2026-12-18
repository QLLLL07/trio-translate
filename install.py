#!/usr/bin/python3
"""Install Trio for this user, keeping unrelated niri settings intact."""

import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or HOME / ".config")
NIRI = (CONFIG / "niri/config.kdl").resolve()
COMMAND = HOME / ".local/bin/trio-translate"
DESKTOP = HOME / ".local/share/applications/local.trio.Translate.desktop"
SETTINGS = CONFIG / "trio-translate/settings.toml"
RULE = r'''// Trio Translate
window-rule {
    match app-id=r#"^local\.trio\.Translate$"#
    open-floating true
    open-focused true
    default-floating-position x=0 y=230 relative-to="top"
    default-column-width {}
    geometry-corner-radius 14
    clip-to-geometry true
    focus-ring {
        width 2
        active-color "#389783"
    }
}

'''
BIND = f'''    Super+Shift+T repeat=false hotkey-overlay-title="Translate selection with Trio" {{ spawn "{COMMAND}" "--selection"; }}
'''
SCREEN_BIND = f'''    Super+Shift+S repeat=false hotkey-overlay-title="Translate a screen region with Trio" {{ spawn "{COMMAND}" "--screen"; }}
'''
ENTRY = f'''[Desktop Entry]
Type=Application
Name=Trio Translate
GenericName=Translator
Comment=Translate between English, Japanese and Simplified Chinese
Exec="{COMMAND}"
Icon={ROOT}/trio.svg
Terminal=false
Categories=Education;Languages;
Keywords=translate;Japanese;Chinese;English;翻译;翻訳;
StartupNotify=true
'''


def patch_niri(original, remove):
    clean = original.replace(RULE, "").replace(BIND, "").replace(SCREEN_BIND, "")
    if remove:
        return clean
    marker = "binds {\n"
    if clean.count("\n" + marker) != 1:
        raise SystemExit("Could not identify the binds section. Left niri unchanged.")
    return clean.replace("\n" + marker, "\n" + RULE + marker + BIND + SCREEN_BIND, 1)


def ensure_capture_tools():
    """Use system packages when available or unpack verified Arch binaries locally."""
    directory = ROOT / ".tools"
    for name in ("slurp", "grim"):
        target = directory / name
        if shutil.which(name) or os.access(target, os.X_OK):
            continue
        package = subprocess.check_output(
            ["pacman", "-Sp", "--print-format", "%n %h %l", name], text=True)
        digest, url = next(row.split()[1:] for row in package.splitlines()
                           if row.startswith(name + " "))
        archive = f"https://archive.archlinux.org/packages/{name[0]}/{name}/{url.split('/')[-1]}"
        for mirror in (url, archive):
            data = subprocess.run(["curl", "-fsSL", "--max-time", "25", mirror],
                                  stdout=subprocess.PIPE)
            if not data.returncode and hashlib.sha256(data.stdout).hexdigest() == digest:
                break
        else:
            raise SystemExit(f"Couldn't verify the Arch package for {name}.")
        contents = subprocess.check_output(["bsdtar", "-xOf", "-", f"usr/bin/{name}"],
                                           input=data.stdout)
        directory.mkdir(exist_ok=True)
        target.write_bytes(contents)
        target.chmod(0o755)


def install(remove):
    if (COMMAND.is_symlink() or COMMAND.exists()) and (
            not COMMAND.is_symlink() or COMMAND.resolve() != ROOT / "launch"):
        raise SystemExit(f"Unrelated launcher at {COMMAND}. Left unchanged.")
    if DESKTOP.exists() and DESKTOP.read_text() != ENTRY:
        raise SystemExit(f"Unrelated launcher at {DESKTOP}. Left unchanged.")

    original = NIRI.read_text()
    modified = patch_niri(original, remove)
    with tempfile.TemporaryDirectory(dir=NIRI.parent) as folder:
        new = Path(folder) / "config.kdl"
        new.write_text(modified)
        shutil.copymode(NIRI, new)
        subprocess.run(["niri", "validate", "-c", new], check=True)
        if not remove:
            ensure_capture_tools()
            COMMAND.parent.mkdir(parents=True, exist_ok=True)
            DESKTOP.parent.mkdir(parents=True, exist_ok=True)
            if not COMMAND.is_symlink():
                COMMAND.symlink_to(ROOT / "launch")
            DESKTOP.write_text(ENTRY)
            if not SETTINGS.exists():
                SETTINGS.parent.mkdir(parents=True, exist_ok=True)
                SETTINGS.write_text(
                    '# Fallback when the desktop has no HTTPS_PROXY. Use "" for direct access.\n'
                    'proxy = "http://127.0.0.1:10808"\n'
                    '# "auto" allows MyMemory when Google is rate limited. Or use "google" or "mymemory".\nprovider = "auto"\n'
                )
        if original != modified:
            backup_dir = HOME / ".local/state/trio-translate"
            backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            backup = backup_dir / datetime.now().strftime("config-%Y%m%d-%H%M%S-%f.kdl")
            if NIRI.read_text() != original:
                raise SystemExit("The niri file changed during installation. Please retry.")
            shutil.copy2(NIRI, backup)
            new.replace(NIRI)
            print("Backed up niri to", backup)
        if remove:
            DESKTOP.unlink(missing_ok=True)
            COMMAND.unlink(missing_ok=True)
    print("Shortcuts and launcher removed." if remove else
          "Installed Trio Translate with Super+Shift+T and Super+Shift+S.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--uninstall", action="store_true")
    install(parser.parse_args().uninstall)
