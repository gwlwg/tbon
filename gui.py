#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A small desktop GUI for tbon (dark mode).

Type tbon notation in the text box and press Play to hear the MIDI that
tbon generates. Playback uses the operating system's General MIDI
synthesizer through pygame.mixer (on Windows that is the built-in GS
Wavetable synth, so no soundfont is required).

Run with:
    py gui.py

Dependencies:
    * tkinter  -- bundled with Python
    * pygame   -- `py -m pip install pygame`
                  (on Python 3.14+ install `pygame-ce` instead; it
                   imports under the same name `pygame`)
    * tbon's own dependencies (parsimonious, MIDIUtil)
"""
import os
import tempfile
import tkinter as tk
from tkinter import ttk, scrolledtext

import pygame

import tbon

DEFAULT_SOURCE = """\
/* Rhythm patterns on one note, written with numbers. */
K=C O=4 T=60
1111|*3
111-1-1-|*3
1-111-1-|*3
1-1-111-|*3

/* Happy Birthday in F major. The first line goes back to letters,
   relative octaves and the default tempo. */
N=abc O=rel T=120
K=F
z - cc | d c f  | e - cc | d c ^g | f - cc |
^c a f | e d ^bb | a f g  | f - - |

/* Absolute octave mode: O=4 is the octave starting at Middle C.
   Each letter stays in that register; only the top c needs ^. */
K=C O=4 c d e f g a b ^c |

/* Repeats: *2 right after a barline plays that bar twice in all.
   You can also write it as a superscript: |² */
c e g e |*2 d f a f |² c - - - |
"""

## Dark colour palette.
BG = "#1e1e1e"        # window background
PANEL = "#252526"     # editor / status background
FG = "#d4d4d4"        # normal text
MUTED = "#9aa0a6"     # secondary text
ACCENT = "#0e639c"    # buttons
ACCENT_HI = "#1177bb"  # button hover/active
SELECT = "#264f78"    # text selection
ERROR_FG = "#ff6b6b"  # error messages
CURSOR = "#d4d4d4"    # text caret


def generate_midi(source, path, metronome=False):
    """Evaluate tbon *source* and write a MIDI file to *path*.

    If *metronome* is true, add a track that clicks on every beat of part 1.
    Any error raised by tbon/parsimonious on invalid input propagates to
    the caller so it can be shown to the user.
    """
    ev = tbon.evaluate(source)
    tbon.make_midi(ev, path, quiet=True, metronome=2 if metronome else 0)
    return path


class TbonGui:
    """The main application window."""

    def __init__(self, root):
        self.root = root
        root.title("tbon player")
        root.geometry("680x500")
        root.minsize(420, 300)
        root.configure(bg=BG)

        ## A single temp file is reused for every playback.
        self._tmpdir = tempfile.mkdtemp(prefix="tbon_gui_")
        self._midi_path = os.path.join(self._tmpdir, "play.mid")

        self._audio_ok = self._init_audio()

        self._apply_dark_theme()
        self._build_controls()
        self._build_editor()
        self._build_statusbar()

        if self._audio_ok:
            self._set_status("Ready. Type tbon notation and press Play (F5).")
        else:
            self._set_status(
                "Audio unavailable: could not initialise the MIDI mixer.",
                error=True)

        ## F5 starts playback and Esc stops it, from anywhere in the window
        ## (neither conflicts with typing in the editor, unlike the spacebar).
        root.bind("<F5>", self.on_play)
        root.bind("<Escape>", self.on_stop)

        root.protocol("WM_DELETE_WINDOW", self._on_close)

    ## ---- setup helpers -------------------------------------------------

    def _init_audio(self):
        try:
            pygame.mixer.init()
            return True
        except pygame.error:
            return False

    def _apply_dark_theme(self):
        """Style the ttk widgets for dark mode."""
        style = ttk.Style(self.root)
        ## 'clam' honours background/foreground colour settings, unlike
        ## the native Windows theme.
        try:
            style.theme_use("clam")
        except tk.TclError:  # pragma: no cover - theme should exist
            pass
        style.configure(".", background=BG, foreground=FG,
                        fieldbackground=PANEL, bordercolor=BG,
                        focuscolor=ACCENT)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG)
        style.configure("Status.TLabel", background=PANEL, foreground=MUTED)
        style.configure("TCheckbutton", background=BG, foreground=FG,
                        indicatorbackground=PANEL, indicatorforeground=FG)
        style.map("TCheckbutton",
                  background=[("active", BG)],
                  foreground=[("active", FG)],
                  indicatorbackground=[("selected", ACCENT)])
        style.configure("TButton", background=ACCENT, foreground="#ffffff",
                        borderwidth=0, focusthickness=0, padding=(12, 4))
        style.map("TButton",
                  background=[("active", ACCENT_HI), ("pressed", ACCENT_HI)],
                  foreground=[("disabled", MUTED)])

    def _build_controls(self):
        bar = ttk.Frame(self.root, padding=8)
        bar.pack(fill="x")

        ttk.Button(bar, text="▶ Play (F5)", command=self.on_play).pack(
            side="left", padx=(0, 4))
        ttk.Button(bar, text="■ Stop (Esc)", command=self.on_stop).pack(
            side="left")

        ## Takes effect the next time Play is pressed.
        self.metronome = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Metronome", variable=self.metronome).pack(
            side="left", padx=(16, 0))

    def _build_editor(self):
        self.editor = scrolledtext.ScrolledText(
            self.root, font=("Consolas", 12), wrap="word", undo=True,
            background=PANEL, foreground=FG, insertbackground=CURSOR,
            selectbackground=SELECT, selectforeground=FG,
            borderwidth=0, highlightthickness=0, padx=6, pady=6)
        self.editor.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.editor.insert("1.0", DEFAULT_SOURCE)

    def _build_statusbar(self):
        self.status = tk.StringVar()
        self.status_label = ttk.Label(
            self.root, textvariable=self.status, anchor="w",
            style="Status.TLabel", padding=4)
        self.status_label.pack(fill="x", side="bottom")

    def _set_status(self, text, error=False):
        self.status.set(text)
        self.status_label.configure(foreground=ERROR_FG if error else MUTED)

    ## ---- actions -------------------------------------------------------

    def on_play(self, event=None):
        source = self.editor.get("1.0", "end")

        ## Stop and release the previous file before overwriting it, or
        ## Windows keeps it locked.
        if self._audio_ok:
            pygame.mixer.music.stop()
            try:
                pygame.mixer.music.unload()
            except Exception:  # pragma: no cover - older pygame
                pass

        try:
            generate_midi(source, self._midi_path,
                          metronome=self.metronome.get())
        except Exception as exc:  # parse / evaluation error
            self._set_status("Error: {}".format(exc), error=True)
            return

        if not self._audio_ok:
            self._set_status(
                "MIDI written, but audio is unavailable on this system.",
                error=True)
            return

        try:
            pygame.mixer.music.load(self._midi_path)
            pygame.mixer.music.play()
            self._set_status("Playing…")
        except pygame.error as exc:
            self._set_status("Playback error: {}".format(exc), error=True)

    def on_stop(self, event=None):
        if self._audio_ok:
            pygame.mixer.music.stop()
            self._set_status("Stopped.")

    def _on_close(self):
        if self._audio_ok:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except pygame.error:
                pass
        self.root.destroy()


def main():
    root = tk.Tk()
    TbonGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
