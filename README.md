# Trio Translate

Highlight a word or sentence and press **Super+Shift+T**. On this keyboard Super is the Windows key. Trio opens a floating window on niri and automatically translates the current Wayland selection into the other two languages.

If your application does not share highlighted text, copy it with **Ctrl+C**, open Trio and press **Ctrl+V**, then **Enter**. You can also open **Trio Translate** from the application launcher or run `trio-translate` for an empty editor. Only the shortcut and `trio-translate --selection` read the selection automatically. Trio never automatically substitutes the regular clipboard.

![Japanese text from a screen capture, with pronunciation buttons for the input and both translations](preview.png)

## Capture text from the screen

Press **Super+Shift+S** anywhere in niri or click the camera inside Trio. Drag a box around a line or short paragraph and release. Trio reads the region locally, then immediately translates the recognized text. To fix a recognition error, edit the top box and press **Enter**. **Esc** cancels the region picker and restores the previous window if it was open.

For the best results, include whole characters and exclude unrelated icons. If the source language is ambiguous, use **Alt+L**. The same feature is available from the terminal with `trio-translate --screen`.

## Listen and repeat

Click a speaker or press **F1** for the input, **F2** for the first result, or **F3** for the second. To hear one word, highlight it inside that text first. The speaker changes to a stop button while audio loads and plays. Press the same key or button again to stop. Starting another voice stops the previous one.

Trio uses online voices for US English, Japanese and Mandarin. It keeps the most recent clip for each row in memory so you can replay it quickly. Editing, starting a new translation or closing Trio clears the clips.

## Reverse practice

Start with an English sentence. **Alt+1** translates the Japanese answer back into English and Chinese. **Alt+2** translates the Chinese answer back into English and Japanese. English always appears first when the input is Chinese or Japanese.

With text that contains only shared Han characters, the two languages can be hard to distinguish. Press **Alt+L**, then choose Japanese or Chinese with the arrow keys and Enter. For example, try Japanese 手紙 (letter) and Chinese 手纸 (toilet paper). Machine translations and readings are study aids and can be inaccurate for names, short fragments and words with several pronunciations.

| Shortcut | Action |
| --- | --- |
| Super+Shift+T | Translate the current selection, or open the editor |
| Super+Shift+S | Drag over text on the screen to recognize and translate it |
| F1 / F2 / F3 | Play or stop the input, first result or second result |
| Enter | Translate the text in the editor |
| Shift+Enter | Insert a new line |
| Ctrl+1 or Ctrl+2 | Copy the first or second translation |
| Alt+1 or Alt+2 | Use the first or second result as the next input |
| Alt+L | Choose the input language. Choosing it with text in the editor starts a translation |
| Ctrl+L | Clear and return to automatic detection |
| Esc | Cancel screen selection or dismiss the menu or window |

## Services and privacy

Both global shortcuts send text to the translation service immediately. Avoid private or sensitive text. Screen images stay in memory on this computer. Trio uses [RapidOCR](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/) locally and sends only the recognized text for translation. Capturing a region leaves your regular clipboard unchanged.

Pronunciation uses Microsoft Edge online voices through [edge-tts](https://github.com/rany2/edge-tts). Only pressing a speaker or its function key sends text for speech. The request contains that row's selected words, or its full text if nothing in that row is selected. The provider setting below controls translation only.

Trio does not save a translation history. A hidden process can stay alive after copying so that Wayland can serve the copied text to another app. The dictionary lookups for Japanese kana and supplemental pronunciation are local.

The window displays the service used. The default setting uses a keyless Google Translate web endpoint, which can change or limit requests. If Google responds with HTTP 403 or 429, Trio sends the phrase to MyMemory and uses that service for 30 minutes. Only a timestamp is cached. Two translations usually mean two requests.

MyMemory's [API specifications](https://mymemory.translated.net/doc/spec.php) limit a query to 500 UTF-8 bytes. Keep fallback input to a short paragraph. The [anonymous quota](https://mymemory.translated.net/doc/usagelimits.php) is 5,000 characters per day. Read the [MyMemory data policy](https://mymemory.translated.net/terms-and-conditions) before sending personal content. The normal Google path accepts up to 4,500 characters in this app.

Edit `~/.config/trio-translate/settings.toml` to change services. Settings are read on each translation.

- `provider = "auto"` enables the fallback.
- `provider = "google"` restricts requests to Google.
- `provider = "mymemory"` restricts requests to MyMemory.
- `proxy = "http://127.0.0.1:10808"` uses this computer's local HTTP proxy when niri has no HTTPS proxy variable. Keep that proxy running. If the network changes, use `proxy = ""` for a direct connection. A shell's HTTPS_PROXY takes priority.

## Files and maintenance

The project runs from `~/项目/trio-translate`. Keep the folder in place while the launcher is installed. It uses Arch's Python 3, GTK 4, PyGObject, OpenCC, Noto CJK fonts and FFmpeg's `ffplay`. The reading dictionaries and recognition models live in the project's virtual environment. The installer uses `slurp` and `grim` from PATH if available. Otherwise, it downloads and verifies the Arch packages and extracts the two commands into `.tools/`. No root access or system Python package changes are required.

Run the offline tests from the project folder with `.venv/bin/python -m unittest discover -s tests`.

To rebuild the virtual environment after a system Python upgrade, run these commands from this folder.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
python3 install.py
```

To remove both shortcuts, the window rule, desktop entry and command, run `python3 install.py --uninstall` from this folder. The installer validates edits with `niri validate` and saves an original configuration in `~/.local/state/trio-translate/`. Uninstall leaves source files, the virtual environment, local tools, settings and backups in place.
