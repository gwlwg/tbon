"""Tests for choosing letters or numbers: inference and the N= directive."""
import glob
import os
import pytest
from parsimonious.exceptions import ParseError
import tbon

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = sorted(glob.glob(os.path.join(HERE, 'examples', '*.tb[an]')))


def _result(src, numeric=None):
    """Everything the evaluator produces that ends up in the MIDI file."""
    ev = tbon.evaluate(src, numeric)
    return ev.output, ev.meta_output, ev.metronome_output, ev.beat_map


def _pitches(src):
    """One list of non-rest MIDI pitches per part."""
    return [[n[0] for n in part if n[0] is not None]
            for part in tbon.evaluate(src).output]


@pytest.mark.parametrize('path', EXAMPLES, ids=os.path.basename)
def test_inference_agrees_with_extension_on_every_example(path):
    with open(path, encoding='utf-8') as infile:
        src = infile.read()
    assert _result(src) == _result(src, numeric=path.endswith('.tbn'))


def test_inferred_from_first_pitch_not_from_directives():
    assert _pitches('T=120 O=4 V=0.5 z - | K=G c g |') == [[60, 67]]
    assert _pitches('/* abc */ K=G O=4 z - | 1 5 |') == [[67, 74]]


def test_directive_agrees_with_inference():
    assert _result('N=abc K=F c d e |') == _result('K=F c d e |')
    assert _result('N=num K=F 1 2 3 |') == _result('K=F 1 2 3 |')


def test_switch_within_a_part():
    assert (_pitches('K=G O=4 N=abc g b | N=num 1 3 | N=abc g |')
            == [[67, 71, 67, 71, 67]])


def test_switch_applies_after_an_inferred_notation():
    assert _pitches('O=4 c | N=num 1 |') == [[60, 60]]


def test_switch_inside_a_repeated_bar():
    assert _pitches('O=4 N=abc c N=num 2 |*2') == [[60, 62, 60, 62]]


def test_switch_in_relative_mode_does_not_fail():
    # The octave is unspecified, so check the pitch class only.
    assert [p % 12 for p in _pitches('c g | N=num 1 3 |')[0]] == [0, 7, 0, 4]


@pytest.mark.parametrize('src', [
    'P=1 N=abc O=4 c e | P=2 N=num O=3 1 3 |',
    'P=1 O=4 c e | P=2 O=3 1 3 |',
])
def test_each_part_has_its_own_notation(src):
    assert _pitches(src) == [[60, 64], [48, 52]]


def test_directive_overrides_the_numeric_argument():
    assert _result('N=num 1 3 |', numeric=False) == _result('1 3 |')


@pytest.mark.parametrize('src', [
    'c 1 |', '1 c |', 'c | 1 |', 'N=num c |', 'N=abc 1 |', 'O=4 (c3) |',
])
def test_mixing_without_a_directive_is_an_error(src):
    with pytest.raises(ValueError, match='Invalid pitch character'):
        tbon.evaluate(src)


def test_unknown_notation_is_rejected():
    with pytest.raises(ParseError):
        tbon.evaluate('N=int 0 4 7 |')
