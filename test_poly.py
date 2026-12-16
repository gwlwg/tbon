"""
To be run with pytest. Contains tests specific to multi-part polyphony.
"""
from parser import (MidiEvaluator, MidiPreEvaluator)
from pytest import approx
#pylint: disable=missing-docstring, invalid-name,
#pylint: disable=len-as-condition, singleton-comparison

def test_partswitch():
    ## Verify default behaviour with part one explicit
    src = 'P=1 (/cegc) |'
    pre_evaluate(src, [1.0])
    pre_evaluate(src, [(0.0,)], target='subbeat_starts')
    evaluate(src,
             [((48, 0, 1), (52, 0, 1), (55, 0, 1), (60, 0, 1)),],)
    src = 'P=1 (/cegc) | P=2 //ce |'
    pre_evaluate(src, [(1.0,), (0.5,)])
    pre_evaluate(src, [(0.0,), ((0.0, 0.5))], target='subbeat_starts')
    src = 'P=1 (/cegc) | P=2 //ce | P=1 (gbdf) | P=2 //gb |'
    pre_evaluate(src, [(1.0, 1.0), (0.5, 0.5)])
    #import pdb;pdb.set_trace()
    evaluate('P=1 c | P=2 //ce |',
             [((60, 0, 1.0),), ((36, 0, 0.5), (40, 0.5, 1.0))],)

def pre_evaluate(source, expected, target='subbeat_lengths'):
    m = MidiPreEvaluator()
    m.eval(source)
    assert len(m.partstates) > 0
    if target == 'subbeat_lengths':
        for i, t in enumerate(m.subbeat_lengths):
            assert t == approx(expected[i])
    elif target == 'subbeat_starts':
        for i, p in enumerate(m.partstates.values()):
            for t in p['subbeat_starts']:
                assert t == approx(expected[i])

def evaluate(source, expected,
             numeric=False, ignore_velocity=True):
    if numeric:
        pitch_order = tuple('1234567')
    else:
        pitch_order = tuple('cdefgab')

    m = MidiEvaluator(pitch_order=pitch_order,
                      ignore_velocity=ignore_velocity)
    m.eval(source)
    for i, part in enumerate(m.output):
        for j, note in enumerate(part):
            assert note == approx(expected[i][j])


def test_returning_to_an_earlier_part():
    """ Bars and directives belong to the part that was returned to """
    m = MidiEvaluator()
    m.eval('P=1 c d | P=2 d e | P=1 K=G T=90 I=5 e f g |', verbosity=0)
    assert m.beat_map == {1: (2, 3), 2: (2,)}
    assert ('M', 2.0, 3, 4, 0) in m.meta_output   # meter: part 1
    assert ('K', 2.0, (1, 0), 0) in m.meta_output # key: part 1
    assert ('I', 2.0, 5, 0, 1) in m.meta_output   # instrument: part 1
    assert ('T', 2.0, 90) in m.meta_output        # tempo is not ignored


def test_metronome_follows_part_1_only():
    """ Extra parts must not duplicate the clicks """
    one, two = MidiEvaluator(), MidiEvaluator()
    one.eval('P=1 c d | e f |', verbosity=0)
    two.eval('P=1 c d | P=2 c d | e f | P=1 e f |', verbosity=0)
    assert one.metronome_output == two.metronome_output
    assert len(one.metronome_output) == 4
