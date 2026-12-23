# Concept review against the recipe book + conflict table

Machine first, human after:

```bash
python3 -I .claude/skills/mv-concept/scripts/check-concept.py --project mv/<slug> --concept mv/<slug>/concept/options.md
# writes mv/<slug>/concept/review.md: ❌ must fix · ⚠ look again · ✅ pass
```

Rule numbers below ("rule 14") are the numbered rules in [concept-rules.md](concept-rules.md).

## Machine checks (scripts/check-concept.py)

| # | Check | Source |
|---|---|---|
| 1 | Every option has all card labels (Title, Format, Premise, Arc, Signature device, Hook image, Palette ≥2 hex, Lighting, Energy, Places, Wardrobe, Props, Sections, Production risk; stories also Chapters) | [concept-template.md](concept-template.md) |
| 2 | Each hard requirement of the brief is in EVERY option (keywords) | MC-05, AB-38 |
| 3 | Brief has a client script ⇒ every option `Arc: user_plot` | SP-27 |
| 4 | Open world ⇒ different registers, one of them fantasy/surreal | PD-02, MC-10 |
| 5 | Chapters cover the whole song, are contiguous, start at a section start / vocal gap, not in the middle of a sung line (by song.json) | rule 15, MQ1-07 |
| 6 | Beat sheet: one row per section, with role/device/lead; a foretaste in the first 40 % | rule 22, RS2-09 |
| 7 | The motif (first Props item) appears in ≥3 Beat sheet rows / Sections parts | rule 12, RS2-08 |
| 8 | Nationality/ethnicity not in the brief; the brief's character names are present | RS2-23, C1 #2 |
| 9 | Camera/lens/film names in Capture/Look (35mm, Kodak…) | Process v1 §03, R4 Q6 |
| 10 | Readable text (letters, paper, signs) ⇒ reminder to shoot it with image/colour | rule 19 |
| 11 | Clichés from the list | MQ1-24 |
| 12 | No Lip-Sync: words for singing/lip-sync/microphone (skips "nobody sings") | rule 14; DEC-03 for instruments/dance |

## Human read (the machine cannot catch these)

- [ ] Where the lead starts → the lowest point → where they are left: all things a camera sees (rule 16).
- [ ] "What they have" comes before the trouble; the trouble + lowest point are on screen; with a client script, no
      new misfortunes are invented (rule 16).
- [ ] Events the draft ADDS beyond the script (C1: reading a sheet of paper, brushing off trousers, she gets up and
      goes inside) — keep them if they are a "reaction", drop them if they are a new event that is hard to render
      (text, small objects in hand).
- [ ] Script events that got DROPPED (C1: "the two hands" ch.5) ⇒ put them back.
- [ ] Chapter timings the draft moved ⇒ compare with the brief + song.json; if the move is right (to a section start),
      accept it and TELL the user (PD-20).
- [ ] The face close-ups the client asked for are still there (C1 #8). The lead's face is not hidden unless the client
      asked (rule 17; C1 #9).
- [ ] Cast: a recurring animal/group is a character; a motif object is an element (C1 #3-#4; DEC-05). Count the N
      people (PD-12).
- [ ] Palette/Look match the brief (e.g. brief "dark, warm, one light source") — drafts often pick a different palette
      on their own.
- [ ] Place descriptions have spatial words (what is where) (PD-70). Places that need people have people in the
      background (MC-14).
- [ ] The device does not depend on post-production (MA-12).

## Do not write (older rules that were revised or dropped)

Older generators — and drafts modelled on them — still carry these rules. The settled ruling wins.

| Seen in a draft | Do | Ruling |
|---|---|---|
| A line/gate "one location for more than 45 s" | drop it | MA-02 (dropped) |
| Singing ratio as a hard target | make it a suggestion; a concept with its own singing rule wins | MC-01 (revised) |
| A hard props cap | make it a suggestion; the motif follows the Beat sheet | MA-14, MC-02 |
| Forcing 3 colour strategies when the vibe locks the palette | variants within the palette | MA-11 |
| A 2-lead cap; supporting roles live only one chapter | the client gives N people ⇒ N; loved ones may come back | MC-07, MN-02 |
| No Lip-Sync bans stage/instruments/dance | allowed when the script needs it, mouth closed | MA-25, MA-27 |
| "no production step applies edits" | the device does not depend on post; post is optional | MA-12 |
| Hard requirements only in the "faithful option" | every option | MC-05 |
| A live/performance concept adds strangers to carry the story | the band/audience is the centre | MC-06 |
| Three options grounded+heightened+heightened in an open world | switch one option to fantasy/surreal | MC-10 |
| Empty places when the concept needs people | draw people into the sheet/crowd | MC-14 |
| "audio runs backward" (from the reference-MV list) | borrow only the look change on each cut | MC-25 |
| The V2 cliché list flags a template V3 proposed itself | not an error | MA-22 |
| "with no crowd" | a crowd when the concept has one, in the background, with a head count + clothing | MS-12 |
| A looks cap in No Lip-Sync | no cap | MN-01 |
| Any "number" (number of places, ≤3 people/frame…) written as a ban | write it as a suggestion/shooting tip naming the model | DEC-01, DEC-04 |
| A nationality/name inferred on its own | take it from the brief | RS2-23 |
