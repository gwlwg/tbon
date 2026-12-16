"""Tests for repeating a bar with |*n (or a superscript count, e.g. |²).

Only absolute octave mode is covered: in relative mode the octave of the
repetitions is deliberately unspecified.
"""
import pytest
from parsimonious.exceptions import ParseError
from parser import MidiEvaluator


def _result(src, numeric=False):
    """Everything the evaluator produces that ends up in the MIDI file."""
    order = tuple('1234567') if numeric else tuple('cdefgab')
    ev = MidiEvaluator(pitch_order=order)
    ev.eval(src, verbosity=0)
    return ev.output, ev.meta_output, ev.metronome_output, ev.beat_map


@pytest.mark.parametrize('short, expanded', [
    ('O=4 c e g |*2', 'O=4 c e g | O=4 c e g |'),
    ('O=4 a b c|*2', 'O=4 a b c| O=4 a b c|'),
    ('O=4 c |*1 d |', 'O=4 c | d |'),
    ('O=4 c | d |*3 e |', 'O=4 c | d | d | d | e |'),
    ('O=4 c | d |*12 e |', 'O=4 c |' + ' d |' * 12 + ' e |'),
    ('O=4 c | d :*2 e :', 'O=4 c : d : d : e :'),
    ('O=4 c | d |*2/* twice */ e |', 'O=4 c | d | d | e |'),
    # Accidentals end with each repetition, as at any barline.
    ('O=4 c | c #c c |*2 c |', 'O=4 c | c #c c | c #c c | c |'),
    # Chords, sub-beats and a hold that ties across the repetitions.
    ('O=4 c | -(ce) g^c |*2 d |', 'O=4 c | -(ce) g^c | -(ce) g^c | d |'),
    # Meter change around a repeated bar.
    ('O=4 c d | B=4. cde fga |*2 B=4 c |',
     'O=4 c d | B=4. cde fga | B=4. cde fga | B=4 c |'),
    # Each part repeats independently.
    ('P=1 O=4 c d |*2 P=2 O=3 c d | e f |',
     'P=1 O=4 c d | O=4 c d | P=2 O=3 c d | e f |'),
])
def test_repeat_equals_writing_the_bar_out(short, expanded):
    assert _result(short) == _result(expanded)


@pytest.mark.parametrize('plain, sup', [('*2', '²'), ('*3', '³'), ('*10', '¹⁰')])
def test_superscript_is_the_same_as_star(plain, sup):
    src = 'O=4 c | d e |{} f |'
    assert _result(src.format(sup)) == _result(src.format(plain))


def test_numeric_notation():
    assert (_result('O=4 1 | 2 3 |*2 3 |', numeric=True)
            == _result('O=4 1 | 2 3 | 2 3 | 3 |', numeric=True))


@pytest.mark.parametrize('src', [
    'c |*0 d |', 'c |* d |', 'c | *2 d |', 'c |*2d |', 'c |²d |', 'c |*2.5 d |',
])
def test_malformed_counts_are_rejected(src):
    with pytest.raises(ParseError):
        _result(src)
