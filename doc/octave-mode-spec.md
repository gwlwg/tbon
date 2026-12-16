# Octave mode (`O=`) — mini-spec (DRAFT)

Status: **implemented** (commit on `master`; see `test_octave_mode.py`). All
open decisions (D1–D5) are resolved. Default behaviour is unchanged.

## 1. Motivation

tbon places pitches with the Lilypond *relative* convention: each note lands at
the smallest interval from its predecessor, and `^` / `/` nudge it by an octave.
This is compact for stepwise melodies but forces the writer to think in
intervals. Some users would rather think in a **fixed register** (MIDI-style:
"g means the g just above middle C"), where the previous note is irrelevant.

This spec adds an opt-in **absolute** octave mode, selected with a new `O=`
directive, alongside a register setting. It deliberately does **not** add the
"detached octave mark" idea (see §9, Non-goals).

## 2. Terminology

- **Internal octave** — the `octave` value in the pitch formula
  `midi = base[name] + alteration + 12 * octave`, with
  `base = {c:0, d:2, e:4, f:5, g:7, a:9, b:11}`. Internal octave `5` is the
  register that contains middle C (`c` = 60).
- **User octave** — the number the writer types in `O=<n>`, in **Scientific
  Pitch Notation**: middle C is C4, so the middle-C register is `O=4`. This is
  the only convention exposed to users. The relation is fixed:
  `internal = user + 1`. This conversion lives in **one** helper
  (`user_octave → internal`), used by the directive handler, tests, and error
  messages, so the off-by-one can never leak (D1, resolved).
- **Register `R`** — in absolute mode, the register every bare letter sits in.
  Absolute mode is only ever entered with an explicit register (`O=<n>`), so `R`
  always has a user-chosen value; it has no meaningful default.
- **Mark delta `m`** — for one pitch, the net of its attached octave marks:
  `(count of ^) - (count of /)`.

## 3. Modes

Two modes, per part, persistent until changed (like `K=`, `V=`):

| Mode | Selected by | Octave of a pitch |
|------|-------------|-------------------|
| `relative` (default) | nothing, or `O=rel` | `octave_prev + m + nearest(name_prev, name)` |
| `absolute` | `O=<n>` | `R + m` — predecessor ignored |

`nearest(a, b)` is the existing `octave_change`: −1/0/+1 to put `b` at the
smallest interval from `a`.

**Mode switching within one piece is rare** (mainly pasting from two sources
that use different modes), so no cleverness is spent on it. Both modes simply
keep `octave_prev ← octave_used` and `name_prev ← name` updated to the actual
last note. Consequences, which we accept:
- `absolute → relative` (`O=rel`): the first relative note resumes naturally
  from the last note's real octave — no special case, no jump.
- `relative → absolute`: you must give a register (`O=<n>`); there is no
  "absolute, stay where I am". Mildly verbose, acceptable for a rare case.

## 4. The `O=` directive

```
octavemode    = "O=" octavemodeval
octavemodeval = "rel" / ~r"[0-9]+"
```

- `O=rel` — select relative mode (the default). Use it only to return to
  relative after an `O=<n>`.
- `O=<n>` — select absolute mode **and** set `R` to user octave `n` (Scientific
  Pitch Notation, so `O=4` is the middle-C register). This is the *only* way to
  enter absolute mode; there is no bare `O=abs`.

Like every other tbon directive it may appear anywhere a meta may, applies from
that point forward within its part, and is independent per `P=` part.

## 5. Worked examples

Target sequences assume key C.

```
# relative (default) — one mark carries the whole run up
c ^dd e f          -> 60 74 74 76 77

# absolute — each raised note needs its own mark (no carry)
O=4 c ^d^d ^e ^f   -> 60 74 74 76 77

# absolute with register set — no marks needed inside the run
O=5 dd e f         -> 74 74 76 77

# marks do NOT persist in absolute mode
O=4 c ^d d         -> 60 74 62           # second d falls back to R=O=4

# register set is absolute, not a shift (user octaves, SPN)
O=4 c | O=5 c | O=3 c  -> 60 72 48
```

## 6. Numeric pitches (`1`–`7`)

Numeric degrees resolve to scale degrees of the current key. The register `R`
fixes the octave of the **tonic**: `1` sounds exactly like the letter that names
the key. Degrees `2`–`7` ascend from there, so they may extend past the `b` of
that octave:

```
K=C O=4 1 5        -> 60 67
K=F O=4 1          -> 65            # tonic F, in the middle-C octave
K=G O=4 1234567    -> 67 69 71 72 74 76 78   # ascending from g, up to f#
```

The key-offset that maps `1`→tonic is applied as in relative mode, but that
offset takes the tonic nearest to `c`, which for keys such as G, A and B is in
the octave below. Absolute mode adds an octave in those keys
(`keysigs.tonic_octave_shift`).

## 7. Chords, rolls, ornaments

Each tone passes through the same pitch handler, so it inherits the active mode.
In absolute mode every tone is placed literally in `R` + its own marks — there is
**no** auto-stacking:

```
O=4 (ceg)          -> 60 64 67
O=4 (gce)          -> 67 60 64       # literal, not reordered
```

Relative mode keeps today's nearest-interval stacking.

## 8. Compatibility & scope

- **Default is `relative`.** A file with no `O=` behaves exactly as today; the
  21 examples and the existing test suite must stay green.
- `octave_mode` and `R` are part-local state initialised to `relative` / `5` in
  `new_part_state`.
- The change is confined to `MidiEvaluator`. `MidiPreEvaluator` computes timing
  only and needs no change.

## 9. Non-goals (rejected ideas)

- **Detached octave marks** (`c ^ dd` where a space-separated `^` shifts all
  following notes). Rejected: whitespace is tbon's beat separator, so a lone `^`
  token is either an illegal empty beat or the first "looks-like-a-beat-but-isnt"
  exception, and a stray space would silently transpose the rest of a line. The
  persistent-shift use case is served by `O=<n>` instead.
- **Register shift `O=+1` / `O=-1`.** Deferred to a possible v2; v1 uses absolute
  register set only (see D3).

## 10. Open decisions (need a call before implementation)

- **D1 — octave numbering. RESOLVED:** Scientific Pitch Notation (`O=4` =
  middle-C octave). Internal conversion `internal = user + 1` isolated in one
  helper (see §2).
- **D2 — mode switching. RESOLVED:** no bare `O=abs`; absolute is entered only
  via `O=<n>`. Mid-piece switching is rare and handled by the minimal rule in
  §3 (relative resumes from the real last note; going absolute needs a register).
- **D3 — register shift.** Include `O=+n` / `O=-n` in v1, or defer?
  *Recommendation: defer.*
- **D4 — `rel` spelling.** `O=rel` vs `O=relative`. *Recommendation: `rel`.*
- **D5 — forbid mid-piece switching? RESOLVED: no.** Keep the permissive §3
  rule; no parse-time ban, no converter prerequisite. Rationale in §12.

## 11. Test plan (headless, no audio)

- Regression: full existing suite unchanged.
- `O=4 c g` → 60 67; `O=5 c` → 72 (SPN: user octave 5 = internal 6).
- Marks don't carry: `O=4 c ^d d` → 60 74 62.
- Numeric: `K=C O=4 1 5` → 60 67; `K=F O=4 1` → 65;
  `1` equals the tonic letter in every key.
- Chord literal: `O=4 (gce)` → 67 60 64.
- Mode-switch resume: `O=5 c O=rel d` lands `d` relative to the real last note.
- Per-part independence: `O=` in `P=1` does not affect `P=2`.

## 12. Rejected — forbidding mid-piece mode switching (D5)

Considered: a piece has exactly one mode, declared before any note; an `O=`
after notes start is a parse error, and cross-mode paste is handled by a
separate converter tool instead. **Rejected** for the reasons below.

Trade-off:
- **Gain:** a clean "a file is either relative or absolute" story; no boundary
  reasoning at all.
- **Cost, often overlooked:** this is *not* less code. It replaces the §3
  resume rule (which is essentially free, since relative resume is natural) with
  **parse-time validation** plus a new error message. And "just use a converter"
  presumes a converter that does not exist — a relative↔absolute converter must
  run the evaluator and re-emit every note with explicit register/marks, i.e. a
  second feature. So the prohibition adds work for the 0.1% case.
- **Scope question it forces:** is the single mode per *file* or per *part*
  (`P=`)? If per-file, parts cannot differ in mode.

Decision: do **not** enforce at the engine level. Allow `O=` anywhere (cheap),
keep §3's simple resume. If the "one mode per file" discipline is ever wanted,
add it later as a convention / lint / GUI hint — not a hard rule gated on a
converter that must first be built.
