"""Select an area on Wayland and recognize the returned PNG locally."""

from functools import lru_cache
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from threading import Lock

TOOLS = Path(__file__).resolve().parent / ".tools"
_OCR_LOCK = Lock()


class CaptureError(Exception):
    """A message that can be displayed without revealing captured content."""


def executable(name):
    system = shutil.which(name)
    if system:
        return system
    local = TOOLS / name
    if local.is_file():
        return str(local)
    raise CaptureError(f"Missing {name}. Run install.py to set up screen capture.")


def _grab_linux():
    """Select a region with Wayland tools, then return PNG bytes."""
    if not (shutil.which("slurp") or (TOOLS / "slurp").is_file()) or not (
            shutil.which("grim") or (TOOLS / "grim").is_file()):
        return _grab_linux_desktop()
    try:
        picker = subprocess.run(
            [executable("slurp"), "-b", "#10242966", "-c", "#38e8ca", "-w", "2"],
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )
        area = picker.stdout.strip()
        if picker.returncode and picker.stderr.strip().lower() in ("", "selection cancelled"):
            return None
        match = re.fullmatch(r"-?\d+,-?\d+ (\d+)x(\d+)", area)
        if picker.returncode or not match:
            raise CaptureError("Couldn’t open the region picker. Try Super+Shift+S again.")
        if min(map(int, match.groups())) < 3:
            return None
        # Pass only the chosen geometry to grim. '-' writes to stdout.
        shot = subprocess.run([executable("grim"), "-g", area, "-t", "png", "-l", "1", "-"],
                              capture_output=True, check=True, timeout=8)
        if not shot.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
            raise CaptureError("No screenshot received. Try selecting the text again.")
        return shot.stdout
    except (OSError, subprocess.SubprocessError):
        raise CaptureError("Couldn’t capture the region. Check the Wayland session.") from None


def _grab_linux_desktop():
    """Use common X11/desktop screenshot helpers when Wayland tools are absent."""
    candidates = (
        ("gnome-screenshot", ("-a", "-f")),
        ("maim", ("-s",)),
        ("xfce4-screenshooter", ("-r", "-s")),
    )
    for name, options in candidates:
        command = shutil.which(name)
        if not command:
            continue
        path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as output:
                path = output.name
            result = subprocess.run([command, *options, path],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=120)
            if result.returncode:
                return None
            data = Path(path).read_bytes()
            if data.startswith(b"\x89PNG\r\n\x1a\n"):
                return data
            raise CaptureError("No screenshot received. Try selecting the text again.")
        except (OSError, subprocess.SubprocessError):
            raise CaptureError("Couldn’t capture the region. Check desktop permissions.") from None
        finally:
            if path:
                try:
                    Path(path).unlink()
                except OSError:
                    pass
    raise CaptureError("Install slurp and grim, or a desktop screenshot tool, to capture regions.")


def _grab_macos():
    """Use the built-in interactive screencapture picker on macOS."""
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as output:
            path = output.name
        result = subprocess.run(
            ["screencapture", "-i", "-x", "-t", "png", path],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=120,
        )
        if result.returncode or not Path(path).is_file() or Path(path).stat().st_size == 0:
            return None
        data = Path(path).read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise CaptureError("No screenshot received. Try selecting the text again.")
        return data
    except FileNotFoundError:
        raise CaptureError("macOS screencapture is unavailable on this system.") from None
    except (OSError, subprocess.SubprocessError):
        raise CaptureError("Couldn’t capture the region. Check Screen Recording permission.") from None
    finally:
        if path:
            try:
                Path(path).unlink()
            except OSError:
                pass


def _grab_windows():
    """Show a small Tk overlay and crop a Pillow screen grab on Windows."""
    try:
        import tkinter as tk
        from PIL import ImageGrab
    except ImportError:
        raise CaptureError("Install Pillow to capture a screen region on Windows.") from None

    try:
        image = ImageGrab.grab(all_screens=True)
        root = tk.Tk()
        root.withdraw()
        overlay = tk.Toplevel(root)
        overlay.attributes("-fullscreen", True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.25)
        overlay.configure(background="black")
        canvas = tk.Canvas(overlay, cursor="cross", highlightthickness=0,
                           background="black")
        canvas.pack(fill="both", expand=True)
        state = {"start": None, "rect": None}

        def press(event):
            state["start"] = (event.x, event.y)
            state["rect"] = canvas.create_rectangle(event.x, event.y, event.x, event.y,
                                                     outline="#38e8ca", width=2)

        def move(event):
            if state["start"] and state["rect"]:
                x, y = state["start"]
                canvas.coords(state["rect"], x, y, event.x, event.y)

        def release(event):
            if state["start"]:
                x, y = state["start"]
                state["start"] = None
                state["rect"] = (min(x, event.x), min(y, event.y),
                                  max(x, event.x), max(y, event.y))
                overlay.destroy()

        canvas.bind("<ButtonPress-1>", press)
        canvas.bind("<B1-Motion>", move)
        canvas.bind("<ButtonRelease-1>", release)
        overlay.bind("<Escape>", lambda _event: overlay.destroy())
        overlay.focus_force()
        root.wait_window(overlay)
        rect = state["rect"]
        root.destroy()
        if not rect or rect[2] - rect[0] < 3 or rect[3] - rect[1] < 3:
            return None
        return _png_bytes(image.crop(rect))
    except CaptureError:
        raise
    except Exception as error:
        raise CaptureError("Couldn’t capture the region. Check screen capture permission.") from error


def _png_bytes(image):
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def grab_region():
    """Return PNG bytes, or None on cancellation, on the current desktop."""
    if sys.platform == "win32":
        return _grab_windows()
    if sys.platform == "darwin":
        return _grab_macos()
    return _grab_linux()


@lru_cache(maxsize=1)
def _engine():
    # Import the neural network runtime only for a screenshot, never for a normal launch.
    from rapidocr import RapidOCR

    return RapidOCR(params={
        "Global.log_level": "error",
        "Global.use_cls": False,
        "EngineConfig.onnxruntime.intra_op_num_threads": 3,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        "Det.limit_type": "max",
        "Det.limit_side_len": 1600,
    })


def recognize(png):
    """Run the bundled multilingual models. Preserve editable line breaks."""
    try:
        with _OCR_LOCK:
            result = _engine()(png)
            lines = [line.strip() for line in (result.txts or ()) if line.strip()]
    except Exception as error:
        raise CaptureError("Local text recognition failed. Try another region.") from error
    if not lines:
        raise CaptureError("No text found. Drag a box closer to the words.")
    return "\n".join(lines)
