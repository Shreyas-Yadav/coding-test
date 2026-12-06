# Handoff

Both assessments are finished. Assessment A is the takeoff engine, and
Assessment B is the CAD placement subsystem.

For A, the git history tells the story in four steps. `4bc978a` is the code
exactly as I received it. `c103b55` finishes the wall-height feature and fixes
the scale bugs. `a036273` makes old project files load with the same numbers
as before. `f119f29` holds the fixes that came out of a code review of my own
work.

B was done on the branch `cad-preview-fixes`, one commit per step, each with
its tests. `4602ccf` and `f661a3e` finish the preview session. `e64a422` makes
the Array rebuild correctly and stops co-selected objects moving twice.
`a70e91e` makes a zero-element array say Count 0. `732d548` fixes the circular
array's centre. `1dda37c` fixes Scale. `821efbe` adds the evidence and this write-up,
`70cb85a` fixes the two problems a final review of the branch found.
`60f700c` makes the preview refuse inputs it would otherwise have to guess, and
`cb10067` adds guard tests for every array type. A second code review of the
branch then found ten more problems, fixed in `ce74815` (circular rings),
`e56b393` (a base shared between arrays), `d3c4867` (scaling an array with
its base), `a958370` (the preview's transaction edge cases) and `1d491e8`
(follow-ups from a final check). The remaining commits refresh the evidence
and this write-up.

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

The CAD subsystem moves, rotates and scales objects, and it has "arrays":
objects that stamp copies of another object in a pattern and report how many
copies there are and where. The feature lets the interactive tools show a move
or rotation over a selection before committing it, with Accept and Cancel. I
found the preview session half built. Dragging back and forth piled the moves
on top of each other. Accepting applied the move a second time. Undo didn't go
back far enough, and Cancel left arrays showing stale copies. Underneath that
were older bugs in the arrays themselves, which reported wrong counts and
wrong positions without crashing. B's suite went from 75 tests to 135, and all
of them pass.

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

### Assessment B

Every B bug below was reproduced with a script in `evidence/cad/` first.
`evidence/cad/before-after.txt` shows each script's output on the original
code and on the fixed code, side by side.

**The preview: moves piled up and got applied twice.** A drag sends a new
"show it here" every time the mouse moves. The session applied each new move
on top of where the object already was, instead of where it started. So
dragging 5 to the right and then changing your mind to 3 left the box at 8
(B1). Accept then applied the move one more time, so the box was committed at
11 instead of the 8 the screen showed (B2). Undo restored the state just
before Accept, which was the preview position, not the position before the
session opened (B3).

**Cancel left things behind.** Cancel put the placements back but never
rebuilt the document. An array built from a previewed box kept showing copies
in the preview position (B4). Cancel also left behind a small internal
"what changed" note on each object, which the array uses to decide whether it
can skip a rebuild. That note fooled a later, unrelated recompute (see B6).
Separately, passing one group on its own skipped the group handling that the
same group inside a list got, so the two behaved differently (B5).

**Older array bugs.** These predate the feature. An array keeps a shortcut: if
only its own position changed, it skips the rebuild, because the copies
haven't changed relative to each other. But the note it checks can't see its
base object. So when the box and its array moved in the same recompute, or
after a cancelled preview left a stale note, the array kept copies where the
box used to be (B6). A plain `move([box, array])` already triggered this,
without any preview. An array asked for zero copies kept reporting its old
count, because the code only published results "if there were any", and an
empty list counts as false in Python (B7). Polar and circular arrays had the
same problem in a different form. Asking for 0 still gave 1, a polar array of
1 over a partial sweep crashed dividing by zero, and an array whose base was
removed kept its old count (B8).

**The circular array's centre (frames).** The circular array treated its
`Center` as an offset from the base object, not as a point in the world, and
it read its rotation axis in the base's own frame. Both are correct only when
the base sits at the origin, which is exactly where every existing test put
it. With the base at x=1200 and `Center` at x=1200, the ring went around
x=2400 (B9).

**Scale.** Copying a group with Scale produced a new group that still held the
original objects, with the copies left in no group. Move and Rotate get this
right (B10). Scale also changed a group's own placement, which Move and Rotate
leave alone, and it crashed on `scale(box, 2)` instead of giving a clear
error.

**Bugs I found in my own fixes.** Fixing B6 exposed a hidden double move.
Once the array rebuilt properly, `move([box, array], +100)` sent the copies
+200, because the box moved them once and the array's own position moved them
again. The stale state had been masking it (B11). A comment in the code
states the intent: an array's base is one of its elements, so when both are
selected, the array is what moves. I made the shared selection filter do
that. Then, while working on Scale, I noticed that this same filter would stop
`scale([box, array])` from resizing the box at all (B12). A scale can't be
carried by the array's position, so Scale is exempt.

**Bugs the final review found.** After all the steps, a fresh reviewer checked
the whole branch and found two more. Scaling a base and its array together
about a centre that isn't the origin still shifted the copies twice. The base
was scaled about the centre, and then the array's own position was scaled as
well. My test had used the origin as the centre, where the extra shift happens
to be exactly zero (B13). And the document has only one transaction slot. So
if other code used a transaction while a preview was open, or a second preview
was opened on the same document, Cancel quietly restored nothing (B14).

**Bugs a second review found.** I ran a second code review over the finished
branch, and it found ten more problems, most of them in my own fixes.
`evidence/cad/review-findings-before-after.txt` shows each one on the
reviewed code and on the fixed code. The worst was in my circular-centre fix:
with the base away from the Center, a ring could land on the Center itself
and stack 25 copies on one point. The rings were still measured out from the
base instead of from the Center (B15). My "move once" rule dropped a selected
base even when another, unselected array also used it, so neither moved
(B16). Scaling an array with its base had four problems. An uneven stretch of
a turned array went along the wrong axes (B17). The copies grew but kept
their old spacing, so they overlapped (B18). One base under two differently
placed arrays couldn't be right for both (B19). And a scaled copy still
pointed at the original base (B20). In the preview, a commit after other
code had committed a transaction left no undo step of its own (B21). Cancel's
safety net could erase a move that other code had committed (B22). And a
replaced session failed later with no explanation (B23). Separately, a
circular array with copy spacing 0 crashed dividing by zero (B24).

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

In B, the preview bugs (B1 to B3) come from one mistake: computing each new
state from the *current* state instead of from the original, and writing the
same change again at commit time. The array bugs (B4, B6) come from trusting
derived state, the copies and the "what changed" note, after an input changed
without a full rebuild. B7 and B8 are the same "zero means nothing" family as
A's height bug, written as `if placements:` instead of `||`. B9 is the
global-vs-own-frame trap the brief warns about. It hid because every test
started at the origin.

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

The session now opens one document transaction when it starts, so it holds a
snapshot of the document exactly as it was. Every new transform is applied to
the original placements, so a new one replaces the last. Commit writes
nothing: the document already shows the transform, so closing the transaction
keeps exactly that, as one undo step, and undo restores the snapshot. Cancel
aborts the transaction. That restores every property of every object,
including downstream arrays' counts and copies, so no rebuild is needed. The
snapshot doesn't cover the "what changed" notes, because they live on the
object's Python helper rather than in a property. So Cancel clears them for
the previewed objects and everything downstream, found with the existing
`dependents_of` helper. A single object, a list and a group all go through the
same path, and a group's own position is never moved, matching `move()`.

This had to reach the Array and the shared selection filter as well as the
session. The brief requires downstream arrays to be right after a commit or a
cancel, and that was impossible while the array could skip a needed rebuild.
I removed the shortcut from the Array only. A Wire keeps it, because nothing
sits upstream of a Wire. Rebuilding gives the same answer whenever the
shortcut would have been right.

For B13, when an array and its base are scaled together, only the base is
scaled, and the centre is read in the array's frame, because the base's own
copy is drawn through the array's position. The array's position is left
alone. For B14, opening a new session on a document cancels the one already
open, the way picking a new tool ends the last one. And if Cancel finds that
its transaction was used up by other code, it puts the original placements
back by hand and rebuilds, so it still restores.

For the second review's findings: circular rings are now built around the
Center at exactly their stated radius, keeping the base's height along the
axis, so the copy count always matches the real ring (B15, B24). When a base
is shared and only some of its arrays are selected, the base moves (the
unselected array needs it) and the selected arrays follow it, so nothing
moves twice (B16). Scaling an array with its base now scales the whole
arrangement, meaning sizes, spacing and centre, in global axes, however the
array is placed. A copy points at the copied base. The two cases that can't
be done correctly are refused with a clear error and change nothing: one base
under arrays with different placements, and a polar or circular array
stretched unevenly *across its own plane* (B17 to B20). A flat-drawing factor
like (2,2,1) is even across the plane of an array that turns around Z, so
it's allowed. To make circular rings follow a scaled base, a base scaled
together with its array has its placement moved and its points scaled about
that anchor. The shape ends up in the same place, but the array sees where the
base went. A wire scaled on its own still just has its points rewritten, as
before. One more case came out of a final check: an array built on another
array, whose shared base has to move, was moving itself as well as following
its base. Now anything built on something that moves just follows it. The preview remembers what the undo history looked like when it
opened. If other code has committed meanwhile, Commit records its own step,
and Cancel only puts back objects that still show the preview, so it never
erases other code's work (B21, B22). A replaced session says why when it's
used again, and closed documents no longer keep a session registered (B23).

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

In B, the main changes are in `draftfunctions/preview.py` (the session),
`draftobjects/array.py` (no shortcut, zero cases, global centre),
`draftobjects/draftlink.py` (always publish Count, even 0),
`draftutils/utils.py` (drop an array's base when the array is selected too,
except for copy and scale) and `draftfunctions/scale.py` (groups and input
checks). I didn't touch the kernel stand-ins, `FreeCAD.py` and `Part.py`.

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

For B, all 75 original tests still pass, and I added 60, in `test_preview.py`,
`test_array.py` and `test_modification.py`. Their fixtures deliberately start
away from the origin and already rotated, because that's where the frame bugs
hide. 47 of the 60 fail on the original code
(`evidence/cad/red-run-against-baseline.txt`). The 13 that pass are guards for
things that must keep working, for example "a zero move commits as one undo
step that changes nothing". Some of the guards are a story of their own. The
co-selected move tests passed on the original code only because the stale
array happened to hide the double move. I watched them go red once the
shortcut was removed, and green again after the filter fix. I didn't render
any UI, because there isn't one here. The screen only draws what's in the
document, and every rule in the brief is a rule about the document's data, so
the tests act as the user and check that data.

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

In B, the risky changes were the ones that reach beyond the preview. Removing
the array shortcut could have changed results, but it only adds rebuilds, and
a rebuild from the same inputs gives the same copies. The selection filter
change affects Move, Rotate, Scale and the preview, so I tested each one with
a co-selected base, and that's how I caught B12 before it shipped. The
circular-centre fix does change visible output whenever the base is
off-origin and `Center` is left at its default. The demo scene's `rings`
array is one such case. That's intended, and it was agreed before the change.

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

In B, three things are left. The document has only one transaction slot. A
second session cancels the first, and Commit and Cancel now cope with other
code *committing* a transaction mid-session. But a transaction that other code
opens and leaves open, either before a session starts or during it, can't be
detected without a public "is a transaction open?" query, and the kernel
stand-in is out of scope. In that case the two can still overwrite each
other's snapshot. Also, if other code committed during a session, undoing
past that other code's entry brings back the snapshot it took, which was
taken mid-preview. Scale has no preview, because a stretch can't be expressed
as a placement and the session holds one placement. That's a design decision,
not an hour's work. Finally, when a base is shared and only some of its arrays
are selected, the selected arrays follow the base. That's exact for a move,
but under a rotation an ortho array's spacing directions don't turn with it.
That case is rare, and moving both instead would move the copies twice.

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

For B, these choices need confirming. When an array and its base are
selected together, I move the array and leave the base, following the comment
in `filter_objects`. If another, unselected array also uses that base, the
base moves instead and the selected array follows it. A base selected on its
own still moves, and the copies follow it. Scaling one base under arrays with
different placements, or stretching a polar or circular array unevenly
across its plane, is refused with an error rather than done wrongly. A circular array's `Center`
and axis are points in the world, as they already were for the polar array,
and its rings are measured from the Center, not from the base. And a count of
zero or less means no elements for every array type, with `Count = 0`.

One more choice was deliberate. Previewing an empty group and pressing Accept
moves nothing, but it still adds one undo step. I left it that way because
the brief says "a zero transformation is a transformation", and accepting a
move of zero already adds exactly one undo step (a test pins that). Skipping
the step only for empty groups would make that rule inconsistent.

## Confidence

| Claim | Confidence | Why |
| --- | --- | --- |
| The three wall states work through editing, save, reopen and reports | High | Tested, and the tests failed on the original code |
| Old files load with the same totals | High for the 6 files tested | Compared against the real original code, but not every possible old file |
| Scale changes give correct numbers | High | Tests plus hand calculations |
| Removing the shortcut won't feel slow | Moderate | Fast on my machine; not tested on slow hardware |
| Recalculating old 0 SF walls is what the business wants | Moderate | Matches the old behaviour, but the brief can be read either way |
| B: preview replaces, commits exactly, cancels and undoes to the pre-session state, arrays included | High | Tested with off-origin rotated fixtures; tests failed on the original code |
| B: arrays report what they show, including zero | High | Tested for all three array types |
| B: moving an array and its base together should move the array only | Moderate | Follows the code's own comment, but the hidden suite may expect something else |
| B: circular `Center` should be global, rings measured from it | Moderate | Matches polar and the property's description; changes output for off-origin bases |
| B: scaling an array with its base scales the whole arrangement | High | Every corner of every copy checked against the scale, for all three array types and a turned array |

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

For B I worked the same way. Claude read the code, wrote probe scripts that
printed the wrong numbers, explained each bug back to me until I could explain
it myself, and then fixed one step at a time with tests first. A second model
reviewed the plan before any code changed, and it caught B11 in advance. It
pointed out that fixing the array shortcut alone would send co-selected
copies twice as far. I rejected wiring in the unused `is_modification_allowed`
helper, which it raised as an option, because that would forbid moving an
array's base, and the brief requires that to work. The test suite caught B12,
a regression in my own filter change, before it was committed. A fresh
reviewer on the finished branch found B13 and B14. I fixed both, with tests
that failed first. I didn't take its suggestion to refuse a second session
with an error. A test that opens `begin_preview(a)` and `begin_preview([a])`
back to back to compare them is perfectly reasonable, and it would crash, so
the new session cancels the old one instead.

A second review of the branch found ten more problems (B15 to B24), most of
them in my own fixes. I took its findings but not always its suggested fixes.
For the shared base (B16), it suggested keeping the base whenever another
array uses it. That would have moved the selected array twice, so the
selected array follows the base instead. For scaling, the first version of my
fix passed every test except the circular one. That exposed the deeper cause:
Scale rewrote a Wire's points without moving its anchor.

Two of the reviewer's "minor" points turned out to matter once I checked
them. The preview's `move(5)` quietly became "5 along X", where the normal
`move()` refuses a bare number. That's the brief's "quietly substituted"
defect, so the preview now checks its inputs the same way. And no test
covered polar and circular arrays during a preview, or the shape's actual
corners after a cancel. Those guard tests now exist, for all three array
types, and they fail on the original code.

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

For B, two rules would have prevented most of the bugs. Compute a preview from
the originals, and let the transaction, not hand-written code, decide what
"put it back" means. And never let an object skip a rebuild based on its own
change notes when something upstream of it can change. Test rotations away
from the origin, because at the origin the two frames always agree.
