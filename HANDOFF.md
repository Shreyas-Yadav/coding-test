# Handoff

Assessment A, the takeoff engine, is finished. Assessment B, the CAD placement
subsystem, has not been started yet.

The git history tells the story in four steps. `4bc978a` is the code exactly
as I received it. `c103b55` finishes the wall-height feature and fixes the
scale bugs. `a036273` makes old project files load with the same numbers as
before. `f119f29` holds the fixes that came out of a code review of my own
work.

## Summary

The takeoff engine works out how much material to order from building
drawings. Someone traces a wall on a floor plan, the engine measures its
length, multiplies by the wall's height, and the result ends up on a purchase
order.

The feature I was asked to finish lets each wall have its own height instead
of always using its finish's default. I found it half built: the idea was
written down in the data model, but most of the code ignored it. Worse, the
code kept treating a height of 0 as "no height", so a wall the estimator had
deliberately set to 0 ft got charged at the full default height anyway.

I finished the feature, and along the way fixed several older bugs that made
numbers wrong whenever a drawing's scale was changed. The test suite went
from 98 tests to 143, and all of them pass.

## Findings

A visual version of everything below, with a before-and-after trace for each
bug, is in `review-notes/takeoff-fixes.html`. Every bug was reproduced with a
small script in `evidence/` before I touched the code, so I knew it was real
and not a misreading.

**The feature: zero kept turning into nine.** The first thing I noticed was
the line that picks a wall's height: `own height || default height`. In
JavaScript, 0 counts as "false", so `0 || 9` gives 9. A 30 ft wall set to 0 ft
was billed as 270 SF of paint instead of nothing (#1). Once I knew to look for
that pattern, I found it all over the feature. The agent API refused a height
of 0 because it checked `if (!height)` (#2). Copy, duplicate and paste only
copied the height "if there was one", so a 0 got dropped and the copy came
back at 9 ft (#4). When an estimator changed a finish's default height, the
code re-priced every wall of that finish, and a 0 ft wall jumped to the new
default (#3). Even opening a saved file did it: the load step thought a wall
with 0 SF was "missing its numbers" and recalculated it to 367 SF (#6).

**"Reset" and "zero" became the same thing.** There's supposed to be a
difference between "this wall has no height of its own, use the default" and
"this wall's height is 0". But the reset function wrote a 0 instead of
removing the value, and the save function didn't save the label that says
where a height comes from. So once a project was saved, a reset wall and a
0 ft wall were byte-for-byte identical, and there was no way to tell them
apart after reopening (#5).

**The reports didn't agree with the numbers.** The readout text, the
line-by-line breakdown, the CSV that goes to purchasing, and the agent's list
of measurements each worked out a wall's height in their own way. Two of them
always used the finish's default. So a 4 ft wall showed in the CSV as "Height
9 ft, Area 120 SF", which obviously doesn't add up (#7). A related case shows
up in old files, where a wall's area was saved at one height but the finish's
default was later changed. The report showed the new height next to the old
area (#8).

**Older bugs around scale changes.** These were there before the feature.
When you change a drawing's scale, every measurement on it should be
recalculated. The code had a "shortcut" that just multiplied the stored
numbers by how much the scale changed. That is wrong for areas: make a drawing
twice as big and the area becomes four times bigger, not two. In my test a
room that should have been 314 SF showed 628 SF. The same shortcut also
stretched vertical cable drops, which are real feet and don't depend on the
drawing, and changing the scale and back didn't return the original numbers
because of rounding (#9). A related bug: when you cut a hole in a floor, the
engine saves a backup of the uncut floor so you can undo it later, but that
backup wasn't updated when the scale changed, so undoing restored old-scale
numbers (#10). Separately, a scale read from an imported file ("1:50") came
out twice as big as the same "1:50" picked from the list, because one place
used 72 pixels per inch and the others used 144 (#11).

**Smaller older bugs.** A shape traced before the drawing had a scale was
shown as "0 SF", as if it had been measured, and it was never fixed later
(#12). A wall with a misspelled label in the file, like "Override" with a
capital O, was thrown away entirely when loading, so its area silently
vanished from the totals (#13). And duplicating a shape near the edge of the
page squashed it, so the copy measured less than the original (#14).

**Bugs in my own fixes, found by review.** After my first round of fixes I ran
a code review over my own changes. It caught two real bugs. The first:
JavaScript turns a blank string into 0 (`Number(" ")` is 0), so if the
assistant sent an empty height, it was saved as a deliberate 0 ft wall (#15).
The second: my first fix for the misspelled-label bug deleted the bad label.
Without a label the wall looked like it came from an old file, and old files
have their 0 SF walls recalculated, so a deliberate 0 jumped back up to 360 SF
(#16).

**A bug found by comparing old and new.** Finally, I loaded the same old-style
project files in the original code and in my fixed code and compared the
totals. One case differed. The original code always recalculated 0 SF walls
when opening a file, so that's the number users had always seen, and my fix
had stopped doing it (#17).

## Root causes

Most of the feature bugs come from one assumption: that 0 means "nothing".
The code used shortcuts like `||` and `!x`, which treat 0 as empty. The
project already had a small helper called `numOrNull` that tells "nothing"
apart from "zero", but the wall-height code never used it. The blank-string
bug (#15) is the same family from the other direction: the helper treated too
few things as "nothing".

The reports disagreed because no single piece of code was responsible for
deciding a wall's height. Five places each worked it out on their own, so
fixing one could never make them agree.

The save, copy and reset bugs happened because the data format gained a new
field, but the code that saves, copies and resets records was never updated
to match.

The two scale bugs, #9 and #10, share a cause. The numbers stored on a shape
are really a cache of its geometry, and both bugs tried to adjust that cache
directly instead of recalculating it from the shape's points. Bug #11 looks
similar, because it's also "wrong after a scale change", but it has nothing to
do with the cache. It's a mix-up between two units, PDF points and screen
pixels.

## Feature implementation

**Assessment A: per-wall height**

When I arrived, the data model already described the feature properly: a wall
either follows its finish's height or has its own. There were functions to
set and reset a wall's height, but reset was wrong, and nothing else in the
code followed the model.

The heart of what I built is one function, `resolveWallHeight`, that decides
which height a wall uses. Pricing, editing, saving and every report now ask
that one function instead of working it out themselves. Around it, I made 0
stay 0 everywhere, made reset remove the height instead of writing 0, made
the save keep the "where does the height come from" label, made copy and paste
carry the height across, and made changing a finish's default leave alone the
walls that have their own height. The reports now show the height that was
actually used and say where it came from. The CSV gets a new "Height Source"
column, added at the end so existing spreadsheets don't break.

The change had to reach almost every part of the engine, because a wall's
height is used in pricing, changed by editing, stored by save and load, kept
through rescaling, and shown by four reports. Leaving any one of them out
would have left a place where the old bug could come back.

I didn't build any user interface, because this repository doesn't have one,
and I didn't add a file version number (see Unresolved).

**Assessment B: previewable placement**

Not started.

## Changes made

The biggest change is the single height function in `pricing.js`, with
everything else rewired to use it. Next to that, I went through pricing,
editing, loading and the agent API and replaced every place that treated 0 as
"nothing". The agent API now accepts 0, rejects blank or nonsense values with
a clear error message, and converts metres to feet for metric projects.

Some things I fixed without being asked, because they produced wrong numbers,
and the brief says a wrong number is a defect even if nothing crashes. I
removed the scale-change shortcut, so the engine always recalculates from the
shape's points. I timed it: 10,000 shapes take about 10 milliseconds, so the
shortcut never saved anything meaningful. I also fixed the "1:50" import,
made unmeasured shapes say "not measured yet" instead of "0 SF", stopped
misspelled labels from deleting walls, and made duplicates move as a whole
instead of getting squashed.

## Verification

All 98 original tests still pass. They're useful, but they never tested a 0
height, never checked that the height label survives saving, never changed a
scale through the agent (which is how the shortcut bug hid), and never tested
the "1:50" import.

I added 45 tests in two files, `test/wall-height.test.js` and
`test/scale-change.test.js`. Each test's name states a rule the code must
follow, for example "a stated height of zero is zero wall area, and the length
still counts". To prove they actually catch the bugs, I ran them against the
original code: 29 of them failed. That run is saved in
`evidence/red-run-against-baseline.txt`. The ones that passed are deliberate
guards for things that already worked and must keep working, like old files
loading unchanged.

Beyond the tests, the scripts in `evidence/` show the wrong numbers on the
original code and the right numbers after the fix. `legacy-diff.mjs` loads 6
old-style project files in both versions and confirms the totals match. The
demo project's totals didn't change at all. I also worked out the demo
numbers by hand, for example the lobby is 40.8 ft × 30.8 ft = 1256.64 SF, and
after halving the drawing scale it should be a quarter of that, 314.16 SF,
which is what the fixed code now gives.

## Regressions considered

The main worry with a change this wide is breaking something that already
worked. Walls that follow their finish's default show exactly the same text as
before, and the CSV only gained a column at the end, so anything reading the
old format still works. For old project files, I didn't trust my own guess of
how the old code behaved; I ran the actual original code side by side with
mine, and that's how I found bug #17. Floors, baseboard runs and counts use
the same logic as before. One regression I did introduce and then fix: my
first version made the agent's "add measurement" command reject a height on
non-walls, which would have broken any assistant that always sends one. The
code review caught it, and it's back to accepting and ignoring it.

## Unresolved

The biggest open problem is projects that were already imported with the
wrong "1:50" scale. Their areas are four times too big, and because the file
format has no version number, there's no safe way to spot them when loading.
The fix would be to add a version number to saved files, so old imports can be
flagged for someone to check. I'd estimate about half a day.

A smaller gap is that a finish's total doesn't say when some of its shapes
haven't been measured yet, because they count as 0 in the sum. Adding an
"unmeasured" count would take an hour or two.

Two things need a decision from the team rather than code. The agent's
commands don't agree on units: one takes height in feet, the others take the
project's units, which might be metres. And supporting materials like paint
and adhesive are calculated before the waste allowance is added, which may or
may not be intended.

All of Assessment B is still to do.

## Assumptions

Two decisions weren't settled by the brief, and I'd like them confirmed.

The first is how to read old files, which don't have the new height label. I
chose to copy what the original code did: if an old wall has a height above
0, it's treated as having its own height; otherwise it follows the default.
That way old files behave exactly as they always did.

The second is that old walls saved at 0 SF are recalculated when the file is
opened. The brief says the numbers in an old file "must not change underneath
the operator". The original code always recalculated these walls, so users
never saw the 0; they saw the recalculated number. Keeping that behaviour
means nothing changes from the user's point of view. Someone could fairly
argue the 0 in the file should be kept instead, so I'm flagging it.

I also assumed the agent's `commit_measurement` takes height in feet, because
its field is literally named `height_ft`.

## Confidence

| Claim | Confidence | Why |
| --- | --- | --- |
| The three wall states work through editing, save, reopen and reports | High | Tested, and the tests failed on the original code |
| Old files load with the same totals | High for the 6 files tested | Compared against the real original code, but not every possible old file |
| Scale changes give correct numbers | High | Tests plus hand calculations |
| Removing the shortcut won't feel slow | Moderate | Fast on my machine; not tested on slow hardware |
| Recalculating old 0 SF walls is what the business wants | Moderate | Matches the old behaviour, but the brief can be read either way |

## AI and tools


I used Claude Code for most of Assessment A: to read and map the code, write
small scripts that reproduced each suspected bug, write tests before each fix,
make the fixes, run a code review over my own changes, and build the visual
walkthrough page.

The clearest wins were the two kinds of checking. Comparing the original and
fixed code on the same old files found a bug in my own fix (#17), and the code
review found two more (#15 and #16). Without those I would have shipped all
three.

I also turned down some of its suggestions. It proposed storing the wall
height inside the saved numbers, but an existing test checks those numbers
exactly, so that would have broken it. It proposed fixing the scale-change
shortcut instead of removing it, but removing it was simpler and fast enough.
And a reviewer suggested keeping old 0 SF walls at 0, but the original code
never showed users that 0, so keeping it would have changed what they see.

I verified every claim by running it myself: tests that failed before each fix
and passed after, scripts run on both versions of the code, and hand
calculations of the demo numbers.

## Anything else

For whoever works on this next, three rules would have prevented most of
these bugs. Only `resolveWallHeight` should decide a wall's height; don't
read the finish's height anywhere else. When loading a file, never delete the
height label, fix it instead, because its absence is what marks a record as
old. And treat the numbers stored on a shape as a cache: recalculate them from
the shape's points, never edit them directly.

Questions I'd ask the team: is the old-file rule right, should paint and
adhesive include the waste allowance, and should all agent commands use the
same height units?
