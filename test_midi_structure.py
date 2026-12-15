"""
To be run with pytest.

Structural verification of the generated MIDI files: each example is
compiled to MIDI and the bytes are read back with `mido` and checked
against (a) what the tbon evaluator intended and (b) the meters, keys
and instruments documented in the README.

This does NOT verify that the music *sounds* correct -- that needs a
MIDI player and human ears. It verifies that the MIDI writer faithfully
encodes the notes, timing, tempo, meter, key and program changes that
tbon computed.
"""
import os
import mido
import pytest
import tbon
#pylint: disable=missing-docstring, invalid-name

EXAMPLES = os.path.join(os.path.dirname(__file__), 'examples')


def _evaluate_file(name):
    """Evaluate an example file, choosing numeric mode from its extension."""
    path = os.path.join(EXAMPLES, name)
    numeric = os.path.splitext(name)[1].lower() == '.tbn'
    with open(path, encoding='utf-8') as handle:
        source = handle.read()
    return tbon.evaluate(source, numeric=numeric)


def _build(name, tmp_path):
    """Compile an example file to a MIDI file and read it back with mido."""
    ev = _evaluate_file(name)
    out = str(tmp_path / (os.path.splitext(name)[0] + '.mid'))
    tbon.make_midi(ev, out, quiet=True, metronome=0)
    return ev, mido.MidiFile(out)


def _midi_onsets(mf):
    """Multiset of (start_beat, pitch, channel) for every note_on in the file.

    Start is in quarter-note beats (tbon's time base). Robust to how
    simultaneous/overlapping notes are paired because it only looks at
    onsets, not durations.
    """
    onsets = []
    tpb = mf.ticks_per_beat
    for track in mf.tracks:
        abs_ticks = 0
        for msg in track:
            abs_ticks += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                onsets.append((round(abs_ticks / tpb, 4), msg.note, msg.channel))
    return sorted(onsets)


def _evaluator_onsets(ev):
    """The same multiset computed directly from the evaluator output.

    Evaluator notes are (pitch, start, stop, velocity, channel); rests
    have pitch None. MIDI channels are 0-based, tbon channels 1-based.
    """
    onsets = []
    for part in ev.output:
        for pitch, start, _stop, _vel, chan in part:
            if pitch is not None:
                onsets.append((round(float(start), 4), pitch, chan - 1))
    return sorted(onsets)


def _time_signatures(mf):
    """(numerator, denominator) pairs in time order."""
    sigs = []
    for track in mf.tracks:
        abs_ticks = 0
        for msg in track:
            abs_ticks += msg.time
            if msg.type == 'time_signature':
                sigs.append((abs_ticks, msg.numerator, msg.denominator))
    return [(n, d) for _t, n, d in sorted(sigs)]


def _program_changes(mf):
    """Set of (channel, program) across all tracks."""
    progs = set()
    for track in mf.tracks:
        for msg in track:
            if msg.type == 'program_change':
                progs.add((msg.channel, msg.program))
    return progs


def _meta_values(mf, kind):
    out = []
    for track in mf.tracks:
        for msg in track:
            if msg.type == kind:
                out.append(msg)
    return out


# --- every note the evaluator produced must appear in the MIDI file ---

ALL_EXAMPLES = sorted(f for f in os.listdir(EXAMPLES)
                      if f.lower().endswith(('.tba', '.tbn')))


@pytest.mark.parametrize('name', ALL_EXAMPLES)
def test_note_onsets_roundtrip(name, tmp_path):
    """Pitch, onset time and channel of every note survive the round trip."""
    ev, mf = _build(name, tmp_path)
    assert _midi_onsets(mf) == _evaluator_onsets(ev)


# --- durations too, for a simple monophonic example (no overlaps) ---

def test_happy_note_durations(tmp_path):
    _ev, mf = _build('happy.tbn', tmp_path)
    tpb = mf.ticks_per_beat
    # Reconstruct (pitch, start, dur) by pairing note_on/note_off in order.
    notes = []
    for track in mf.tracks:
        abs_ticks = 0
        pending = {}
        for msg in track:
            abs_ticks += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                pending.setdefault(msg.note, []).append(abs_ticks)
            elif msg.type == 'note_off' or (msg.type == 'note_on'
                                            and msg.velocity == 0):
                if not pending.get(msg.note):
                    continue  # e.g. the trailing silent end-pad note
                start = pending[msg.note].pop(0)
                notes.append((start / tpb, msg.note, (abs_ticks - start) / tpb))
    # After a 2-beat rest, beat 3 is "55": two eighth-notes. In K=F the
    # scale degree 5 is middle C (60), and the first pitch defaults near
    # middle C. So we expect C (60) at beats 2.0 and 2.5, each half a beat.
    notes.sort()
    assert notes[0] == pytest.approx((2.0, 60, 0.5))
    assert notes[1] == pytest.approx((2.5, 60, 0.5))


# --- meters match the README's documented expectations ---

def test_happy_is_three_four(tmp_path):
    _ev, mf = _build('happy.tbn', tmp_path)
    assert _time_signatures(mf) == [(3, 4)]


def test_meter_changes_sequence(tmp_path):
    """README documents this file as 4/4, 6/8, 2/4, 6/8, 2/4."""
    _ev, mf = _build('meter.tba', tmp_path)
    assert _time_signatures(mf) == [(4, 4), (6, 8), (2, 4), (6, 8), (2, 4)]


# --- instruments / program changes ---

def test_duet_program_changes(tmp_path):
    """duet.tba: flute (GM 74) on ch.1, nylon guitar (GM 25) on ch.2.

    MIDI program numbers and channels are 0-based, so GM 74 -> 73 on
    channel 0 and GM 25 -> 24 on channel 1.
    """
    _ev, mf = _build('duet.tba', tmp_path)
    assert _program_changes(mf) == {(0, 73), (1, 24)}


# --- key signature and tempo ---

def test_happy_key_signature(tmp_path):
    _ev, mf = _build('happy.tbn', tmp_path)
    keys = [m.key for m in _meta_values(mf, 'key_signature')]
    assert 'F' in keys


def test_happy_tempo(tmp_path):
    """T=120 -> 500000 microseconds per quarter note."""
    _ev, mf = _build('happy.tbn', tmp_path)
    tempos = [m.tempo for m in _meta_values(mf, 'set_tempo')]
    assert mido.bpm2tempo(120) in tempos


# --- final note must not be clipped: end-of-track is padded past it ---

def _last_audible_note_off_tick(mf):
    """Tick of the last note-off belonging to an *audible* (velocity > 0)
    note. The trailing silent end-pad note (velocity 0) is ignored."""
    last = 0
    for track in mf.tracks:
        abs_ticks = 0
        pending = {}
        for msg in track:
            abs_ticks += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                pending.setdefault(msg.note, []).append(abs_ticks)
            elif msg.type == 'note_off' or (msg.type == 'note_on'
                                            and msg.velocity == 0):
                if pending.get(msg.note):
                    pending[msg.note].pop(0)
                    last = max(last, abs_ticks)
    return last


def _end_of_track_tick(mf):
    end = 0
    for track in mf.tracks:
        abs_ticks = 0
        for msg in track:
            abs_ticks += msg.time
            if msg.type == 'end_of_track':
                end = max(end, abs_ticks)
    return end


@pytest.mark.parametrize('name', ALL_EXAMPLES)
def test_end_of_track_padded_past_last_note(name, tmp_path):
    """End-of-track must sit after the last *audible* note-off, so players
    that measure the song by note events and stop at the end (e.g. SDL_mixer
    / pygame) do not clip the final note."""
    _ev, mf = _build(name, tmp_path)
    assert _end_of_track_tick(mf) > _last_audible_note_off_tick(mf)
