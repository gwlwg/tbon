#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Description: Command line executable.
Author: Mike Ellis
Copyright 2017 Ellis & Grant, Inc.
"""
#pylint: disable=too-many-branches
import os
import sys
import glob
import argparse
from midiutil import MIDIFile, SHARPS, FLATS, MAJOR, MINOR
from parser import MidiEvaluator

## Beats of trailing silence added after the last note so players that stop
## at end-of-track (e.g. SDL_mixer / pygame) do not clip the final note.
END_PAD_BEATS = 1.0
def evaluate(source, numeric=None):
    """
    Run the MidiEvaluator and return the output.

    By default the notation (letters or numbers) is inferred from the source.
    Pass numeric=True or False to require one unless the source has N=.
    """
    if numeric is None:
        pitches = None
    elif numeric:
        pitches = tuple('1234567')
    else:
        pitches = tuple('cdefgab')

    tbon = MidiEvaluator(pitch_order=pitches)
    tbon.eval(source, verbosity=0)
    return tbon

def make_midi(tbon, outfile,
              firstbar=0,
              quiet=False,
              metronome=0):
    """
    Parse and evaluate the source string. Write the output
    to the specified outfile name.

    kwargs:
      transpose -- Number of semitones to transpose the output.
                   May be positive or negative.
      volume -- MIDI track volume
      track  -- Midi file track number
      channel -- MIDI channel number
      octave  -- Initial MIDI octave number (0 - 10)
      numeric -- tbon notation can be either named pitches (cdefgab) or
                 numbers (1234567) with 1 corresponding to 'c'.
    """

    parts = tbon.output
    numparts = len(parts)
    print("Found {} parts".format(numparts))
    metronotes = tbon.metronome_output
    if metronome == 0:
        numTracks = numparts
    elif metronome == 1:
        numTracks = 1
    else:
        numTracks = 1 + numparts
    meta = tbon.meta_output
    beat_map = tbon.beat_map
    MyMIDI = MIDIFile(numTracks, adjust_origin=True,
                      removeDuplicates=False, deinterleave=False)
    #MyMIDI.addTempo(track, 0, tempo)
    trk0 = 0
    for m in meta:
        if m[0] == 'T':
            MyMIDI.addTempo(trk0, m[1], m[2])
        elif m[0] == 'K' and metronome != 1:
            time = m[1]
            sf, mi = m[2]
            track = m[3]
            mode = MINOR if mi == 1 else MAJOR
            accidentals = abs(sf)
            acc_type = SHARPS if sf > 0 else FLATS
            #print("Inserting key signature at time {}".format(time))
            #print(accidentals, acc_type, mode)
            MyMIDI.addKeySignature(track, time, accidentals, acc_type, mode)
        elif m[0] == 'M':
            ## Time signature
            time = m[1]
            numerator = m[2]
            denominator = m[3]
            track = m[4]
            ## midi denominator specified a power of 2
            midi_denom = {2:1, 4:2, 8:3, 16:4}[denominator]
            ## We want to make the midi metronome match beat duration.
            ## This requires recognizing compound meters
            ## See http://midiutil.readthedocs.io/en/1.1.3/class.html
            ## for discussion of arguments to addTimeSignature()
            ## including clocks_per_tick.
            if denominator == 16 and (numerator % 3 == 0):
                metro_clocks = 18
            elif denominator == 16:
                metro_clocks = 6
            elif denominator == 8 and (numerator % 3 == 0):
                metro_clocks = 36
            elif denominator == 8:
                metro_clocks = 12
            elif denominator == 4:
                metro_clocks = 24
            elif denominator == 2:
                metro_clocks = 48
            MyMIDI.addTimeSignature(track, time,
                                    numerator,
                                    denominator=midi_denom,
                                    clocks_per_tick=metro_clocks)
        elif m[0] == 'I' and metronome != 1:
            ## Instrument change
            time = m[1]
            instrument = m[2] - 1 ## convert to 0 index
            track = m[3]
            chan = m[4] - 1
            MyMIDI.addProgramChange(track, chan, time, instrument)

    def add_notes(source, trk):
        """ Add all notes in source to trk on chan. """
        for pitch, start, stop, velocity, chan in source:
            if pitch is not None:
                MyMIDI.addNote(trk, chan-1,
                               pitch, start,
                               stop - start,
                               int(velocity * 127))
    if metronome == 0:
        for track, notes in enumerate(parts):
            add_notes(notes, track)
    elif metronome == 1:
        ## Metronome output only.
        add_notes(metronotes, trk0)
    else:
        ## Both
        for track, notes in enumerate(parts):
            add_notes(notes, track)
        metrotrack = numparts ## because 0-indexing
        add_notes(metronotes, metrotrack)

    ## Pad the end of the file so players that halt at end-of-track (notably
    ## SDL_mixer / pygame) do not clip the final note. MIDIUtil places the
    ## end-of-track marker at the last event, which otherwise coincides with
    ## the final note-off. SDL_mixer measures the song by note events and
    ## ignores meta events, so we add a *silent* note (velocity 0, which MIDI
    ## treats as a note-off and produces no sound) starting at the last note
    ## and lasting END_PAD_BEATS. This advances the sequencer past the final
    ## audible note without adding any audible content.
    end_time = 0.0
    for _notes in list(parts) + [metronotes]:
        for _pitch, _start, _stop, _vel, _chan in _notes:
            if _stop > end_time:
                end_time = _stop
    if end_time > 0:
        MyMIDI.addNote(trk0, 0, 0, end_time, END_PAD_BEATS, 0)

    with open(outfile, "wb") as output_file:
        MyMIDI.writeFile(output_file)

    if not quiet:
        for partnum, pmap in beat_map.items():
            print_beat_map(partnum, pmap, first_bar_number=firstbar)

def print_beat_map(partnum, beat_map, first_bar_number=0):
    """
    Output the beat map in a nice readable display with
    beat counts for 10 bars displayed on each line.
       0: 4 4 4 4 4 4 3 3 4 4
      10: 4 4 ...
    """
    bar_number = 10 * (first_bar_number // 10)
    pad = ' ' * 4
    padcount = first_bar_number % 10
    linelist = []
    endmap = False
    remapped = [pad  for _ in range(padcount)] + list(beat_map)
    linecount = 0
    print("Part {} Beat Map: Number of beats in each bar".format(partnum))
    while True:
        label = "{:4d}:".format(bar_number)
        linelist.append(label)
        for i in range(10):
            try:
                nbeats = remapped[10*linecount + i]
                if nbeats == pad:
                    nbstr = nbeats
                else:
                    nbstr = "{:4d}".format(nbeats)
                linelist.append(nbstr)
            except IndexError:
                endmap = True
                linelist.append(pad)
        print(' '.join(linelist))
        linelist = []
        linecount += 1
        bar_number += 10
        if endmap:
            break

if __name__ == '__main__':
    ## Force UTF-8 on stdout/stderr so progress output containing music
    ## symbols (flats, sharps, naturals) prints correctly on Windows consoles
    ## and when stdout is redirected to a file (which otherwise defaults to
    ## cp1252 and raises UnicodeEncodeError on characters like U+266D).
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass

    _parser = argparse.ArgumentParser()
    _parser.add_argument('-b', '--firstbar', type=int, default=0,
                         help="The measure number of the first measure."
                         " (Used to align beat map output)")
    _parser.add_argument('-q', '--quiet', action='store_true',
                         help="Don't print the input file and "
                         "bar map to stdout.")
    _parser.add_argument('-v', '--verbose', action='store_true',
                         help="dump the MidiEvaluator output to stdout")
    _parser.add_argument("filename", nargs='+',
                         help="one or more files of tbon notation")
    _args = _parser.parse_args()
    ## Expand any wildcard patterns ourselves so the same command works
    ## on shells that don't expand globs (Windows cmd.exe and PowerShell).
    ## On shells that do expand (bash), the arguments are already real
    ## paths with no magic characters, so this is a no-op for them.
    _files = []
    for _pat in _args.filename:
        if glob.has_magic(_pat):
            _matches = sorted(glob.glob(_pat))
            if not _matches:
                raise SystemExit("No files match pattern: {}".format(_pat))
            _files.extend(_matches)
        else:
            _files.append(_pat)
    for f in _files:
        _name, _ext = os.path.splitext(f)
        if _ext.lower() not in (".tba", ".tbn"):
            raise Exception("File extension must be .tba or .tbn")

        _outfile = _name + ".mid"
        _metro_outfile = _name + "_metronome_only.mid"
        _both_outfile = _name + "_with_metronome.mid"

        print("Processing {}".format(f))
        with open(f, encoding='utf-8') as infile:
            _source = infile.read()
        if not _args.quiet:
            print(_source)
        _tbon = evaluate(_source)
        if _args.verbose:
            print(_tbon.output)

        make_midi(_tbon, _outfile,
                  firstbar=_args.firstbar,
                  quiet=_args.quiet,
                  metronome=0)
        print("Created {}".format(_outfile))
        make_midi(_tbon, _metro_outfile,
                  firstbar=_args.firstbar,
                  quiet=True,
                  metronome=1)
        print("Created {}".format(_metro_outfile))
        make_midi(_tbon, _both_outfile,
                  firstbar=_args.firstbar,
                  quiet=True,
                  metronome=2)
        print("Created {}".format(_both_outfile))
