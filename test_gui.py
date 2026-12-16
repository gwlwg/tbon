"""
To be run with pytest.

Headless tests for the GUI's non-UI logic: tbon source -> MIDI file.
These do NOT open a window or initialise audio, so they are safe to run
anywhere. The test is skipped if pygame (imported by gui) is absent.
"""
import pytest

pytest.importorskip("pygame")  # gui imports pygame at module load
import gui  # noqa: E402
#pylint: disable=missing-docstring


def test_generate_midi_letters(tmp_path):
    out = str(tmp_path / "a.mid")
    gui.generate_midi('K=F z - cc | d c f |', path=out)
    with open(out, "rb") as handle:
        assert handle.read(4) == b"MThd"


def test_generate_midi_numbers(tmp_path):
    out = str(tmp_path / "n.mid")
    gui.generate_midi('K=C 12 34 5 - |', path=out)
    with open(out, "rb") as handle:
        assert handle.read(4) == b"MThd"


def test_generate_midi_invalid_raises(tmp_path):
    out = str(tmp_path / "bad.mid")
    with pytest.raises(Exception):
        gui.generate_midi('not valid tbon @@@', path=out)


def test_default_source_is_valid(tmp_path):
    out = str(tmp_path / "default.mid")
    gui.generate_midi(gui.DEFAULT_SOURCE, path=out)
    with open(out, "rb") as handle:
        assert handle.read(4) == b"MThd"
