"""
To be run with pytest. Exercises tbon.make_midi, the MIDI-writing path,
which the parser tests (test_parser.py, test_poly.py) do not cover.
"""
import tbon
#pylint: disable=missing-docstring, invalid-name


def _build(source, tmp_path, numeric=False):
    """Evaluate source and write all three MIDI variants tbon.py produces.

    Returns the (music, metronome_only, with_metronome) output paths.
    """
    ev = tbon.evaluate(source, numeric=numeric)
    out = tmp_path / "out.mid"
    metro = tmp_path / "out_metronome_only.mid"
    both = tmp_path / "out_with_metronome.mid"
    tbon.make_midi(ev, str(out), quiet=True, metronome=0)
    tbon.make_midi(ev, str(metro), quiet=True, metronome=1)
    tbon.make_midi(ev, str(both), quiet=True, metronome=2)
    return out, metro, both


def _assert_valid_midi(path):
    assert path.exists()
    data = path.read_bytes()
    ## Every standard MIDI file begins with the "MThd" header chunk.
    assert data[:4] == b'MThd'


def test_make_midi_single_part(tmp_path):
    for path in _build('c d e f | g a g - |', tmp_path):
        _assert_valid_midi(path)


def test_make_midi_multipart_with_instruments(tmp_path):
    """Regression test for the instrument directive on a multi-part score.

    The I= handler in make_midi used to add 1 to an already-0-based track
    index, so writing a two-part score with instruments (as in
    examples/duet.tba) raised IndexError before any file was produced.
    All three metronome variants must now write valid MIDI files.
    """
    source = ('P=1 C=1 I=74 c d e f | g a g - |\n'
              'P=2 C=2 I=25 a g f e | d - b c |\n')
    for path in _build(source, tmp_path):
        _assert_valid_midi(path)
