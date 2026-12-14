# Gloss pass — AI Roster and Governance (T-231)

Source: the Google Doc `AI Roster — Beta 0.6.5 DRAFT`, id `1mIL6mL5IJb9uHAasz__Mx52GIehnhgYYZ0CCCsNRx6U`,
read today with tables and tabs. There is no file in a repo, so every "line" below is a section and the
sentence in it, quoted exactly. Read only. I changed nothing in the document.

Would a person reading this cold do the right thing without asking? **No, and the first thing they read is false.** That is one finding, not a style note.

## Findings

### R-01 The file name says LIVE and the first line says NOT LIVE
- Section and line: the Drive title reads "AI Roster — Beta 0.6.5 LIVE (December 13, 2026)"; the first body line reads "AI Roster — Beta 0.6.5 DRAFT … NOT LIVE. 0.6.3 stays live until Connor says otherwise."
- The change I would make: one of the two. If 0.6.3 is live, rename the file "AI Roster — Beta 0.6.5 DRAFT". If 0.6.5 is live, change the first line. A person who opens this to check a rule today gets opposite answers from the name and the body.
- Owner: Connor. The rename is his call and one click; I would not rename a governance document I do not own.

### R-02 The header and Part 1 disagree about which document is live
- Section and line: the header says "0.6.3 stays live until Connor says otherwise". Part 1 says "Where one of these contradicts a line in 0.6.3, this wins. 0.6.3 does not stay."
- The change I would make: delete the sentence from the header and let Part 1 answer once. Two answers to "which is live" is the fault that costs the most when two people read two parts.
- Owner: Connor, because it decides what is in force.

### R-03 Corrections sit inside the rules, in square brackets
- Section and line: Part 1, rules 1, 3, 7, 9 and 13 each carry an inline note such as `[SUPERSEDED 2026-12-13 by Part 6, rule 3, which changes the priority wording…]`. Part 2 carries the same shape three times over for one ticket, for example the personal site row: `[CORRECTED IN PLACE 2026-12-13 16:23 …]` and then `[CORRECTED 2026-12-13 against the ticket sheet …]`, and both repeat the T-49 merge facts.
- The change I would make: cut every inline note out of Parts 1 and 2 and put them in one "Corrections" section at the end, one line each, newest first, keyed by the rule or ticket. Each rule then reads once, in one piece. On a phone, a rule that is a rule and a note and a second note reads as three rules.
- Owner: Connor agrees the cut. Buffy can do the editing, since it moves his corrections and does not change them.

### R-04 Part 4 asks for a yes on a document that Part 1 says wins already
- Section and line: Part 4, item 2: "A yes on this roster, so 0.6.5 can go live and 0.6.3 can retire." Against Part 1's "0.6.3 does not stay."
- The change I would make: one sentence in Part 4 that names what his yes changes, or nothing to ask for if Part 1 already decided it.
- Owner: Connor.

### R-05 Part 3 names two frame folders and neither is marked "in use" in the words a reader sees first
- Section and line: Part 3, "There are two folders called 01 frames by day. The live one is id 11vp7eIGVbfLviZnj99E2zMyRxWa6qcAW … The other, id 1BWNnZ1SyYbblOozM8OdgDgbwokiS3lXE … is not the one in use." A reader has to hold two long ids in their head to find out which one is real.
- The change I would make: one short line first, "Live frames: the folder at the top of Drive, id 11vp7e…", then the retired one under it as history. The words say it; the order hides it.
- Owner: Buffy (editorial order), Connor agrees.

## What I did not touch
- Any rule that is wrong rather than badly written. R-02 and R-04 are about what is in force, so I named them and changed nothing.
- The airgap wording (T-90). It is not in this document as I read it today.
- The 0.7 draft. It is a different document and this pass is the live one.
