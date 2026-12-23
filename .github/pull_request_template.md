## What and why

<!-- What does this change, and what problem does it solve? Link the issue if there is one. -->

## How it was checked

- [ ] `python3 -m unittest discover -s tests` passes (0 credits)
- [ ] `python3 -I scripts/lint-skills.py` passes
- [ ] `python3 -I scripts/check-published.py --ref HEAD` is clean
- [ ] No test or script calls the real `cremi` for a paid command, or bypasses the money gates
- [ ] Skill/script/rule changed ⇒ `VERSION` bumped and a `CHANGELOG.md` entry added
- [ ] Recipe-book change ⇒ edited the `.jsonl` and ran `scripts/build-recipe-book.py`

<!-- If you made an MV with the change, a link or a frame helps the review. Never paste a token. -->
