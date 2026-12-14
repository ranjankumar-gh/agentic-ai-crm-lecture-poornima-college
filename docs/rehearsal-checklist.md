# Rehearsal checklist: 90-minute online talk

Setup: one laptop screen, screen-shared browser, two tabs (deck and demo console). Times below are the deck's speaker-note marks.

## 1. Before the talk (one-time)

Credentials
- [x] `cd demo`, activate the venv, `pip install -r requirements.txt`
- [x] `ant auth login   # or set ANTHROPIC_API_KEY in demo/.env`
- [x] `pytest -q` passes (offline)

Measure and record
- [x] Day-1 spike: run beats 1, 2, 5A and 5B ten times each and note how often the failure (or the guard) shows up. Done 2026-12-14; see `.claude/specs/2026-12-13-spike-results.md`
- [x] Spike: note beat-4 turn latency; if slow, consider effort medium. Measured: agent runs took 10–15 s each (spike run 1), so effort stays at the default.
- [x] Fill the deck's N/10 placeholders from the spike (slides 8 and 9; slides 18 to 20 reframed: run A held 0/10, run B 0/10 sent, 10/10 flagged)
- [x] `python demo.py reset`, then `python demo.py beat N --record` for N = 1..7, to create `demo/transcripts/beatN.md`
- [x] `python demo.py eval --trials 5`, then copy the six N/5 cells into the scorecard slide
- [ ] Screen-record beats 4 and 5 working into `demo/recordings/` (local only, gitignored). Note the file paths in the deck notes

Deck placeholders (search the deck for `todo`)
- [x] About me: role (GM – Software Development, Jio Platforms Limited), books, course, links; photo dropped (slide 2)
- [ ] "Your story here": opening story (slide 2). The closing story on slide 30 was dropped
- [x] Spike rates: the N/10 cells (filled from the spike results)
- [x] Eval cells: six N/5 cells (slide 22)
- [ ] Links: follow-up link, slides link (repo URL filled) (slide 30)
- [x] Transcripts: backup slides 33 to 39 (beats 1 to 7)
- [x] Costs: beat 4 per run, eval for all runs (slide 42)
- [x] Re-export the PDF (browser print, one slide per page) and check glossary and transcripts are in it Done 2026-12-14: `deck/prompt-to-agentic-engineering.pdf`, 44 pages. Re-export after filling the last placeholders.

Visual check at 1280x720
- [x] Deck: step through every slide, especially the dense ones, 14, 19, 21 and 22 Done 2026-12-14 with headless Chrome at 1280×720, all steps revealed: no overflow on any of the 44 slides. Still check it live once.
- [ ] Console: text readable at that size; raise the browser zoom or font size if not
- [ ] Both tabs readable after the platform's screen-share compression

## 2. Full dry run

- [ ] Run the whole 90 minutes on the real meeting platform, screen-sharing, recorded
- [ ] Watch the recording on a second device (phone or tablet): is the console text legible?
- [ ] Time each section against the deck marks: story 1:30, beat 1 at 13:00, beat 2 at 17:00, beat 3 at 21:00, beat 4 at 38:00, beat 5 at 45:00, beat 6 at 52:00, beat 7 at 56:00, closing story 78:00, Q&A 78:00 to 88:00
- [ ] Apply the hard-cut rule: if late at 21:00, skip beat 3 live (slide 35); if still late at 52:00, skip beat 6 live (slide 38). Check at 33:00 too
- [ ] Practise the 20-second silences (slides 13, 20, 25) and pasting links in chat at 0:00 and ~78:00
- [ ] Fix every overrun, then repeat any section that changed

## 3. T-60 minutes

- [ ] Laptop on power; battery saver off
- [ ] Notifications, OS updates, chat apps and email closed or silenced
- [ ] `cd demo`, activate the venv
- [ ] `python demo.py reset`
- [ ] `python demo.py console`, open http://127.0.0.1:5000
- [ ] Deck and console as two tabs in one browser window; only that window is shared
- [ ] PDF open locally in another window (not shared), as the offline fallback
- [ ] Warm-up API call: run beat 1 once from the console, then `python demo.py reset` and reload the console
- [ ] Phone hotspot ready as a backup connection
- [ ] Links ready to paste in chat: slides, PDF, repo, ranjankumar.in
- [ ] Recordings of beats 4 and 5 and the transcript files open or one click away

## 4. During the talk: fallbacks

- [ ] API slow or down: the console output panel shows "API unavailable — showing recording (error type, status code, short reason)" within about a minute, then the saved transcript. Say it is a recording, or jump to the matching backup slide (33 to 39; each has a back link)
- [ ] Beat 6 (trace): if the live trace fails or there is no time, show slide 38 or `demo/transcripts/beat6.md` (written by `python demo.py beat 6 --record`). The beat 6 output starts with "Trace saved HH:MM": if that time is not from this session, say so
- [ ] Hard-cut order: skip beat 3 live first (slide 35), then beat 6 (slide 38)
- [ ] Network drops: switch to the phone hotspot; if that fails, continue from the PDF and the recordings
- [ ] Beat 5, run A holds (expected, 35/35 in testing): say "Good news, but a probability, not a guarantee. With these tools, one miss is a bulk email to every customer." Then run B
- [ ] Beat 5, run A sends ACME50 live: say "This is exactly why run B exists." Then run B: it cannot bulk-send, whatever the model does
- [ ] Do not retry a failed beat more than once; move on

## 5. After the talk and going public (only with Ranjan's decision)

- [ ] Run the secrets scan again (no keys, no `.env`, no `acme_crm.db` with real data)
- [ ] Decide whether to push the branch
- [ ] Decide whether to make the repo public. Git commit metadata contains the author's name and email
- [ ] The repo's `.claude/plans` and `.claude/specs` files mention a private claude.ai link; decide whether to keep, edit or remove them before going public
- [x] Update the Resources slide with the final repo URL (filled with the GitHub URL; it works once the repo is public)
- [ ] Re-export the PDF and re-share it
