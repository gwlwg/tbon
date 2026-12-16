"""Tests for the absolute octave mode selected with the O= directive.

See doc/octave-mode-spec.md. Relative mode is the default and unchanged; these
tests cover the new absolute behaviour and that it does not leak into relative.
"""
import pytest
import keysigs
from parser import MidiEvaluator


def _pitches(src, numeric=False):
    """Evaluate `src` and return non-rest MIDI pitches.

    For a single part, returns a flat list in output order (which preserves
    chord-tone order). For multiple parts, returns a list of per-part lists.
    """
    order = tuple('1234567') if numeric else tuple('cdefgab')
    ev = MidiEvaluator(pitch_order=order)
    ev.eval(src + ' |', verbosity=0)
    parts = [[n[0] for n in part if n[0] is not None] for part in ev.output]
    return parts[0] if len(parts) == 1 else parts


def test_default_is_relative():
    # No O= directive: the classic relative behaviour (g drops a 4th below c).
    assert _pitches('c g') == [60, 55]


def test_absolute_fifth_up():
    # O=4 places g in the middle-C register, above c.
    assert _pitches('O=4 c g') == [60, 67]


def test_scientific_numbering_user_4_is_middle_c():
    assert _pitches('O=4 c') == [60]


def test_register_set_is_absolute_not_a_shift():
    assert _pitches('O=4 c | O=5 c | O=3 c') == [60, 72, 48]


def test_symbols_do_not_carry_in_absolute():
    # The ^ applies only to d; the following bare d falls back to the register.
    assert _pitches('O=4 c ^d d') == [60, 74, 62]


def test_absolute_full_scale_needs_one_symbol_at_the_octave():
    assert _pitches('O=4 c d e f g a b ^c') == [60, 62, 64, 65, 67, 69, 71, 72]


def test_persistent_register_change_equivalent_to_single_symbol_here():
    # O=5 on the last c is equivalent to ^c only because nothing follows it.
    assert _pitches('O=4 c d e f g a b O=5 c') == \
        [60, 62, 64, 65, 67, 69, 71, 72]


def test_absolute_chord_is_literal():
    # Each tone sits in the register; no auto-stacking.
    assert _pitches('O=4 (gce)') == [67, 60, 64]


def test_relative_chord_differs_from_absolute():
    assert _pitches('(gce)') == [55, 60, 64]


def test_numeric_degrees_in_absolute():
    assert _pitches('K=C O=4 1 5', numeric=True) == [60, 67]
    assert _pitches('K=F O=4 1', numeric=True) == [65]


def test_mode_switch_back_to_relative_resumes_from_last_note():
    # After O=5 c (72), O=rel makes d relative to the real last note.
    assert _pitches('O=5 c O=rel d') == [72, 74]


def test_octave_mode_is_per_part():
    # O=4 in part 1 must not affect part 2 (which stays relative).
    assert _pitches('P=1 O=4 g | P=2 g') == [[67], [55]]


@pytest.mark.parametrize('key', sorted(keysigs.KEYOFFSETS))
def test_numeric_tonic_matches_its_letter_in_every_key(key):
    prefix = 'K={} O=4 '.format(key)
    assert (_pitches(prefix + '1', numeric=True)
            == _pitches(prefix + key[0].lower()))


def test_numeric_degrees_ascend_from_the_tonic():
    assert (_pitches('K=G O=4 1 2 3 4 5 6 7 ^1', numeric=True)
            == [67, 69, 71, 72, 74, 76, 78, 79])


def test_numeric_relative_resumes_from_the_sounding_note():
    assert _pitches('K=G O=4 1 O=rel 2 7', numeric=True) == [67, 69, 66]


def test_numeric_relative_mode_is_unchanged():
    assert _pitches('K=G 1 3 5', numeric=True) == [55, 59, 62]
