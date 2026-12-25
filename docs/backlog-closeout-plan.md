# Backlog close-out plan

Plan of record for closing the twelve issues open on 2026-08-08. Written
so the work survives session boundaries: it names the batches, the order,
the decisions already taken, and the verification each PR owes.

**The open issue list is the progress bar.** An issue still open is still
to do; this document does not track state separately, because a second
tracker rots. Start any session by re-reading it against reality:

```
gh issue list --state open
gh pr list --state open
```

## Context

All twelve issues were verified against `main` at `dd30678` and against
the live `data/index.sqlite` on 2026-08-08. None had been silently fixed,
and every measured number in every issue body still reproduced — the
`refs_scan_state` orphan count (31,629 / 460,235), the lemma residue
(419 eng / 299 fra / 126 deu / 15 grc), the 753 chunks over 8,000 chars,
`terms`/`term_occurrences` at 0/0, and Agamemnon (eng) as a single
82,256-character chunk.

Six of the twelve came out of a single operator re-ingest (#262, #263,
#264, #274) or out of PRs merged the same week (#272, #276). That context
is expensive to rebuild, which is what sets the ordering.

Decisions taken 2026-08-08 by the repo owner:

- **#136 fact 2** — split the reformat into separate PRs. Measured: this
  works, but the cut is by *file coverage*, not by directory.
- **#182** — build the named-passage table; do not park or close.
- **#176** — add the gate, then re-chunk the worst parser failures only.
- **Delivery** — one PR per batch, each carrying both issues' `Closes`
  lines.

Still owed by the repo owner as of 2026-08-09, and neither belongs to a
batch:

- **#299** — accept the projekt-gutenberg block, ask the operator to
  allowlist a research UA, or re-source the six works elsewhere. Its
  premise was corrected in batch 5-bis and the recommendation there is to
  accept; whichever way it goes, it must not be resolved by rotating the
  User-Agent.
- **The Marx chrome audit** — whether it happens at all, and it is
  timing-sensitive rather than urgent. See the note above 4-op's step
  list; if it happens, it happens *before* that window.

### Scope check, measured 2026-08-09

Two days in, the open-issue count had gone from twelve to thirteen, which
reads as a treadmill: **26 issues filed, 22 resolved**. Split by *which
backlog they belong to*, it is not one, and the difference is worth
having written down because the raw count will keep suggesting otherwise.

**Of the original twelve, nine are done.** The three still open are
#176, #182 and #136 — which are, in that order, the last three this
document has scheduled since it was written. Nothing is behind; the
remainder is the tail it always had. Every other open issue was filed
*by* this work.

**And the filed-along-the-way ones are decaying fast.** Today's chain,
each found verifying the fix above it, measured by corpus rows affected:

| issue | rows affected |
|---|---:|
| #307 | 241,736 |
| #311 | 203,610 |
| #314 | 214 |
| #316 | 0 — tech-debt |
| #317 | 0 — tech-debt, and no defect demonstrated |

Three orders of magnitude in a day, ending at two that touch no data at
all. That is what convergence looks like from inside a
verification-driven round: each fix's verification finds the next layer
and the layers thin out. `chunk_lemmas` now satisfies
`text[surface_start:surface_end] == surface_form` on every language
except `ara`, which is #314.

**So the risk is not the discovery rate. It is absorption.** "A found
issue joins a batch" is the right rule for keeping findings cheap — it is
why #297 cost one session rather than two — but it quietly converts
"close the twelve open on 2026-08-08" into "close everything this work
ever finds", and nothing above says the effort cannot finish before that.

### Decision taken 2026-08-09 by the repo owner: the scope is capped at the original twelve

**This document finishes when the twelve issues open on 2026-08-08 are
resolved. Everything it spawned is filed and graduates to ordinary
backlog, prioritised on its own merits.** Three remain: #182, #176 and
#136 — batches 6, 4-op and 7.

What does *not* change: findings still get filed the moment they are
found, and still get placed in a batch row. Grouping is what made #297
cost one session instead of two, and it costs nothing to keep. What
changes is that a spawned issue no longer holds this document open.

Two consequences, and the second is a real cost rather than bookkeeping.

**1. One prerequisite is pulled back in, on correctness grounds.** #314
is out of scope by the cap and must still land before 4-op. That window
re-lemmatizes, and #314 is a defect in the lemma *writer*, so running the
window first bakes its output in and the fix afterwards needs a second
pass over the same corpus. It is two lines plus a measurement. Treat it
as part of 4-op's setup, not as a batch of its own.

**2. 4-op loses its free ride, and that is a bill.** The sequencing note
below pairs 4-op with 6-bis (#285) because #285 re-derives every
`chunk_id`, so #176's re-chunk churn is subsumed and one rebuild covers
both.

> **Corrected 2026-08-15.** "#285 re-derives every `chunk_id`" is true of
> only one of the three remedies #285 offers, and it is the one the issue
> itself rules out: "Hash the whole text into `chunk_id`. Correct, but
> churns **every** id in the corpus once… Almost certainly not worth it."
> Its recommended fix is option 1 — give `embeddings` the `text_hash`
> treatment `chunk_lemma_state` already has, and re-encode on mismatch —
> which churns nothing. So the pairing this paragraph prices was never
> available at the recommended fix, and the "bill" the cap creates is
> mostly notional. Material because it cuts both ways: a session that
> scheduled 4-op *and* #285 together to "take the saving" would have
> found there was no saving to take, and might have reached for option 3
> to create one — buying a full-corpus rebuild to justify a pairing. #285 is spawned, so the cap puts it out of scope — which leaves
#176 part 2 to pay a full refs rebuild plus the llm-verify tail on its
own, and #285 to pay it again whenever it is scheduled. The coupling was
always an optimisation, never a correctness requirement, so this is
affordable; it is simply paid twice.

Recommended, and reversible: run 4-op alone unless #285 is going to be
scheduled inside the same effort. If it is, run them together as the note
below describes and take the saving. Whoever picks up #285 should check
this first — it is the one place where an out-of-scope issue changes what
an in-scope one costs.

**Everything else is genuinely free of this document.** #298's corpus
half, #291, #299, #316 and #317 hold nothing open. #298 in particular is
now an ordinary backlog item whose repair happens to be cheapest inside
whatever operator window runs next; it does not need one of its own.

## Standing gates

From [CLAUDE.md](../CLAUDE.md) — not optional, and each has failed a PR
before:

- **Every round ends with a PR.** A batch is not finished when the code
  works locally; it is finished when there is a pushed branch and an open
  PR against `main` carrying its `Closes`/`Refs` lines. Work that stops at
  a local commit is invisible to CI, to Sonar, and to the next session —
  the same failure mode this document exists to prevent. This applies to
  every round, including doc-only ones like the one that added this file.
- `make check` before every push, and **again after any edit made while
  fixing its output**.
- `check-diff-coverage` ≥80% **including branches** — Sonar scores a
  one-line guard's untested false branch 3/4, not 100% (#250).
- `Closes #N` in the PR **body**, base `main`, then verify the link
  registered. A stacked PR records nothing, and retargeting does not
  backfill.
- Duplication ≤3% on new code. Copying a component wholesale fails at any
  coverage (#254).
- Anything found along the way that isn't tracked gets its own issue
  before moving on, **and is slotted into a batch in the same round** —
  see "A found issue joins a batch" below. A correction to a wrong claim
  goes **on the source** — a comment on the issue, or a fix to the doc in
  the same PR — never into a new issue. That includes correcting your own
  earlier comment when a later measurement overturns it.
- Most of these gates are enumerated with their exit conditions in
  `.claude/skills/close-out/`; duplication ≤3% and the reliability rating have
  no exit condition there — the skill names them but cannot gate them. The
  skill is the executable form; this list is the reasoning behind it. If they
  disagree, the disagreement is a bug in one of them — say which. (It was
  `.claude/commands/close-out.md` until the conversion; the row at the foot of
  this document records why it moved.)

## A found issue joins a batch; it does not join a queue

**Every issue filed during this work gets slotted into a batch in the
table below, at the time it is filed — grouped with the batch that shares
its files or its theme wherever one exists.** Decided by the repo owner
2026-08-08, after batches 1–5 produced eleven issues that sat outside the
plan entirely.

The reason is context, which is the same reason that sets the original
ordering. Batches 1–5 each found defects a few lines from the code they
were already reading: #297 is in the file batch 5 edited, #288 is the
mirror image of the bug batch 3 fixed, #291 is the floor batch 4 moved. A
list of unslotted issues loses exactly what made them cheap — whoever
picks up #297 cold pays again for everything batch 5 learned.

So a found issue is never merely filed. It is filed **and** placed, and
placing it is part of the same round. Three rules:

- **Group by file or theme, not by severity.** A defect in a file an
  existing batch owns belongs to that batch's follow-up, even if it is
  less urgent than something in another.
- **A landed batch takes an `N-bis` follow-up** rather than a new number
  at the end, so the grouping stays legible after the fact — batch 5's
  four findings are batch 5-bis, not batch 8.
- **If nothing groups, say so explicitly** and give it its own row with a
  reason. #282 and #285 are like that; both rows below say why.

The open issue list is still the progress bar. This table is not a second
tracker of *state* — it records *grouping*, which the issue list cannot
express.

## Order

Batches 1–5 have landed. `-bis` rows are follow-ups found while working
the batch above them, and inherit its context.

**Status `backlog` means the scope cap of 2026-08-09 moved that row out
of this document.** The row stays — the grouping is the expensive part
and is worth keeping — but the issue is now ordinary backlog and holds
nothing open here. Only three rows were still in scope: **6, 4-op and
7**. The one exception was 2-quinquies, out of scope by the cap and
still a hard prerequisite for 4-op because 4-op re-lemmatizes and #314
is a defect in the lemma writer. **It landed 2026-08-15 as PR #382, so
the prerequisite is discharged and 4-op is unblocked on that axis.**

**Corrected 2026-08-30: 4-op itself landed 2026-08-15 (PR #403, plus
its own avalanche of sub-batches — see the table below), so only two of
the original three in-scope rows are still open: 6 (#182) and 7
(#136).** This sentence sat uncorrected for two weeks after 4-op's own
row already said `landed` — caught answering a status question rather
than by re-reading the table.

**Placement sweep 2026-09-11.** Eighteen issues filed between #526 and
#551 had no row at all — the whole span since batch 19 — so "a found issue
joins a batch" had quietly stopped happening while the issues kept being
filed. They are placed below: seven fold into batch 20, two into a new
20-bis, one into a new 20-ter, two into batch 24, and four take rows 27-30.
The gap is fixed in this change rather than filed, and it is worth naming
because it is the failure this section was written to prevent: the issues
were never lost, but the *grouping* was, and the grouping is the expensive
half.

| # | Batch | Issues | Status | Why here |
|---|---|---|---|---|
| 0 | CI unblock | ~~#282~~ | **landed** | **Groups with nothing** — a HuggingFace 429 fails *any* PR, so it taxes every batch below. Cheap, and first because it is a tollgate rather than a theme. Merged 2026-08-09 as PR #302; the row said `todo` until 2026-08-09. |
| 1 | refs verify follow-ups | ~~#272~~, ~~#276~~ | **landed** | Deferred scope from PRs #271/#277, merged 2026-08-08. Decays fastest. |
| 2 | `terms lemmatize` | ~~#262~~, ~~#263~~ | **landed** | Blocks the next Latin-touching re-ingest; #262 is a 19-minute silent hang. |
| 2-bis | lemma-row hygiene | ~~#284~~ | **landed** | `terms lemmatize --all` left stale `chunk_lemmas` rows. Same file and same predicate batch 2 rewrote. Merged 2026-08-09 with 3-ter; the issue's suggested fix was scoped to `--all` and had to be widened — see batch 2-bis. |
| 2-ter | surface offsets | ~~#307~~, ~~#309~~ | **landed** | Found verifying 2-bis, in the writer batch 2 rewrote. #307 is `lat` offsets indexing the tokenizer's rewritten string; #309 is the stale-row residue the same query exposed, which is #285's damage rather than #307's and needs an operator repair either way. Paired because one `terms lemmatize` pass over the affected languages settles both, which is what happened: PR #310 fixed the writer and the operator step below ran the pass. #311 is its residue. |
| 2-quater | NFC-layer offsets | ~~#311~~ | **landed** | Found verifying 2-ter. `terms lemmatize` fed `NFC(text)` and stored offsets against `chunks.text`; 16,032 non-NFC chunks. Same defect class as #307 one layer up, in the file batch 2 rewrote, and the last thing between `chunk_lemmas` and the invariant #310 established. The issue's "1,866 rows" is one of two failure modes; the real figure is 203,610 — see batch 2-quater. |
| 2-quinquies | Stanza's rewritten surface | ~~#314~~ | **landed — was 4-op's prereq** | Found verifying 2-quater, one function away from it. `ara`'s `surface_form` holds Stanza's rewrite of the word rather than the corpus slice — 214 rows whose span is right and whose text is not. Not the same defect: these offsets never moved, so a fix churns stored text instead. **Landed 2026-08-15 as PR #382**, ahead of 4-op exactly as the cap decision required. One line: `surface = w.text if inherited else source[start:end]`, lifted out of the `offsets is not None` branch it was wrongly nested in — the condition that matters is whether a word has a span of its *own*, not whether the text needed mapping. **The issue's own risk estimate is corrected there**: it feared the fix "rewrites `surface_form` for every non-MWT `ara` row … possibly a large fraction of the 87,478", but 72,178 of those rows already satisfy `source[start:end] == surface_form`, so the assignment is the identity for them and cannot move them. Ceiling 1,429 rows (1.63%), floor 214 (0.24%), every one of them wrong today. Trusting the estimate would have bought this its own operator window instead of a two-line change. |
| 3 | reset preservation | ~~#274~~, ~~#264~~ | **landed** | Same file as each other; low risk, no data migration. |
| 3-bis | refs scan cache | ~~#288~~, ~~#287~~ | done | The `refs_scan_state` pair batch 3 opened: the cache was under-kept inside `--reset` (#288) and over-kept outside it (#287). **#288 landed 2026-08-08, #287 on 2026-08-09**, as separate PRs — see batch 3-bis. #289 was grouped here and is **closed as accepted, not fixed**; #304 is #287's recorded residue. |
| 3-ter | rules fingerprint residue | ~~#304~~ | **landed** | Found while working 3-bis, landed 2026-08-09 with 2-bis as the theme pairing predicted (both are a derived-state marker that fails to invalidate when its input changes). The row said it "may resolve as a *decision*, like #299", and on the frequency measurement it would have — 0 logic-only rules edits in 13 commits. It was **built anyway**, because the second measurement showed the issue's reason not to build was false. See batch 3-ter. |
| 4 | chunk-length gates | ~~#268~~, ~~#176~~ (part 1) | **landed** | #268 is the only user-visible bug in the set. #176's re-chunk needs an operator window. |
| 4-bis | the length floor's own rationale | ~~#291~~ | **landed** | The `min_chunk_chars=60` floor does not exclude the Nietzsche signatures its docstring cites — they are 66–113 chars. Same constant batch 4 moved; the exemption work is already in context. **PR #450** corrected the docstring's false claim (reproduced live: 7 of top 8 hits for "Nietzsche" are still signature/title-page chunks) but did not type these chunks as apparatus, deferring the "corpus-wide content-classification pass" it named as the real fix. **The real fix landed separately**, once measurement showed it was one narrow, well-isolated pattern rather than a general classification problem: chunks matching `(?:von\s+)?friedrich nietzsche\.?\s*$` are Nachlass title-page drafts and Briefe valedictions — his own words, but paratextual — typed `block_type='signature'` at ingest (`split_ekgwb.py` per-fragment; `split_zeno.py` gated on `work.code == "briefe"`, since Briefe's raw source is a zeno.org dump, not the generic `chapter` splitter the issue's own author assumed) and capped by #165's existing `_APPARATUS_MAX_SHARE` mechanism via a new `_PARATEXT_TYPES` set kept separate from `_APPARATUS_TYPES` so `format_locator` never misattributes the author's own words to an editor. Typing-only — verified zero `chunk_id` churn against the live index (88 rows: 45 Briefe, 43 Nachlass, all pre-existing ids). **Found landing this**: `search()`'s default `fetch_pool=32` is too narrow to backfill primary text past a signature-heavy candidate pool for a bare author-name query — the cap holds correctly at `fetch_pool=300` (2/8, exactly `1/3`) but not at the default (7/8, corrected on #468 from an initial miscount of 6 — non-material, the diagnosis was unaffected), because the pool itself doesn't contain enough primary-text alternatives within 32 candidates. Filed as #468 rather than fixed here — a `fetch_pool` or cap-fallback change is a broader retrieval-tuning question this batch didn't scope. **#468 landed separately**: default raised 32→100, chosen over an adaptive re-query because `_vector_search`'s cost is a full matrix product independent of `top_k` — 32 vs 100 vs 300 measured flat (~50ms) end to end, so a uniform wider default costs nothing worth an adaptive mechanism's complexity. Crossover measured between 32 and 50; 100 carries margin. |
| 4-op | #176 part 2 — re-chunk | ~~#176~~ | **landed** | Needs a DB window, a full refs rebuild, and `known_coarse` pruning. Sequenced after 4-bis so the retrieval floor is settled before chunk boundaries move. **Its stated scope did not survive measurement (2026-08-15): two of the four works it names as "clear parser failures" are documented design decisions, and the affected set is five parsers rather than one.** See "4-op's scope, corrected" below. **Landed 2026-08-15 as PR #403** — the operator window ran end to end (snapshot, `ingest --only` the 12 affected sources, `index --incremental`, embed/lemmatize the delta, refs rules→embed-verify→llm-verify, `known_coarse` pruned 94→64 pairs). Also closed #383 and #298, and #401 (the Google Books/Stanford chrome, never given its own row in this table — see the correction below). *Row corrected 2026-08-29: this document's own table had never recorded the landing, three weeks after the fact; caught cross-referencing every plan-table issue against live GitHub state.* |
| 4-op-ter | apparatus ingested as text | ~~#385~~ | **landed (PR #408)** | Found scoping 4-op across the four non-XML ingest paths, 2026-08-15. The PDF-sourced Hegel volumes merge bibliography, editor's notes and the alphabetical index into the **last body section**: `§244` is 118,716 chars of which roughly 1,300 are Hegel, and it ends `…Zeno of Elea, 145, 164 Zeus, 120, 221`. **Deliberately not folded into #176**, which is the granularity issue that surfaced it: #176's units are too coarse but are the right *text*, and re-chunking §244 into ten pieces would produce ten index chunks instead of one. It is #177's class one layer down — that was back matter as a standalone *work* and is fixed; this is the same material inside a section, wearing a legitimate citation label. Rides 4-op's re-ingest because it is the same corpus and the same refs rebuild, but it is a separate fix and wants its own explanation for why the numbers moved. **Landed 2026-08-15. It was two defects, not one, and the issue's framing hid the second.** Back matter: only the *last* section's body runs to end-of-file, so the volume's apparatus accretes onto it — cut at the heading that starts it (`Bibliography`; `Index to Translation and Commentary` in the sibling), taking §244 from 118,716 chars to 953 and §577 from 43,001 to 1,810. A size threshold could not have done this: Philosophy of Mind's two largest chunks are 119,857 characters of genuine Hegel, and §577 legitimately ends with his quotation of *Metaphysics* XII.7. Front matter: §24 and §82 are `ord=0` and `ord=1`, spurious `^§ N` matches inside the editors' introduction, and §82's 84,516 chars are **76% Hegel** — all three of his prefaces, 64,134 characters that the obvious fix would have deleted. `front_matter_headings` existed for exactly this and was **inert for both works**; wiring it needed a last-match rule (each heading is also in the contents) and ligature tolerance (`Preface to the ﬁrst edition`). Also cost: 44 cross-references anchored into the deleted apparatus, deleted here — and querying for them corpus-wide found **66 more that predate this**, plus 270 whose snapshot no longer matches, filed as #407. |
| 4-op-bis | what 4-op's prerequisite audit found | ~~#383~~ | **landed** | Filed 2026-08-15 by the Marx chrome audit **this document called for** ("decide whether the Marx corpus gets a chrome audit, and decide it now… the audit itself is read-only measurement"). Layer (b) of the 2026-05-31 cleanup is not closed: 33 chunks of Internet Archive crawl-provenance boilerplate survive in *Die deutsche Ideologie*, carrying 198 `chunk_lemmas` rows and 33 embeddings. **Layers (a) and (c) are clean** — 0 Gutenberg chrome chunks, 0 duplicate Marx paragraphs ≥60 chars — which is worth recording so nobody re-audits them. `cross_references` on the 33 is **0**, so nothing needs re-anchoring: this is the cheapest thing in the batch and it should ride 4-op's re-ingest rather than buy its own window, exactly as the audit note predicted. Grouped here rather than with 5-bis (#298) because #298 is an mlwerke edition note and this is Wayback viewer residue — same corpus, different source and different cleaner. **Landed in PR #403**, exactly as predicted: it rode 4-op's re-ingest window rather than a window of its own. |
| 4-op-quater | the two pairs the `.xml` half left | ~~#395~~, ~~#394~~ | **#395 in the corpus; #394 code merged (PR #450), re-ingest still owed** | The residue of PRs #393/#396, paired below since 2026-08-09 as "blocked on the same locator question". **They were not, and the pairing is corrected here.** #395's *Fragmenta* had its citable unit sitting unused in its own markup — 111 milestones, 36 `unit="Fragment"` and 75 `unit="Sententia"`, discarded by a three-name allowlist that the issue read as the milestones having no `unit` at all. Honouring them takes the pair from 1 chunk to 111 (mean 226, max 1,066, none over the gate, 111 distinct locators, zero churn in the other five Epictetus works) and out of `known_coarse` — **which is 64 pairs → 63, not the 94 → 93 that PR #406's body and commit message claim.** That number was read off CLAUDE.md instead of counted; it was accurate when the gate landed (#292) and had shrunk by 30 since. Corrected in CLAUDE.md, which no longer quotes a count. **Landed 2026-08-15.** #394's *Discourses* eng has genuinely nothing to chunk on — 0 milestones, no numbering below `chapter` — so its locator had to be decided rather than discovered: **`IV.1a` / `IV.1b`, taken by the repo owner 2026-08-15**, because synthesised `18.1` collides with the Greek's real third citation level. What remains there is mechanical, lifting the packer from `tei_drama.py`. **PR #450** lands that mechanical part: a chapter-fallback chunk over 8,000 chars is now re-split at `<p>` boundaries with letter-suffixed locators, verified against the live source file (`n=176→204, max=42,683→7,978, over-8000=20→0`) — parse-level only. Applying it to `data/index.sqlite` (re-ingest, refs rebuild, `known_coarse` pruning — this pair is still listed there as of this PR) is a separate operator window, not run here. **#394 was closed by the same PR (`Closes #394`) on the strength of the code fix alone — the re-ingest it explicitly leaves outstanding has not ridden any window since, so the live corpus does not yet reflect this fix. Worth reading precisely: the GitHub issue being closed does not mean the description above is true of `data/index.sqlite` today.** |
| 4-op-quinquies | what the gate and the detector cannot see | ~~#404~~, ~~#405~~ | **landed** | Both found closing 4-op-quater, and both are the same shape: a check that runs and reports nothing. #404 — every threshold in `manifest.yaml`'s `granularity` block is a ceiling, and the generated snapshot only lists pairs that trip one, so Babrius eng's 44-char median and 2,139 chunks are invisible while its coarser Greek sibling is baselined. No value of any existing key would list it. Named in passing by #399 and deliberately left unfiled there, so it existed only inside an issue about a different defect. #405 — `_detect_chunk_boundary_units` returns `frozenset()` both for a body with no milestones and for one whose milestones are all unrecognized, with no warning either way; that ambiguity is what #395 was misdiagnosed from. ~~Sizing #404 needs a measurement nobody has taken (how many verse pairs a floor would list), so it is not a one-liner despite reading like one.~~ **Both landed 2026-08-15.** The sizing was taken and the fear was right about a naive floor — 110 pairs, mostly Quran suras — and wrong about the fix: `retrieve.py` had already solved it for its own floor via `works.citation_system`, and reusing that exemption brings a 100-char floor down to **one** pair (#417, fixed first for exactly this reason). **What the floor caught on landing was not over-fragmented verse but two works that are not there**: *Über den Gemeinspruch* at 2 chunks and the *Erste Einleitung* at 3, both title pages over zeno landing pages rather than texts — filed as #420 and baselined in `known_fine`, so the gate's stale-entry check forces their removal the day #420 is fixed. #405 emits a line when a body's milestones carry only unrecognized units, and stays silent both for a body with no milestones (three of Epictetus's English works) and for a stray unknown unit inside a body that chunks fine (the allowlist working). |
| 4-op-quinquies-bis | #420's own cause was wrong too | ~~#420~~ | **landed** | #420 named the same failure mode as #404 in miniature: a link count of "0 internal work links" that was never taken, and a page that is a genuine table of contents (3 chapter links for *Gemeinspruch*, 12 for the *Erste Einleitung*), not a zeno parking page. **Corrected on the issue.** The real cause: `download_kant_de.py`'s `title_to_path()` left `:`/`[`/`]` unescaped while zeno.org percent-encodes all three in its own hrefs, so `extract_links`'s `path.startswith(root_path)` matched zero of either work's own chapter links and the BFS crawler silently stopped at page 1 — reproduced directly against both files (0 children before the fix, 4 and 13 after). Same bug, independently found in `download_schiller_de.py`, fixed in the same PR — latent there, since `kallias_de.html`'s bracketed title already fits on zeno's single root page. **Landed in #438**, in two parts separated by a zeno.org maintenance window that outlasted the session it was found in: the code fix and its tests landed first, then — once zeno.org came back — the re-fetch (1 page → 5 for *Gemeinspruch*, 1 → 14 for the *Erste Einleitung*) and re-ingest. *Über den Gemeinspruch* went from 2 chunks (104 chars) to 93 (98,595 chars); the *Erste Einleitung* from 3 chunks (69 chars) to 165 (124,080 chars). Both `known_fine` baseline entries removed, as the gate's stale-entry check required. |
| 4-op-octies | what the Davies scan will not give up | ~~#412~~ | **closed as accepted, not fixed** | Found landing #399, and the reason its PR claims 131 of ~143 rather than completeness. ~12 fables still carry no detectable boundary; 11 of the 131 recovered have no title, because the all-caps line above their Perry ref was mangled past the detector; 2 have a Roman numeral as their title (`LXXIII`, `XLVILI`) because a page ornament outranked the real line, and the title is prepended to the chunk text. The obvious repair — recover titles from the Greek by Perry number — is blocked by the same measurement that killed Perry as a locator in #399: one captured number is outside the index's 584 entries and three collide. Recorded because 131/143 is a coverage figure someone will otherwise plan against as if it were 143. **Closed by PR #418** (same PR as batch 4-op-septies, which is where the decision is recorded): checked whether re-sourcing was available before accepting — `gutendex.com` has zero Babrius entries, and archive.org's only other English Babrius is the in-copyright 1965 Loeb, so Davies is the only public-domain text there is. Recorded as `KNOWN COVERAGE` in `aesop_works.py`. **None of the specific defects this row names were repaired** — the "try harder on titles" option was deliberately not taken, on the reasoning that it would likely convert the 2 Roman-numeral titles into missing ones rather than recovering them. Same defect class as #299/#289: a decision to accept a limit, not a fix. |
| 4-op-nonies | the refs debt the four ingest fixes left | ~~#415~~, ~~#414~~ | **landed** | Found answering whether the DB needed re-ingesting after #385/#395/#398/#399. It did not — the live index matches a fresh parse exactly for Aesop, Epictetus and Hegel, zero orphans, `foreign_key_check` clean. What it does have is **551 chunks never scanned for cross-references**: Aesop 416 (Babrius, both halves), Epictetus 111 (the *Fragmenta*), Hegel 24 (the *Encyclopaedia* prefaces, captured for the first time by #385 and the likeliest of the three to carry real references). Each PR said a refs pass was outstanding; nothing reads a PR body after the merge, which is the actual gap. #414 is the other half of #407's headline number — 212 rows where `source_form_snapshot` records the scripture formula (`in Psalmo:`) that the span excludes. Nothing mis-points. **Landed 2026-08-15 in 4-op-septies**, decided by measurement rather than preference: the column is part of the shadow address that makes references recoverable across a re-ingest, so narrowing it was ruled out and only the `refs review` display changed. **Corrected 2026-08-30, before the repair ran**: "run #415's window together with #407's recoverable 22, and delete #407's 62 dead rows" does not reproduce — re-measuring #407's 336 against #414's own accepted-population test gives 66 out-of-range + 58 genuine in-range mismatches, **124** to repair, not 84. See 4-op-sexies for that count and #407's own repair. **#415 itself landed 2026-08-30**, riding the same window: `refs build --strategy rules` then `--strategy embed-verify` scanned all 551 chunks (Epictetus: 3 new candidates; Hegel: 14 rule + 18 embed_only), then a budget-scoped `--strategy llm-verify` (31 examined, 12 promoted, 19 rejected) covering exactly the 35 rows this window created — scoped via a temporary bump of the `refs.llm_verify.last_row_id` checkpoint, restored to its prior value afterward so the pre-existing Epictetus/Hegel llm-verify backlog (91 and 8 rows respectively, unrelated to this window) stays resumable rather than being silently skipped by a future `--resume`. `refs_scan_coverage` is now 0 of 426,969 — every chunk in the corpus has been scanned at least once. |
| 4-op-nonies-bis | the same gap, from two more PRs | ~~#442~~ | **landed** | Found 2026-08-29 building the `refs_scan_coverage` invariant (#320's registry) for #415 and running it against the live index: **844** unscanned chunks, not 551. The extra 293 were the identical gap on chunks #415 could not have named — 253 Kant (the two works #438 re-fetched that same day, 2→93 and 3→165 chunks) and 40 Nietzsche (*Dionysos-Dithyramben*, #417's 783→40 verse-to-paragraph repack, 2026-08-15). **Landed 2026-08-29** as its own operator window (`--source-author Kant`, then `Nietzsche`, each rules → embed-verify → llm-verify), scoped narrower than #415's — the repo owner deliberately split them rather than bundling, on cost/duration grounds. `refs_scan_coverage` confirms both authors clean (0/7,454, 0/18,530) and the corpus-wide count drops from 844 to the 551 that is #415's own remaining scope. 7 new `cross_references` rows (4 from Kant's rules pass, 3 from Kant's embed-verify allusion sweep; Nietzsche's rules and embed-verify passes found nothing new), plus llm-verify reclassifying 58 already-detected candidates across both authors (Kant: 11 examined, 8 promoted, 3 rejected; Nietzsche: 47 examined, 46 promoted, 1 rejected) — `foreign_key_check` clean throughout. Snapshot taken first: `data/snapshots/20260829T142411Z-before-442-kant-nietzsche-refs-build`. #415's 551 (Aesop/Epictetus/Hegel) and #407's 84 misanchored rows are unaffected and still open. |
| 4-op-septies | the ingest path cannot replace an edition | ~~#410~~, ~~#412~~, ~~#414~~ | **landed** | Found landing #398's re-source, which it stopped dead. `store/chunks.py:98-114` resolves an edition by `(work_id, name, language, year)` and inserts on a miss; uniqueness is enforced by `editions_canonical_unique` on `(work_id, language) WHERE is_canonical = 1`. Change an edition's name or year — which is what a re-source *is* — and the lookup misses, the insert collides, and `make reingest-only` aborts (atomically; the index was untouched). Recovered by deleting the superseded edition by hand: 498 chunks, 65,144 `chunk_lemmas`, 498 embeddings cascade cleanly and 0 `cross_references` were touched. **Only reachable from an existing database** — `index --reset` rebuilds `editions` and never sees it, which is why CI is green on the very PR that hit it. Filed rather than fixed because the two candidate fixes (replace in place vs demote-and-add) answer different questions about what a re-source means for edition history, and #50's switcher has a stake in the answer. **Settled and landed 2026-08-15.** The stake turned out to be imaginary: 827 editions, **zero** non-canonical, **zero** works with more than one edition in a language — the multi-edition model has never been exercised. And the two candidates are not alternatives: replace-in-place is what a *re-source* needs (the old edition ends with no chunks), demote-and-add is what *adding a parallel edition* needs, which is #50's separate problem. Landed with #412 (Babrius's residue accepted: Gutenberg has no Babrius and archive.org's only other English is the in-copyright 1965 Loeb, so Davies is the only PD text — coverage recorded in the work config as 131/~143) and #414 (`source_form_snapshot` kept as the wider extent, because it is a column of the shadow address that makes references recoverable across a re-ingest; only the `refs review` display changed). |
| 4-op-decies | a work in the index and unreachable | ~~#417~~ | **landed** | Found sizing #404, which is what makes it batch A's starting point rather than a loose end. *Dionysos-Dithyramben* was 783 chunks at a 27-character median — one per verse line — and 779 fell below the 60-char retrieval floor, so 99% of the work was indexed, embedded, lemmatized and **unreachable**. Same class as #268, where it was 31% of the Quran. **My own filed hypothesis was wrong and is corrected on the issue:** it proposed a new `verse_line` citation system to inherit the floor's exemption — a CHECK-constraint migration, a `locations.py` handler and a second migration to update the row, all to make 783 one-line chunks reachable while each stayed useless to retrieve on. The chunks were the defect. `min_paragraph_chars`, the mirror of #397's cap, packs paragraphs within a heading: 783 → 40 chunks, median 612, 39 of 40 above the floor, churn confined to the one work. Measured as a single case — no other non-verse-classified work with ≥20 chunks is above 70% below the floor, and Aeschylus, Sophocles, Lucretius, Aesop and Hesiod have no work over 15%. |
| 4-op-sexies | references anchored to text that is gone | ~~#407~~ | **landed** | Found landing 4-op-ter, and it belongs with #404/#405 above by shape rather than by subsystem: a third invariant nothing checks. 336 of 66,068 `cross_references` no longer point at the text they record — 66 whose span runs past the end of their chunk, 270 whose span is in range but whose `source_form_snapshot` no longer matches the slice. `Elements of the Philosophy of Right` `§140` is 850 chars and carries a reference anchored at offset 29,526. Underneath it is #285 (`chunk_id` hashes `text[:120]`, so a chunk can shrink without its derived rows noticing); `chunk_lemmas` has the same exposure and *is* audited, `cross_references` is not. The 44 this batch created were cleaned up in its own PR — the 66 and the 270 predate it and want a repair pass whose shape is unverified, which is why the issue proposes the audit invariant first. **The invariant landed first**, in PR #443 (2026-08-29): `xref_source_span`, reporting-only, live counts matching the issue exactly. **The repair landed 2026-08-30**, riding the same window as #415 (4-op-nonies): `scripts/repair_stale_xrefs.py` deletes a violating row unless it matches #414's own accepted-population test (a difflib ratio ≥ 0.6 between the recorded snapshot and the actual slice) — reusing that exact test rather than re-deriving a threshold, since #414 already reviewed this population and closed it as by design. Live re-measurement found **66 out-of-range + 58 genuine in-range mismatches = 124** rows to delete — not the "22 recoverable, 62 dead" a prior revision of the 4-op-nonies row below estimated; that arithmetic doesn't reproduce and is corrected there. `refs build --strategy rules` then rediscovered most of the 124 straightforwardly (their chunks' hashes were still stale from the change that broke them), but two required `--rescan-all` — its own small discovery, filed as #459: Hobbes's *Leviathan* had one "Cicero" citation whose span was off by 9 characters, and Aristotle's 4 rows (`Ἐμπεδοκλῆς`, `Δημόκριτος` ×2, `Ἀναξαγόρας`) sat behind a `refs_scan_state` cache that read as current (hash *and* rules-fingerprint both matching) for all 17,095 of its chunks, even though Aristotle has a real, 28-rule module — wrongly recorded here as absent in an earlier revision of this row, the same wrong assumption `cli/refs/build.py`'s own comment carried and this PR corrects. Forcing the rescan recovered the 4 targeted rows *and* surfaced 54 more the cache had been silently withholding corpus-wide (58 new `cross_references` rows total) — #459 is the open question of what refreshed that cache without a real scan; Plato and Descartes show the identical "0 chunks scanned" report but reproduce 0 new rows under `--rescan-all`, so whatever happened is not systemic as far as tested. Not recoverable: 62 Hegel rows, whose cited text is the bibliography/index 4-op-ter deleted — genuinely gone, not just moved. `xref_source_span` now reads 212 of 24,660 span-anchored rows (99.14%), all of it #414's accepted population; `foreign_key_check` clean. Snapshot: `data/snapshots/20260830T011918Z-pre-407-415-refs-repair`. |
| 4-op-sexies-bis | the scan-state cache that read current but wasn't | ~~#459~~ | **landed** | Found repairing 4-op-sexies: Aristotle's rule module (real, 28 rules) was invisible to `refs build`'s incremental skip-cache — every one of its 17,095 chunks read as already-scanned with the current rules fingerprint, so a normal pass scanned 0 and `--rescan-all` was needed to surface the 58 references the cache had been hiding. Hobbes showed the same shape at the scale of one row. Not reproduced for Plato or Descartes (`--rescan-all` found 0 new for either), so not yet known to be systemic. **Landed 2026-08-30 as PR #461.** Traced one real mechanism (not the two the issue speculated — a re-ingest rebind path or a same-day cleanup script; neither was it): `scripts/repair_stale_xrefs.py` deletes a stale `cross_references` row without invalidating the source chunk's `refs_scan_state`, and its own docstring's assumption ("text_hash will already mismatch") is false for its "snapshot mismatch" reason, which has nothing to do with whether the chunk's text ever changed. Fixed by having the repair script delete the scan-state marker alongside the xref. This explains 3 of the 58 rows, per the issue's own accounting — the other ~54 are not explained by it. Re-running `--rescan-all` live as part of landing this found **0 new rows** (all 1,334 current-rule candidates already present), so the 58-row data gap itself was already recovered before this PR — most likely by the same investigation that filed the issue — and what this PR closes is the code path that could let it recur. |
| 4-op-undecies | the third chrome shape 4-op's audit found | ~~#401~~ | **landed** | Found checking whether Hegel's ingestion needed the same audit as Marx (#383) before opening 4-op's window. Two shapes, neither #385's: a Google Books watermark spliced **mid-paragraph** into 8 *Grundlinien* chunks (OCR-mangled differently each time — `VjOOQIC`, `Go^k` — needing fuzzy matching, not literal), and a Stanford library circulation slip merged into `§339 Zusatz`'s 16,520-char back matter, the same class as #385 in a different work, language and source path. A third apparent hit (`UNIVERSITY LIBRARIES` in Hegel's *Lectures on the History of Philosophy*, genuine editorial prose naming the manuscript's source library) was correctly not swept. **Landed in the same PR #403 that ran 4-op's window** — `cross_references` was 14, not 0 like Marx's #383, so it needed re-anchoring and rode inside the window rather than after it, as its own hypothesis anticipated. *Row added retroactively 2026-08-29: this issue closed 2026-08-15 alongside #176/#383/#298 but was never given a row in this table — caught cross-referencing every plan-table issue against live GitHub state while answering a backlog-completion question.* |
| 5 | perseus verification | ~~#151~~, ~~#152~~ | **landed** | Network-only, `perseus/**` is coverage-excluded, no gate risk. |
| 5-bis | perseus follow-ups | ~~#297~~, ~~#298~~, #299, ~~#300~~ | **part landed; #299 backlog** | All four found in batch 5. #297 is shared-extractor code every scraper depends on; #298 is chrome in 18 live chunks, whose source was **not** the sibling scraper this row assumed; #300 is the batch loop that loses a work at exit 0. #299 is a **decision, not a fix** — do not close it with code, and its premise moved: see batch 5-bis. **#298's corpus half — the part its own section below says "did not land" — landed after all, inside PR #403's 4-op window** (Marx mlwerke-note chrome measured at 0 corpus-wide there), rather than riding #285 as predicted; see the correction on that section. |
| 5-ter | perseus follow-ups, second round | ~~#316~~, ~~#317~~ | **landed** | Both found working 5-bis, in the files it edited. **#316's count was wrong twice, both corrected on the issue**: `download_kapital_mew.py` already accumulates failures and calls `raise SystemExit(...)`, so it can already signal — 11 need the fix, not 12 — and four of those eleven (`download_perseus_aristotle/homer/plato/tragedy.py`) don't swallow at all; their per-item `except` re-raises and aborts the whole batch on the first failure, the opposite defect. Spawned as #452 rather than folded in — see 5-ter-bis. **PR #453 (merged 2026-08-29) fixes the remaining 7 and closes #317** (both private extractors retired onto the shared class, verified byte-identical against live Wikisource pages). **#316 closed 2026-08-29 by comment** once 5-ter-bis (PR #454) landed the remaining four — neither landing PR carried a direct `Closes #316`, both used `Refs #316` deliberately while scope remained. Neither touches the DB. |
| 5-ter-bis | the four that don't swallow at all | ~~#452~~ | **landed** | Found scoping 5-ter's fix onto all eleven remaining #316 scripts, 2026-08-29. `download_perseus_aristotle.py`, `_homer.py`, `_plato.py` and `_tragedy.py` (on any non-404 error) caught a per-item `HTTPError`/`URLError`, printed it, and **re-raised** — reproduced directly, 0 of 9 Plato Greek volumes written when the first is stubbed to a 500. #316's proposed fix (report on isolation that already exists) would have been a no-op here; this needed the isolation added, a different change from 5-ter's. **Landed 2026-08-29 as PR #454**: same `FailureAccumulator` record-and-continue shape 5-ter retrofitted onto the other eleven; `_tragedy.py`'s fix is narrower, as planned — only the non-404/`URLError` branch of the candidate loop stops re-raising, its 404 fallback untouched. Same PR corrects 11-octies's `#430` strikethrough (found while touching this file's neighbor in the plan). **The push itself found a second thing**: SonarCloud's gate failed on cognitive complexity and duplication in all four scripts — three of the four were pre-existing debt on `main`, flagged as "new" only because the diff touched those functions, so most of it was not caused by this PR at all. Fixed by extracting the shared batch loop into `perseus/_dl.py` and splitting `tragedy.py`'s `main()`; see batch 5-ter-bis below for the full account. Neither touches the DB. |
| 6 | named-passage index | ~~#182~~ | **landed** | Largest design surface; nothing depends on it. Phase 0 measured: absent corpus-wide under every unscoped phrasing, rank 3–6 once the work resolves — work resolution is necessary and sufficient, so Phase 1's design stood (a `named_passages` label consulted where `_best_title_matches` runs, section range kept out of the retrieval filter). **Landed 2026-08-30**: migration 0034 mirrors `work_aliases`'s natural-key materialization, seeded with 3 of the issue's 4 labels — "the divided line" (Politeia), "the slave boy" (Menon), "the Copernican revolution" (Kant). Two things caught only by re-measuring live before shipping: Kant's *Critique of Pure Reason* is a SEPARATE `works` row from its German original (not one work with a `translations.title_local` pair, like Politeia/Menon) — seeding the label on the German row alone pinned `detect_work` to a work with zero English chunks and returned nothing under the default `lang="eng"`, an active regression; fixed by seeding both rows, which makes `detect_work` correctly refuse to pick one (same-author tie) while `detect_corpus`'s tie fallback still resolves the corpus. And Hegel's "master and slave" — unmeasurable per Phase 0's own note (no range-selectable locator) — turned out to also collide broadly with literal-slavery discussions in Aristotle, Locke, Epictetus and others; seeding it as designed would have been a regression, not a fix, so it was filed as #463 rather than shipped. Re-verified live through the real `prepare_chat_turn` sequence: all nine phrasings in the issue's own table now resolve the corpus and (where unambiguous) the work, with the target passage inside `top_k=6` in every case. |
| 6-bis | content-derived `chunk_id` | #285 | **backlog** | **Groups only loosely.** `chunk_id` hashes `text[:120]`, so derived rows survive an edit past that point with stale offsets. Placed here because batch 6 is the last batch that adds a table keyed on `chunk_id`, and because #263's `text_hash` column exists precisely to work around it — but it is a schema change with its own blast radius and may deserve to stand alone. |
| 6-ter | a passage label needs its own distinctiveness check, not a title's | #463 | **backlog** | Found seeding batch 6's fourth label. `_best_title_matches`'s "every significant token must appear" conservatism is tuned for work *titles*, which are close to proper nouns; a passage *label* has no such constraint, and "master and slave" is ordinary prose that Aristotle's *Politics* (18 chunks), Locke's *Second Treatise* (9) and others use literally. `_COMMON_TITLE_TOKENS` (#168) already guards the single-ordinary-token case; nothing generalizes it to a multi-token phrase. Not fixed here — `named_passages` has only 3 entries and does not yet need a general guard, so the specific label stays unseeded rather than the mechanism being built for one row. |
| 7 | ruff reformat tranches | #136 | **tranches 1 + 3 landed (PR #465, #467); the original 21-file residue + CI gate still open, awaiting the gate decision** | Last, deliberately — see batch 7. Tranche split re-measured 2026-08-30 (drift had grown to 160 files; split moved from 48/21 to 52/21). Re-measured again 2026-08-31: none of the 21 below-80% files crossed 80% since tranche 1, but 2 new files drifted in from the #182 PR (both 100% covered) — landed as tranche 3. Repo owner decision 2026-08-31: land the safe tranche, leave the 21-file residue and the CI gate as open backlog rather than write tests or admin-push past the coverage gate. |
| 8 | PR-gate tooling | ~~#320~~, ~~#321~~, ~~#322~~, ~~#330~~, ~~#331~~ | **landed** | **Groups with nothing in batches 1–7** — it is the harness those batches are worked *with*, not a defect in the corpus. A tollgate, like batch 0, and numbered 8 rather than `N-bis` for that reason: no batch above it found it. **#322 landed as PR #441** (2026-08-29): five hooks in `.claude/settings.json` — a commit-hazard warning for the #176 closing-keyword shape, an automatic `check-pr-link` run after `gh pr create`, and a staleness gate reproducing #254's post-check-edit failure mode. Same PR closes #337 (batch 8-quater). See batch 8. |
| 8-bis | the gate's own blind spots | #333, ~~#334~~ | **part landed; #333 backlog** | Both found working #330/#331 as PR #332, in the file it edited. #333 is the merge-commit question that PR deliberately left unmeasured. #334 was `main()`, where the retry's only real caller sat untested — landed as PR #336, and its verdict was `CORRECTED` because one of the four risks it listed does not exist. Neither touches the DB or the coverage gate. |
| 8-quinquies | a guard satisfied by commented-out source | ~~#349~~ | **landed (PR #429)** | Found working #342 as PR #347, and grouped **by theme rather than by file** — it is in `web/tests/`, not `scripts/`, but it is the 8-series question ("does this gate check what it claims?") rather than a frontend defect. `routeConstruction.test.ts` decides reachability by regex over source text with no comment stripping, so commenting out the one line that navigates to a route keeps it green — measured, on the case PR #347 added. One-directional: the reachability half can pass on dead code, the hash-drift half can only over-report. |
| 8-ter | worked examples cite live numbers | ~~#335~~ | **landed (PR #338)** | Found working #334, by an unrelated grep. Four wrong PR/issue numbers across two files, and the second pair survived the PR that fixed the first pair. Resolved **not** as the "decision not to gate it" this row once expected (like #299) — verdict `CORRECTED`: `make check-pr-citations` was built, and the live sweep it ran found a third instance of the same confusion inside this document itself, plus #297 mis-cited as its own carrying PR in two more files. See "What 8-ter turned out to be" below. |
| 8-quater | the citation gate's blind spots | ~~#337~~ | **landed (PR #441)** | Found building 8-ter, in the globs it had just written. `check-pr-citations` scans five globs and one direction; two live citations sit outside them and the mirror-image error (a PR number called an issue) is unchecked. Both measured at zero defects when filed, so this was hardening, not a bug fix. Touches neither the DB nor the coverage gate — **unordered**, can run at any point. *Row added retroactively 2026-08-29: this batch had its own section below but was missing from this table.* **Landed the same day**, alongside #322, in PR #441 — widened globs, plus the mirror-image check. |
| 9 | reader latency | ~~#339~~, ~~#340~~, ~~#342~~ | **landed** | **Groups with nothing in batches 0–8** — the first row here that is a *performance* defect rather than a corpus, ingest or harness one, and it was found by timing the app for a demo rather than by working any batch above. Numbered 9 rather than `N-bis` for that reason. All three are one user-visible symptom (a Reader page load) decomposed by layer: #339 the missing access paths, #340 the lock that stopped the reads overlapping, #342 the route model that unmounts the Reader. Landed across PRs #341 (indexes + lock release), #343 (client read cache), #346 (#339 part 2) and #347 (#342's route model, frontend-only). See batch 9. |
| 9-bis | what the latency fixes left behind | ~~#344~~, ~~#345~~ | **landed** | Both found verifying #339 part 2, and neither is a corpus defect. #344 is `/api/health`, the last full scan of `chunks` on the read path (~210 ms) — named and scoped out by #339, so it needed its own row once #339 closed, and part 2 pushed it 9% the wrong way. #345 is the coverage-exclusion divergence the same PR hit and half-fixed: `pyproject.toml`'s `omit` and `sonar.coverage.exclusions` disagree, so a locally-omitted file arrives at the blocking gate scored 0%. **Landed 2026-08-30 (PR #460), decided rather than parked, like #304 and #335 rather than #299.** #344: cached the `GROUP BY corpus, lang` breakdown in `meta`, invalidated read-side against a fresh `chunk_count()` (~1 ms) rather than pinned to `insert_chunks` — `chunks` has a second writer (`clean-hegel-lectures-glossary.py`) a write-side invalidation would have missed. #345: measured rather than assumed — with the `omit` removed, `cli/__init__.py` already runs at 100%, so it came out of `omit` (the #339 precedent for migrations) rather than going into Sonar's list. `make check-coverage-exclusions` now gates the two configs staying in sync. |
| 9-ter | the other three side routes | ~~#348~~ | **landed** | Found working #342 as PR #347, in the file it edited (`AppRoutes.tsx`) — it is the half #342 explicitly did not survey. `ConcordanceRoute`, `NetworkRoute` and `RefsRoute` still unmount the Reader; measured after #347, `.reader` is absent after each of the three and present after the syntax layer. It resolved **half as a decision and half as a repair**, which the row anticipated: the entry points settle it — the Reader rail links into the concordance twice and into neither of the other two, so the concordance keeps the Reader and network/refs stay destinations that release it. See batch 9-ter. |
| 9-quater | what the hoist left armed | ~~#352~~ | **landed** | Found working 9-ter, in the files it edited. The `suspended` flag added there gates the two global listeners whose misfire was measured; four more in the Reader subtree stayed armed while the Reader is retained off-screen. The row predicted this "may resolve as a decision rather than a repair" and that only one of the four loses user state — **both halves were wrong**, and measuring is what showed it: a third listener (`useDialogFocus`) hijacks every shift-Tab on the concordance, so the count that costs the user is two, not one. Verdict `CORRECTED` — three of the issue's explanations did not survive phase 1. Landed as PR #355; see batch 9-quater. |
| 9-quinquies | the popover shell's uneven dismissal | ~~#356~~ | **landed** | Found working 9-quater, in the files it edited, and grouped **by file rather than by theme** — it is not a retained-Reader defect at all. `ReferenceCard` shares `PopoverCard` and its anchoring but nothing gave it an outside-click listener: `useClickOutside` has six consumers and `useXrefCard` is not one. Placed here because 9-quater is the batch that audited every listener these two cards own, so the context is already loaded, and because its fix decided where the gate for `useClickOutside` lives — which is the first thing #356 had to not contradict. Two claims above are **corrected**, and the first was this row's whole reason to expect a decision: it said "nothing records either way" and "shares … both its other dismissal affordances", and *three* comments in two files describe the missing listener as existing behaviour while the shared close button does not exist at all. Verdict `CORRECTED`; landed as PR #359. See batch 9-quinquies. |
| 9-sexies | what the shell inherited | ~~#357~~, ~~#358~~ | **landed** | Both found working 9-quinquies, in the files it edited, and both are the shell rather than either card — which is the difference from the row above, where the defect was one card missing what the other had. #357 is `PopoverCard`'s `stopPropagation()` shim: it names the outside-click listener as the thing it stops and cannot reach it (capture-phase on `document`, and on a different event), and no ancestor of the card binds a bubble-phase click handler either — the only thing that fails without it is a test supplying the parent the app lacks. #358 is what 9-quinquies' correction 2 exposed rather than fixed: both cards are `aria-modal="true"` with no visible close control, and `TermCard`'s renders only in the load-error state. Neither touches the DB. This row said **#358 "may resolve as a decision rather than a repair", the decision being to drop the attribute** — that is **corrected**: the popovers *do* trap focus, unconditionally, so dropping the attribute would unannounce a trap that stays put. #357 `CONFIRMED`, #358 `CORRECTED`; landed as PR #362. See batch 9-sexies. |
| 9-septies | the close control's own residue | ~~#360~~, ~~#361~~ | **landed (PR #429)** | Both found working 9-sexies. Grouped with each other rather than with the row above because neither is about dismissal: #360 is comments citing `project/reference-card/*.html` as the design of record for a path that has never been in the repository — **eight of them across eight files, not the four-in-three the issue measured**: its grep searched for the `project/` prefix, which cannot see `term-wireframes/` (`termcard.css:2`, `TermCard.tsx:2`) or `mobile-wireframes.html` (`Landing.stories.tsx:31`, `mobile.css:6`), and that last file is the worst to leave since the "mobile model" it defers to a missing file is the spec for the whole ≤768px layer. Correction posted on the issue — it is filed rather than corrected in place because the replacement reference is the repo owner's to name. #361 is the part of #358 scoped out: the shell's `×` and `TermCard`'s error-state "Dismiss" button now both render in the load-error state, doing the same thing. #360 **may resolve as a decision** to stop citing local mockups at all, which makes it #335's failure class applied to paths instead of issue numbers. |
| 9-octies | the error state nothing could reach | ~~#426~~ | **landed (PR #432)** | Found working 9-septies' #361, and it is the reason that issue's stated consequence does not happen. Solid **rethrows** when an errored resource is read, so `TermCard`'s sibling `<Show when={term()}>` threw inside the update the rejection triggered and aborted it: the error branch never mounted, `Loading…` never unmounted, and the rejection escaped a component tree that mounts **no `ErrorBoundary` anywhere** (`grep -rn ErrorBoundary web/src` → exit 1). Measured, with the DOM dumped: `.termcard-error` absent, `.termcard-loading` still present, one button, one uncaught error. #361's own site is fixed in that PR by gating the read. This row said the remainder was **11 `createResource` sites across 5 files**; it is **3 call sites**, and the 11 counted imports and comments — four of which name `createResource` precisely to say the code does *not* use it. `useAbortableFetch`, which is what the list surfaces actually use, is built on plain signals and a `try/catch` and cannot throw on read. And `Syntax/index.tsx` was already fixed for this exact mechanism under **#235**, which #426's precedent list omitted. So the audit surface was one site — `ConcordanceTabPanel` — and it was genuinely broken, with its guard in the wrong **order**: `data() && !data.error` calls `data()` first, so the throw beat the check. Correction on the issue. Grouped separately from 9-septies because that row is about dismissal and this is about a whole failure class — and it is the second issue in this batch whose defect was invisible to reading and only showed up when something ran (see #365).
| 10 | reader ↔ chat handoff | ~~#350~~ | **landed (PR #429)** | **Groups with nothing in batches 0–9** — not a defect at all, and not found by working one: it is the half of a directly-requested feature (Escape leaves the Reader for the landing) that turned out to be unbuildable as agreed. The landing composer takes no scope chip and `startFromLanding` clears the scope by design, so the back arrow can hand the work over to a conversation and the landing cannot receive it. Numbered rather than `9-quater` because batch 9 is a latency batch and this shares neither its files nor its theme. |
| 10-bis | what the landing chip needed | ~~#428~~ | **landed (PR #432)** | Found working batch 10, and **pre-existing rather than caused by it** — the back arrow has had it all along; #350's PR gave Escape the same seeding and so the same window. Both Reader exits seed the chat scope from `currentWork()`, which resolves the route against the **lazily**-loaded `works()` list, while the Reader itself renders from the route (`ReaderRoute.tsx:35`). Leaving inside the `/api/works` round-trip therefore seeds `null` and silently drops the work — the exact outcome #350 set out to stop. Observed while writing #350's integration test, which failed for this reason before it failed for the right one and needed `/api/works` seeded to get past it. **The window's width is unmeasured**: the Reader path does issue the request, so this is a race and not a permanent gap, and it is not reachable by hand on localhost. Filed rather than fixed because the two real options — retain the resolved work, or carry `work_id` on the route — are both design calls about where it should live.
| 11 | type-to-filter the concordance pickers | ~~#363~~ | **landed** | **Groups with nothing in batches 0–10** — a directly-requested feature, like batch 10, and numbered rather than `10-bis` because it shares neither #350's files nor its theme. The Author and Work pickers held up to ~964 options in a 320px scroll list with no filter field; `Select` gained an opt-in `filterable` mode, and the lemma-search `q` predicate gained the same diacritic fold server-side. See batch 11. |
| 11-bis | what the filter work found | ~~#364~~, ~~#365~~, ~~#366~~, ~~#367~~, ~~#369~~ | **landed** | All five found working #363, none caused by it, and they do not group with each other beyond that — which is stated rather than fudged. (This row said "all four" until 2026-08-16; #369 was found last and appended without the count following it.) #366 is the serious one and is **not a frontend defect at all**: `merge_case` groups Greek lemmas by folded *first character*, so the leaderboard's Greek counts are inflated and its labels name the wrong word (`στηλογραφία` merges into `συλλογισμός`). It is one line once #363's whole-string folder exists, but it changes user-visible numbers and wants its own PR. #364 is the other three concordance dropdowns having no keyboard access at all. **The last three landed together 2026-08-16, and two of them were corrected before being worked** — the corrections are on the issues themselves, and both would have produced a wrong fix. #367 is the script detectors answering `true` for any combining mark, which #363 works around rather than fixes; filed as an NFD problem, it is not one — niqqud and tashkeel have no precomposed forms, so pointed Hebrew and vocalized Arabic are Greek in **NFC**, the form the corpus stores. Measured over all 625,658 distinct (lemma, lang) labels in the live index, `containsGreek` claimed 182,061 and should claim 85,737: **96,324 wrong**, 77,775 Hebrew and 18,544 Arabic. Its proposed fix — split the shared constant, "same for the other two modules" — holds only for `greek.ts`, where `TOKEN_RE` genuinely shares it; `HEBREW_RE` and `ARABIC_RE` have one consumer each, so splitting there leaves dead constants and the arm is simply deleted. ~~#365 is `Select`'s panel lacking the mobile-sheet containment rule its neighbour has~~ — **corrected twice, and the second correction reopened it.** #364's port moved all three local `Dropdown`s onto `Select` and retargeted the rule with them, so the grep #365 rests on (reported as returning nothing) returns five hits and the rule it reports as absent is at `concordance.css:1275`. The defect survives one layer in: the rule is scoped `.fbar-drop`, which comes from `FbarSelect`, and the Author and Work pickers are bare `<Select>`s in a `.grp`. PR #423 scoped it to `.fbar` — **and that changed nothing, because the rule is dead at every width.** Confirmed visually 2026-08-16, which is the check the issue asked for and neither the filing nor #423 performed: `mobile.css:1119` forces every `.minerva-select__panel` to `position: fixed !important` with a full-viewport `inset`, under the same `(max-width: 768px)` query, and `!important` beats specificity. Measured live at 375×812, the Work picker's panel (no `.fbar-drop`) and Language's (inside it) are both `fixed`, z-index 80, 375×764 — identical. The rule was load-bearing as `.fbar-drop .menu`, since `mobile.css` has no `.menu` rule; #364's port retargeted it onto a class `mobile.css` already overrides, and it has been inert since. #423's concordance half is reverted and #365 reopened to decide whether the rule is deleted or kept with its inertness recorded — **resolved 2026-08-17 by deleting it**, on the reasoning that a no-op which reads as protection is what let #423 ship a fix that changed nothing. Verified in the running app at 375×812 afterwards: the Work picker's panel (never had the rule), the Author's, and Language's (inside `.fbar-drop`, so it did) are all `fixed`, z-index 80, 375×768 at top 41 — identical, and all three inside the viewport. **The lesson is the test:** it asserted the selector matches the panel, which is true and does not imply containment, so it passed on dead CSS — jsdom applies no external stylesheet, so the only instrument that could catch this was the running app. #369 was found last, working the trigger redesign: `check-pr-link` retried only on a `missing` link because `unexpected` "will not un-register", and it does — measured on PR #368, where the check asserted the PR was broken seconds after GitHub had already dropped the link. The retry now covers both directions, gated on the PR's own text so a number the body still carries a keyword for is never re-read. It belongs to the 8-series question rather than to this batch's theme, and is grouped here only because this is what found it. |
| 11-ter | the index page's own claims | ~~#370~~, ~~#371~~ | **landed** | Both reported from use, one sitting after 11: the leaderboard sparkline showed an identical full block on every row at single-work scope (#370, PR #372), and the list stopped at 200 rows while the header printed the true total beside it — 135,047 for German (#371, PR #374). Neither is a filter defect; they are the same *kind* of defect as each other, which is why they group: **the page displaying something that is not what the reader takes it to mean.** #370 corrected a false comment in `aggregate.py` that had claimed the read path ignores the degenerate shape; #371 corrected the one in `IndexPage.tsx` claiming a 200-row cap is "plenty for any narrowed filter" (Hegel + letter B is 1,318). |
| 11-quater | what the index page found | ~~#373~~, ~~#375~~, ~~#376~~, ~~#377~~ | **landed** | All four found working 11-ter, and **#373 is the one to read first**: `merge_case` groups on SQLite's `LOWER()`, which is ASCII-only, so `Übergehen` and `übergehen` stay separate groups and then render the *same* display label — one lemma reported twice, 78 and 59 where the truth is 137, across 113 German group pairs. With #366 (the Greek group key) and #363's `q` fold, that is **three case-folding defects in one file from one cause**: SQLite's case functions do not handle non-ASCII. #373 and #366 want fixing together — same replacement, and both move visible counts. The others are display and access: #377 the header total that is not a row count (6,797 printed above 3,163 rows, measured, under the default `min_count`), #376 the A–Z rail whose "has hits" dots are folded from the fetched rows so a 12,715-lemma letter can render empty, #375 the leaderboard rows that are `role="link"` with no `tabindex` — the same pattern Sonar blocked #368 over, unflagged here only because the lines are not new. |
| 11-quinquies | what the rail counts found | ~~#381~~ | **landed (PR #429)** | One issue, found working 11-quater, and it takes its own row because **nothing in 11-bis or 11-quater groups with it**: those are a group key, two keyboard gaps and two displayed numbers, and this is a *filter* that cannot address part of its own domain. The A–Z rail offers 26 keys and the corpus has more initials than that — **914** German rows, **1,344** French and **571** English begin with a character that has no rail key, and `lemma LIKE 'A%'` does not fold to reach them, so they are unreachable from the rail entirely. (This row said 934 / 1,339 / 557 until 2026-08-17, quoting the issue; those were re-measured against the live index while working it and only `lat: 0` still matched.) It is a **consequence of the fix above rather than of the defect**: `letter_counts` reports one key per initial actually present, which made the 45-vs-26 gap visible the first time it was printed; the client-side fold it replaced could only ever see letters already on the rail. Of the two riders the issue carried, only the second survived contact. **`ü` and `Ü` are no longer separate buckets** — that was already fixed by #366, because the letter key is computed on `lemma_key` (= `lower_uni(lemma)`) at `index_queries.py:278`, so it is the *same* appearance of the #373/#366 cause and not a third one; the issue's 365-and-255 reproduce only with `merge_case=0`, which is not the default. The one that held is that the frontend already folds diacritics for its alpha-sort section headers, so display and filter disagreed (a reader saw `Ähnlich` under an `A` heading, clicked `A`, and did not get it) — and closing that gap is what the fix did. **Resolved as option 1, not option 3**: the filter folds for every language now, and the correction is on the issue. What option 2 would have shipped is the reason the correction mattered — `Ä`/`Ö`/`Ü` have bucket **0**, so adding them to the rail would have put three empty keys next to three lowercase ones holding 865 of the 914 rows. |
| 11-sexies | the mark the split did not reach | ~~#422~~ | **landed (PR #429)** | Found verifying 11-bis's #367 fix, in the file it edited and fourteen lines below the line it changed — the same splitter/classifier pair, for the any-script tokenizer rather than the Greek one. `ANY_LETTER_RE` and `ANY_TOKEN_RE` are both `[\p{L}\p{M}]`, so a mark standing between non-letters becomes its own run and `tokenizeWords` types it `word: true`. Measured over every chunk in the live index rather than sampled: **4,367 such runs across 2,643 of 426,514 chunks**, and the examples are all Quran waqf marks (U+06DB, U+06D6, U+06D7, U+06DA) — recitation pause signs getting the Reader's per-word hover affordance. **Deliberately left out of the PR that fixed #367**, which is a detector change with no rendering consequence; this is a change to the Reader's hover model on one corpus and wants its own before/after rather than riding a PR whose evidence is a truth table. The open question the issue names, and the reason it is not a one-liner despite reading like one: an all-mark run rendered as punctuation is right for a waqf mark and may be wrong for a mark orphaned by upstream mis-encoding, and the two are indistinguishable at this layer. All 4,367 measured are the first kind. |
| 11-septies | what the fold cost and what it could not reach | ~~#425~~, ~~#427~~ | **landed (PR #432); #427 closed as mis-scoped** | Both found working 11-quinquies' #381, and they are the two halves of what that fix did not settle. **#425 is a regression the fix caused**: `fold_initial(lemma) = ?` cannot use `lemma_counts_by_alpha`'s `lemma` range the way `LIKE 'A%'` could, so a letter click scanned the whole partition — the query plan lost exactly its `lemma>? AND lemma<?` bounds. **The millisecond figures this row used to quote (272.5 → 475.1 ms, 1.74×) were taken on a warm page cache and do not reproduce**; re-measured cold the same SQL reads 2.75 vs 56.88 ms, a 20.7× gap rather than 8.5×, so the plan is the durable evidence and the clock is not. Correction on the issue. Fixed by storing the fold: migration 0031 adds an indexed `lemma_counts.lemma_initial`, taking the raw SQL to **3.23 ms (17.6×)** and deu `letter=A` end-to-end to **364.0 ms from 449.3**, with byte-identical output. ~0.9 µs/row is SQLite→Python callback overhead, not folding work, so the fix is a stored folded-initial column, not a faster fold. **#427 is what the fold correctly does not reach**: the residue is now **cross-script, not cross-diacritic** — 892 Latin lemmas in `grc` (`sibi`, `sed`, `Solon`) and 431 Greek-script lemmas in `eng`, where `_fold_initial('Επιστήμη')` is `Ε` and should be. The fold recovered the diacritic cases and only those: deu 914 → 8, fra 1,344 → 23, eng 571 → 431, grc 905 → 905. **#427 turned out not to be a rail problem, and is closed as mis-scoped.** Its own investigation step answered neither of its two hypotheses: the Latin is *clustered* (Theognidea 24.2%, Economics 21.2%, DK fragments 11–20%, against 0.1% for Physics) and it is *legitimate content* — DK prints its testimonia in Latin and *Oeconomica* III survives only in Latin — so nothing is mis-partitioned and nothing should move. The defect is that this text is **lemmatized under the Greek model**, which is #430; Theognidea additionally has OCR corruption unrelated to script, which is #431. Building #427's own option 2 — a script-aware rail — would have made `et`/`in`/`ad` first-class navigable vocabulary in a Greek concordance and legitimised 10,474 rows of apparatus and OCR noise. The `Œ` tail (12 French rows) is accepted and recorded on the issue rather than tracked.
| 11-octies | what the cross-script residue really was | ~~#430~~, ~~#431~~ | **landed** | Both extracted from #427 when its investigation showed the rail was the messenger, not the defect — so this row **replaces** that half of 11-septies rather than following from it. They are grouped because one measurement produced both and separated because they share no cause. **#430 is a policy question at the lemmatize stage**: non-Greek text inside `grc` works is lemmatized under the Greek model, so `et`, `in`, `ad`, `ut`, `est` enter `lemma_counts` as Greek vocabulary — 10,474 `grc` rows across 60 of 202 works, plus the `eng` mirror (431 Greek-script lemmas in English editions). The text is legitimate (DK testimonia; *Oeconomica* III survives only in Latin), so the three options are skip non-dominant-script runs, lemmatize them under the right model, or tag and exclude — and it moves user-visible counts for 60 works, so it wants its own before/after. **Landed 2026-08-29**, option (b): mask cross-script runs before the primary model sees them, lemmatize each under its own alternate-language model (PR #445), migration 0032 adds `chunk_lemmas.lang`. The `grc` operator window (`terms lemmatize --lang grc --all`) ran the same day: 10,474 → **251** Latin-initial `grc` rows, 13,511 rows correctly reclassified `lang='lat'`. The `eng` mirror direction (431 rows) did not ride this window — a much larger corpus pass, left for its own decision, which is why #430 is still open and this row's own strikethrough on it (corrected 2026-08-29) was wrong: both landing PRs (#445, #447) carry `Refs #430`, not `Closes`, exactly because that scope remained — and the 251 residue turned out to be a different defect (Roman-numeral chapter markers glued onto Greek words with no space, mostly in the Septuagint), filed as #446. **#431 is a source-quality defect**: *Theognidea* is OCR-corrupted, with Latin letters and digits substituted into Greek words (`vívovra` for γίνονται, `oÀfog` for ὄλβος, `xar&` for κατὰ) and Welcker's 1826 Latin apparatus interleaved with the poems. **26.9% of its letters are Latin against 0.0–0.1% for a clean `grc` work**, and it alone supplies 5,553 of #430's original 10,474 rows — more than the next four works combined. **Corrected on the issue** 2026-08-29: its own proposed fix named a Perseus/First1KGreek TEI source that a prior session (2026-05/06) already confirmed does not exist, re-verified empty today. A different source neither investigation checked — [el.wikisource.org's Ἐλεγεῖαι Θεόγνιδος](https://el.wikisource.org/wiki/Ελεγείαι_Θεόγνιδος), complete (lines 1–1389, both books), clean, stable since 2017 — is the re-source target, same site this corpus already uses for Marcus Aurelius's Greek text. **Landed 2026-08-29**: `make reingest-only ONLY=theognis` (snapshot taken first) — grc chunks 127 → 329, Latin character share 26.9% → 0.0%, `foreign_key_check` clean, `terms lemmatize --lang grc` 329/329 productive. English (Banks 1856) untouched, deliberately — #431 is specifically about the Greek text. Found landing it: running `download_theognis.py`'s `main()` also regenerates the English file, which does not reproduce a 2026-06-06 manual trim (`data/*` is gitignored, so nothing in git preserved it) — caught before any reingest by reconstructing the trimmed file from the live DB's own chunks, verified it reproduces exactly the same 1,492 chunks, and filed the reproducibility gap as #448 (`main()` now defaults to Greek-only, requiring `--include-english` to force the regression). **#430's mirror direction landed 2026-08-31.** Re-scoped before running: the "431 eng rows" this row's own text still quoted was #427's rail-derived number, never re-measured at the same raw-row granularity #430 uses for the `grc` side, and had grown besides — corrected on the issue rather than trusted. The population-level, same-methodology count was **eng 3,007 rows/30 works, deu 288/9, fra 80/5, lat 74/9** (heb/ara clean, 0 each) — `eng` alone ~7x the stale figure, and the defect was never eng-only. No new code was needed: `find_alt_script_runs`'s `alt_lang = "lat" if own_lang == "grc" else "grc"` already covers every non-`grc` language generically (PR #445's own mechanism), so this was four operator passes, not a design task. Snapshot first (`data/snapshots/20260831T042512Z-430-cross-script-lemmatize-eng-deu-fra-lat`), then `terms lemmatize --lang {eng,deu,fra,lat} --all --skip-aggregate` followed by one `terms aggregate-lemmas` (4,474,306 rows, 190.5s). `deu`'s first attempt was killed mid-run before any chunk committed (verified: row count and `PRAGMA integrity_check` both unchanged from before), re-ran clean. Result: **0** unreclassified Greek-initial rows remain in any of the four languages (was eng 3,007/deu 288/fra 80/lat 74); **eng 3,679/33, deu 258/9, fra 100/5, lat 74/9** rows now correctly carry `chunk_lemmas.lang='grc'` — the `eng` count is higher than the pre-fix Greek-initial count because a cross-script *run* can contain non-initial-Greek tokens the initial-letter proxy missed. Spot-checked Cicero's *Academica* (73% of the `eng` total on its own): `lemma_counts` now reports Greek vocabulary (τις, εἰμί, καταληψις, …) under `lang='grc'`/`scope=work`, and zero Greek-lemma rows remain under `lang='eng'` for the same work. `grc`'s own 45-row accepted residue (#446/#456) untouched, as intended. `foreign_key_check` clean, `PRAGMA integrity_check` clean.
| 12 | `web/src`'s missing pages layer | #324, #474, #475, #476 | **first tranche landed (PR #473); five dirs blocked** | **Groups with nothing above** — added 2026-08-29, filed 2026-08-10 and never previously slotted. Nine feature modules and seven infrastructure directories sit as undifferentiated peers at `web/src`'s top level; `routes/` is the de-facto pages layer already but is 8 files / 605 LOC, too thin to carry the name. Pure restructuring, no data risk, but real *gate* risk the issue itself flagged as the blocker: does SonarCloud treat a renamed file as new code? **Probed twice**, three weeks apart, with opposite answers on the same move (`Composer/` → `features/Composer/`, 494 LOC): PR #325 (2026-08-10) recorded quality-gate ERROR at 44.3% new-coverage and was closed unmerged; re-probing while closing this out found PR #325's existence only after re-running the identical move as PR #471, which passed at 80.2% — a duplicate-effort miss corrected on the issue rather than filed as new. Reconciled: **the mechanism is unchanged** (same 106-unit denominator both times — Sonar still counts a renamed file's whole surface as new regardless of git's rename detection), what moved is `WorkScopeControl.tsx`'s own test coverage (38.9%→88.4%, from unrelated work) crossing the gate on its own. Project coverage rose 70.7%→75.6% in the same window, but `Network/index.tsx` — one of the three worst files #325 named — is still far under 80% (55.9%) despite the same improvement. **PR #471 merged** (the one-module move is real and safe on its own). **"Gated per-module" is the one thing this row still had wrong, and PR #473 disproves it** — the gate is per *PR*, over the aggregate of everything that PR moves, so a dir under 80% on its own can still move inside a batch that clears it. Measured 2026-09-02 by reproducing Sonar's arithmetic from the `lcov.info` CI uploads (`(lines_hit+branches_hit)/(lines_found+branches_found)` over the moved files); the model returns 80.2% for `Composer/`, matching PR #471's published figure to the decimal, and predicted **81.0%** for PR #473's four dirs against an **actual 81.5%**. Per dir: `Landing` 89.5%, `conversations` 85.1%, `Sidebar` 81.0%, `Refs` **76.5%**, `Reader` 75.9%, `Syntax` 70.9%, `Concordance` 66.8%, `Thread` 63.5%, `Network` 48.6% — all nine at once is **68.9%**. So PR #473 moved the first four together, `Refs` carried by the batch, and that tranche **must not be split further**. The other five are blocked on ~840 covered units (#474). **The second correction is larger**: PR #473 cleared six reliability findings first, on the reasoning that #471 could not have learned what a rename does to a file's *existing* issues, `Composer/` having had none. Fifteen further open issues rode the same rename untouched and **none re-registered** — so Sonar's issue tracking survives a rename even though its coverage blame does not, the two behaving oppositely on the same event, and **coverage is the only gate that blocks a move**. See batch 12. Also from PR #473: #475 (#324's `components/` split names 15 of 20 modules) and #476 (a `matchMedia` leak in `Landing.test.tsx`, not a #324 defect). **Closed out 2026-09-03**, and the batch ends here by decision rather than by exhaustion: the repo owner chose to **stop the regroup at five feature dirs** and accept a half-grouped top level, so #474 resolves as a *decision, not a fix* (precedent: #289, #412) and `Reader`, `Syntax`, `Concordance`, `Thread` and `Network` stay where they are. The alternative was ~840 covered units bought in order to move files, which #474 itself names as a bad reason for tests. What did land is the `components/` split — `primitives/`, `shell/`, `cards/`, three groups not four: #475's title proposes `chrome/` as a fourth for `Topbar`/`topbarStyles`/`ThemeToggle`, but its own hypothesis collapses that into `shell/` beside `MobileTopBar`/`MobileSheet`, which is what #324 asks for and what was built. The two singletons #475 left unplaced went by the repo owner's call: `ExtLinkIcon` into `primitives/` beside `Icons`, `SurfaceErrorBoundary` out of `components/` entirely into `routes/`, beside the surfaces that mount it. **Three corrections came out of it.** (1) #476's hypothesis was wrong and is corrected on the issue: it reads as a multi-test triage with three judgement calls, and the fix is four lines with **all 15 tests passing and a zero coverage delta** — `components/` 83.7% and `features/Landing/` 89.6% identical before and after — which is what let it share this PR at all. (2) Commit 3dadd70's "`Composer/` had none" is wrong: `WorkScopeControl.tsx:126` carries an open MAJOR `typescript:S6819` created 2026-06-02, so #471 *did* run the experiment that commit said was unavailable. (3) **This row's own "fifteen further open issues rode the same rename untouched" could not be reproduced** — PR #473's analysis returns zero open issues across all four dirs it moved, so whatever those fifteen were, they are not visible at those paths. The claim it supports ("coverage is the only gate that blocks a move") is therefore left unsettled rather than relied on; the nine reliability findings in `components/` were cleared as insurance, and paid for themselves anyway by taking the moved set from 971 units / 83.7% to 983 / **84.6%**. |
| 12-bis | two guards the regroup exposed | #477, #478 | **backlog** | Both found working batch 12's second tranche, and both are the 8-series question ("does this gate check what it claims?") arriving in `web/` rather than in `scripts/` — the same placement 8-quinquies took for #349. **#477 is the one to read first**: `web/eslint.config.js`'s SFC-migration rule enumerates twelve globs across six feature surfaces, and PR #473 moved two of those surfaces under `features/`, so four globs now match nothing and the rule reports `0 errors` for a reason that has nothing to do with compliance. Wider than the rename: the four dirs living under `features/` have **never** had a glob, so `features/Refs/hooks/useThing.ts` lints clean today. Inert rather than regressed — nothing has been added at the dead paths — which is exactly why it reads as a live guard. #478 is smaller and the same shape one layer down: `Select.tsx`'s `clearSelection()` guards on `props.disabled` after `showClear()` has already excluded that case, so the branch cannot be taken and scores 1/2 on a gate that counts branches (#250). Pre-existing — the guard sat in `onClearClick` with the identical gap — and visible only because extracting the shared path put the line in a diff. Neither touches the DB or the corpus; **unordered**, and neither holds this document open (the 2026-08-09 cap). |
| 13 | `text/`'s missing facade | ~~#326~~ | **landed (PR #450)** | **Groups with nothing above** — added 2026-08-29, filed 2026-08-10 and never previously slotted. `text/` is the only one of nine top-level `src/minerva/` packages with an empty `__init__.py` (0 lines against 5–176 elsewhere), so its five importers reach past the facade `docs/BACKEND.md:13-16` requires. Mechanical: re-export `find_occurrences`, `plain_window`, `build_mark_snippet`, `build_kwic` and update five import sites. **PR #450** does exactly that, and adds `text/` to `BACKEND.md`'s package list (previously omitted, likely why the convention was never applied here). |
| 14 | `/close-out`'s phase 7 names a shrinking plan | ~~#433~~ | **landed** | **Groups loosely with batch 8** (the harness these batches are worked with) but shares no file with it — `.claude/commands/close-out.md` phase 7, not `scripts/*`. Phase 7 requires every finding to get "an issue number and a batch row" in *this* document, but this document's own header scopes it to the twelve issues open on 2026-08-08, nine of which are done. The rows this session added (8-quater, 12, 13, this row) show the obligation is still being honoured by convention rather than by what phase 7 actually says — worth resolving before the next `/close-out` run needs a plan-of-record for an issue this document was never scoped to hold. **Landed 2026-08-30 (PR #460)**, exactly as this row anticipated: the #407/#415/#459 PR earlier in this same session hit precisely this wall and worked around it by editing this document anyway, which is what made the fix concrete rather than theoretical. Phase 7 now discovers an active plan rather than naming one, and accepts an explicit "no active plan covers this" note as meeting its exit condition — this document's own scope note (line 3) is exactly the kind of thing a future session should read before assuming a plan applies. |
| 11-octies-bis | what #430's window left behind | #446 | **landed** | Found verifying #430's `grc` operator window: 251 of the post-fix Latin-initial rows survive, and they are not #430's defect. **Corrected 2026-08-29, before implementation**: the issue's own proposed fix (a Roman-numeral-strip rule, `\b[IVXLC]{1,4}`) would have caught only 82/251 (33%) — sampling the actual prefix distribution found 196/251 (78%) fall in the classic Greek/Latin capital-confusable charset (Α/A, Β/B, Ε/E, ... Χ/X), and those are the word's own initial letter misencoded, not a marker glued on: stripping `A` from `Aχεικὰμ` (Achim) truncates a name instead of recovering it. Comment posted on the issue before any code was written. **Landed** as two passes in `fix_grc_ascii_prefix_confusables` (`src/minerva/lemmatize.py`): a 2+-char (or bare V/C/L) run of `[IVXLC]` immediately before a Greek letter is blanked as citation debris; a single confusable letter (13 capitals + lowercase `l`/`o`, sampled separately since Greek's lowercase forms mostly don't resemble Latin ones) is remapped to its Greek codepoint. A `\S+`-boundary bug found live mid-fix — the boundary required whitespace immediately before the prefix, but the Septuagint glues a transliteration apostrophe (`’Aχεικὰμ`) or an opening quote (`'Aλλʼ`) with no space — cost 53 of the first pass's 98 residual rows and was fixed before landing. Operator pass (`terms lemmatize --lang grc --all`, snapshot `20260830T001926Z-pre-446-grc-relemmatize`): 251 → 46, `foreign_key_check` clean. 45 of the 46 are the deliberately-unmapped lowercase residue (`a`,`b`,`c`,`d`,`e`,`g`,`m`,`n`,`s`,`v` — some prefix ordinary words rather than names, and don't visually resemble their Greek counterparts); the last is an unrelated model-lemma-dictionary defect on a clean Greek surface form, filed as #456. |
| 11-octies-ter | the English half's own reproducibility gap | #448 | **landed** | Found landing #431: `download_theognis.py`'s `main()` fetches both languages, and the English half's `_extract_english` does not reproduce the 1,492-chunk file a 2026-06-06 manual trim curated — it regenerates the untrimmed ~14,805-line original, silently reintroducing the Hesiod/Callimachus/publisher-catalog pollution that trim removed. Diffing a fresh extraction against the curated file (reconstructed from live `chunks` rows, since `data/*` is gitignored) fully diagnosed what the issue called "not fully diagnosed": two boundary defects account for 99.6% of the 91,261 → 42,281-word gap — a misplaced ~43,400-word appendix (Elton's *Remains of Hesiod* verse translation, sitting between the Theognis biography and the actual "FRAGMENTS OF THEOGNIS" elegies, ordinary English prose that passes every existing filter) and ~5,400 words of publisher's catalog after `"THE END."`, which none of the existing end markers (`INDEX TO`/`FINIS.`/`PRINTED BY`/`BOHN'S CLASSICAL`) catch. **Landed**: `_extract_english` now cuts the appendix by name (both boundary markers must appear, in order) and adds `"THE END."` as an end marker, checked first. A fresh extraction against the live archive.org source now diffs ~197 words (0.46%) from the curated file, down from ~48,980 (54%). `--include-english` stays opt-in — the extraction isn't byte-identical yet, and this PR doesn't re-ingest. |
| 11-octies-quater | the mirror-direction lemma defect | ~~#456~~ | **landed** | Found landing 11-octies-bis's operator pass: of the 46 residual rows, 45 are #446's own accepted (ASCII-in-surface-form) residue, but one — `νησαίων` → `Nησαῖος` — has an all-Greek surface form and an ASCII-prefixed *lemma*. #446's text-preprocessing fix cannot touch this: there is no ASCII anywhere in the input for it to find. Not verified, but most likely `grc_dep_web_sm`'s own lemma dictionary carries this one entry with an ASCII `N` rather than Greek `Ν` — the same confusable class as #446, baked into the model instead of a corpus text. One row corpus-wide as of 2026-08-29; low urgency, recorded before it can drift. **Landed 2026-08-30 (PR #460)**, confirming the hypothesis: `fix_grc_lemma_ascii_prefix` remaps a lemma's own leading confusable to Greek whenever the surface form that produced it carries no ASCII at all, mirroring #446's direction without competing with it over the same row. Verified live — `terms lemmatize --lang grc --edition-id 85 --all` (the one affected chunk, Euripides/Gilbert Murray) — `νησαίων` now lemmatizes to `Νησαῖος`; corpus-wide, 0 clean-surface/ASCII-lemma `grc` rows remain. |
| 15 | the 2026-07-03 audit's untracked findings | ~~#481~~ → #492–#505 | **triage landed (PR #506); all 21 live findings are ordinary backlog** | **Groups with nothing above, and is outside this document's cap** — #481 was filed working #477 (batch 12-bis), long after the scope was capped at the original twelve. It takes a row anyway because phase 7 needs somewhere to slot fourteen issues, and this table has been the de-facto backlog index since batch 8. The triage re-ran all 83 findings in `docs/CODE_AUDIT_2026-07-03.md` §§1–6: 35 already struck, **25 fixed but unstruck**, 2 partial, **21 live**. Two of #481's own numbers were wrong and both were corrected on the issue before any code was written — "roughly thirty findings" is 83, and "3 of 5 spot-checked are still live" is 21 of 48. The split is the part worth remembering: §1 (every 🔴) and §2 (frontend) are **0% live**, because remediation phases 1/2/5 and PRs #38, #69, #287, #304, #356, #364 walked those sections directly; §5 and §6, which no phase ever touched, hold all 21. So the backlog gap #481 diagnoses is real but is *not* what produced the 0%/78% spread inside one document. **Four of the audit's own claims did not survive the re-run**, and one of them would have caused harm: its recommended fix for the Hegel de-hyphenation (`split_stephanus_de.py:114`) differs from the current regex *only* on the audit's own non-reproducing example, and leaves all five corrupted tokens in place — #125's shape, in a splitter. `pyyaml` likewise is not "required at runtime"; moving it to `[project].dependencies` as implied would have undone a documented lazy-import choice. **None of the 21 is fixed here** — that was the scope call taken on #481 once the corrected numbers were on the table. #505 carries the sequencing constraint that matters next: `CODE_AUDIT_2026-06-10.md` is a second audit of the same shape and must be triaged *before* it is archived, or archiving it performs #481's defect deliberately. **Amended 2026-09-03, before merge**: the triage repeated its own defect one level down. It keyed on bullet syntax, so §2's five-item "Duplication" block — written as a prose paragraph — was neither counted nor annotated, and two of its five still reproduce (`confLabel` byte-identical across two Network components, the `lockedGender` 0.95 heuristic across two Concordance ones) → #507. A third residue the document itself labels "unfiled" at `:337` is now #508: the `ex 3 modis` fix took the audit's lowercase example rather than its class, and `Ex 3 modis` still returns `[('Exod 3', 0.75)]` — latent, since across all 67,728 `lat` chunks every word-collision match carries the citation period. The header's claim that "every finding in §§1–6 was re-run" was also false for §§3–4's 22 pre-struck findings, which carry no `> ` verdict; corrected in place. **23 live, sixteen issues**, not 21 and fourteen. **`CODE_AUDIT_2026-06-10.md` triaged 2026-09-03**, discharging #505's sequencing constraint: **64 findings** (not the "roughly thirty" this plan said), **61 fixed, 3 live** → #509, #510, and one stale source comment corrected in place. Its own status note was materially wrong in the other direction from the July audit's — it names a neighbor/window-scoping deferral as outstanding and says "revisit before adding a second same-language edition of any work", when all four parts of that deferral are done (`store/chunks.py:815-838,783`, `reader/queries.py`); trusting it would have made a closed prerequisite look like a blocker. The 13/13 high-severity strikes all verified individually rather than being carried forward. **Residual recorded 2026-09-04, deliberately unfixed.** The enumeration key is what produced #507, and no `/close-out` text covers it: phase 7's required POPULATION slot forces a denominator and the command that produced it, but not a check that the counting key sees every finding — the July pass filled the slot (83) and was still wrong (88). The June pass compensated by hand, declaring its key and calling the count "a floor rather than a ceiling", which is practice rather than a rule. A triage rule was tested and rejected before this: a RED baseline on a fixture audit (9 findings — 6 bullets plus 3 in a prose block — a "Nothing outstanding" header and one false strike) had **6/6 agents** enumerate the prose block, catch the false strike by running the code, and recommend filing before archiving, so `superpowers:writing-skills`' Iron Law forbade writing it. And the framing that would have made this a skill defect does not hold: **both audits predate the obligation they violate** — `docs: make "record what you find" a standing rule` is `5eb8b91`, 2026-08-01, against audits dated 2026-06-10 and 2026-07-03 — so #481 is not evidence that a rule was ignored, and the eleven rows below are what closing it actually costs. **Amended 2026-09-04, working batch 16: 22 live, not 23, and across fifteen issues, not sixteen.** #494 does not reproduce as a defect — the July audit's `Matth. 5-7` bullet mistook this corpus's chapter–verse separator for a chapter range, and its recommended fix would have unbound 846 correct verse references, making it the **second** harmful recommendation in that document after #496's de-hyphenation. Two of §5's refs findings have now been re-run at close-out depth rather than triage depth, and one of the two evaporated: the argument for re-running a finding before scheduling work on it, not after. See batch 16. |
| 16 | the Latin cite lexicon's two live regex defects | #494, #508 | **backlog** | **First because it is the cheapest verifiable pair in the set**, and the two sit twenty lines apart in one file: `_CITE_RE` at `refs/rules/scripture_cite/lexicon.py:333`, its `(?P<abbr>[A-Z][a-zëæoœ]{1,15})` group at `:342`, the optional-verse group at `:346`, `_AMBIGUOUS_BARE` at `:353`. #494 is that verse-separator class treating a chapter *range* as a verse (`Matth. 5-7` → `Matt 5:7`); #508 is a bare word-collision abbreviation binding at 0.75 (`Ex 3 modis` → `Exod 3`) because the fix that closed the audit's lowercase `ex` example took the example rather than the class. Both are **latent by measurement, not by argument**: #508 found 0 bare matches across all 67,728 `lat` chunks and 0 occurrences of `\bEx\.?\s+\d{1,3}\b` in the 13,657 containing `Ex `, while all 85 genuine `Act.`/`Num.`/`Sap.` cites carry the period. So no corpus churn and no `refs build` obligation unless a fix starts producing rows, and the tests are `scan()` over a synthetic `ChunkInfo`. Runnable as one PR, #508's additive `_AMBIGUOUS_BARE` change before #494's separator change so the second is not rewriting fixtures the first just wrote. One scope fact worth having before starting: **`_AMBIGUOUS_BARE` is imported only by `lat.py`** — `en.py:162`, `de.py:163` and `fr.py:165` each carry their own — so #508's fix is Latin-scoped by construction and does not silently cover the other three languages. **Closed out 2026-09-04 (PR #512), and the row's own framing was half wrong.** "Both live" was true of one. #508 reproduced verbatim and is fixed — but *not* by the mechanism it proposed: `_AMBIGUOUS_BARE` is keyed on abbreviation + ordinal prefix and never consults the period, so adding the collision abbreviations to it would have taken the 21 live `Num.` cites from 0.90 to 0.65 and flipped them `rule_strong` → `rule_weak`, which is exactly what the issue said its fix did not risk. What landed is a `word_collision` ClassVar on `BaseScriptureCiteRule`, downgraded only when the period is absent, with the shared regex untouched and the set empty for de/en/fr. **#494 does not reproduce at all**: the hyphen is the Corpus Thomisticum chapter–verse separator (`lat.py:43`), 846 of 853 live hyphen cites resolve to verses that exist in the target book, and `Matth. 5-7` occurs **0 times** in the corpus — of the 41 distinct `Matth. <c>-<v>` forms it does carry, `Matth. 25-41` cannot be a range in a 28-chapter gospel. Implementing it as filed would have unbound 846 correct verse references, the second harmful recommendation in that audit after #496. It resolves as a **decision, not a fix** (precedent #289, #412). This row also predicted "one PR, #508 first then #494" and "the tests are `scan()` over a synthetic `ChunkInfo`" — both held, and the collision set was measured rather than taken from #508's list: 5 of 174 abbreviations appear as a lowercase word before a number, and two of those five (`Actuum`, `Sapientiae`) turned out to be genuine lowercase cites, not collisions. Live corpus, read-only: 1,246 candidates before and after, 0 changed, so no refs rebuild was owed. |
| 16-bis | the two precision gaps batch 16 uncovered | #511 | **half 2 landed; half 1 → #519** | Both found working #508/#494 and grouped in one issue per #497's precedent — two sub-1% gaps in one rule, neither worth a solo number. (1) 2 of 850 verse-level locators name a verse the target book does not have: `Apoc. 22-27` (Revelation 22 has 21 verses) and `ad Cor. 5-14` (1Cor 5 has 13, while 2Cor 5:14 exists and is what Aquinas is citing). `_base.py:127` builds `target_locator` with no validation. ~~and the binder's `target_chunk_id IS NULL` is then indistinguishable from a deliberate chapter-level cite — two states wearing one NULL~~ — **corrected at close-out: they are not indistinguishable.** `cross_references.target_locator` is persisted and verse-level locators carry a `:`, so one predicate separates them with no schema change: verse-level unbound **2**, chapter-level unbound **355**, verse-level bound 843. That voided the fix #511 chose — "have the binder record *why* it is NULL" would have built what already exists, left the impossible verse still emitted, and closed the issue. (2) `_CITE_RE`'s `[A-Z]` anchor misses the 2 genuine lowercase cites the corpus carries (`actuum 10`, `sapientiae 11-21`) out of ~~10~~ **12** lowercase abbreviation+number occurrences (measured with `_CITE_RE` itself rather than an approximation of it; the two extras are noise, so 2/12 not 2/10); **`re.IGNORECASE` is the wrong fix** and would reopen #508 at scale (`ex 30 affectuum` five times over), so it wants two character classes — relaxed for the ≥4-letter spelled-out genitives, anchored for the short ones. **Ordered after batch 19, not before it**: half 1 is a *disambiguator* for `_AMBIGUOUS_BARE`, not merely a validator, so #493's ambiguity work should consume it rather than duplicate it. Half 2 was found by a test that failed for the wrong reason, which is the only reason it is on the record at all. **Closed out 2026-09-05 — half 2 only (PR #520), and the row's own ordering note is why that is the right split.** This row sits above 17–18 in the table but its text orders it *after* batch 19; the table position is what got read. No harm done, because the dependency runs through half 1 alone: half 2 shipped, and half 1 is re-filed as **#519** with corrected scope, which puts it behind batch 19 where the row always wanted it. **Both halves' explanations needed correcting and neither correction was cosmetic.** Half 2's proposed fix — relax the case anchor — measures **+0 candidates** on its own: `scan` looks the abbrev up verbatim in three capital-keyed tables, so the new spans die at the lexicon miss. The shipped fix folds the spelling once (`canonical_abbr`) instead of mirroring lowercase entries into all three, which also closed a hole the mirroring approach left open — `_AMBIGUOUS_BARE` has 17 entries ≥4 letters, and lowercase `corinthiorum` was being laundered from 0.65/`rule_weak` to 0.9/`rule_strong`. The ≥4 floor is confirmed and now has its reason: `_WORD_COLLISION` is entirely ≤3 letters, so the floor keeps #508's class out by construction. Corpus-wide 1246 → 1248 candidates, 0 lost. Two further defects filed: **#518** (a rule's confidence never updates on an existing row — 22 of 887 Vulgate cites still carry the pre-#52 value) and **#519**. |
| 17 | the codegen that crashes on a backslash | #503 | **backlog** | `scripts/generate_author_artifacts.py:387,400` passes generated code as an `re.sub` **replacement**, so any backslash in generated output is parsed as a template escape and `make generate-authors` dies with a `re` error naming the pattern rather than the input; `:417-445` then writes its four files one at a time, so the raise leaves `corpus_registry.py` rewritten and the other three not. Second because the fix is bounded to one module and the issue states its own test — a block containing `\d` round-trips byte-identically — and because `scripts/**` is coverage-excluded, so this PR has no coverage gate at all. Not merely tidy: CLAUDE.md requires `make generate-authors` after **any** ingest, so a partial-write failure sits directly in front of batch 20's operator pass. Both halves are small enough to be one PR (a lambda replacement; three writes moved below three computations). **Closed out 2026-09-04 (PR #513), and it is the first row in this run whose issue needed no correction to its `## Hypothesis`** — both proposed fixes were verified to do what the issue said before either was written, which after #494 and #508 is worth recording as the contrast rather than assuming. Two refinements came out of phase 1 and are on the issue. (a) The corruption is worse in kind than the issue's "narrower": `\d` and `\1` raise, but `\\` collapses and **`\g<0>` re-injects the region's entire previous text**, because the pattern's group 0 *is* the region — a second `--write` would double it. The audit's original "escape-processing → corruption" was right about the kind, the triage's 2026-09-03 annotation was right about the reach, and neither was right alone; both are corrected in the audit doc, along with its "three artifact files" (four). (b) **A same-bytes rewrite is invisible to a hash**, and the first attempt to demonstrate the partial write reported all four files `untouched` — the manifest is in sync, so `write_text` wrote identical bytes. The defect only shows if the first file's region is staled first; a hash-only check would have produced a false NOT-REPRODUCED on a live defect. The row's own prediction held: one PR, no coverage gate (`diff coverage: no changes under src/minerva/, web/src/`, since `scripts/**` is excluded), so the six tests are the entire safety story. Both populations were counted rather than assumed: 4 non-literal `.sub()` replacement sites (2 lambdas, 1 literal table, 1 this defect) and 2 of 40 scripts writing more than one file, the other writing independent files. Deliberately scoped out and recorded in `apply_writes`'s docstring rather than filed: the crash-between-the-four-writes window, because a staged `.tmp` in a checked-in tree that `make check` then compares is a worse failure than the window. |
| 18 | the two consolidations that were declared done | #509, #507 | **backlog** | Pairs the two *the sweep missed one* findings from opposite ends of the stack — batch 15's own defect shape, one level down. #509: a fourth `_roman_to_int` at `corpus/split_spinoza_ethica.py:58`, because the consolidation swept `sources/` (three parsers import `sources/_roman.py` now) and never reached `corpus/`, where the splitters are; the survivor is the copy carrying the exact garbage-tolerant bug the shared module's docstring says it was written to remove (`"DEMONSTRATIO"` → 1, `"XZ"` → 10). #507: `confLabel` byte-identical in `Network/components/Header.tsx:25-28` and `NetworkFiltersBar.tsx:61-64`, and the `lockedGender` 0.95 heuristic in `Concordance/components/FilterRail.tsx:65-72` and `LemmaIdentityCard.tsx:29-36`. All four sites are pure functions and both fixes are straight extractions against existing tests; neither touches the DB. Grouped by *cost and shape*, not by subsystem — they share no file, and the row says so rather than inventing a theme. **#509 lands before batch 20**: it edits call sites in `split_spinoza_ethica.py` while #497 edits that same file's parser branch at `:95-98`, and doing the latent call-site fix first keeps the parser PR's diff about the parser. Both latent by their own measurement — 0 of 1,522 live Spinoza chunks carry a bad locator, and `gh search issues` returns nothing for either frontend helper name. **Closed out 2026-09-04 (PR #514). The row's "four pure functions, straight extractions" premise was half wrong, and the wrong half was a live defect.** #509 held up and grew two refinements: the *reachable* input is arabic, not garbage (`_LABEL_RE` is `([IVXLC]+|\d+)?` and every digit is outside the Roman alphabet, so "PROPOSITIO 14" scored 0), and that 0 is falsy — so `if cur_prop` read it as "no proposition yet" and the demonstration anchored to the part, `E I, Dem.` instead of `E I, P14 Dem.`. The apparatus detached, not just the number. Found by the RED test, not by reading. Population counted rather than assumed: **7** Roman-numeral conversion sites in the tree, not the four the issue implies, and exactly 1 tolerant. #507's `confLabel` was the straight hoist it looked like. **`lockedGender` was not duplication at all**: the identity card read the API's count-descending buckets and took the true maximum, the rail read them re-sorted into canonical Masc/Fem/Neut order and scored whichever came *first* against the 95% threshold, and both are handed the same `data()` object — so `ratio` (Fem 17,619 / Masc 50) was locked "Fem" by the card and shown as a multi-gender chooser by the rail, in one view. Corpus-wide **1,833 of 3,653 locked lemma×lang pairs (50.2%) disagreed** (deu 605, lat 579, grc 386, fra 262, ara 1). Halted for a go/no-go because fixing it is user-visible and the issue asked only for an extraction; decision was extract **and** fix, with the shared helper taking the max by count so no caller can reintroduce the split. Three related wordings claimed an exclusivity the threshold never asserted ("single attested", "only attested gender", and the card's own file header) and now report the measured share. **Two of the four assertions in `LemmaIdentityCard.test.tsx` were negative** and would have passed unconditionally once the wording changed — re-pointed here rather than left as checks that validate nothing. Live corpus: the five real `ethica_ll_*.html` sources re-split to 925 chunks before and after, **0 positional differences**, so no re-ingest was owed. One near-miss worth keeping: the first disagreement sweep grouped on `chunk_lemmas.lang` and got 1,896 of 3,760, but that column is a **sparse override** (NULL for 99.96% of rows, meaning "same as the chunk") — migration 0032 names the `COALESCE(cl.lang, chunks.lang)` the readers use, and re-running that way produced the figures above. Nothing filed: the NULL column looked like a finding and was dismissed on `aggregate.py:132` plus two pinning tests. |
| 19 | refs coverage and target identity: measure, then decide | ~~#492~~, ~~#493~~ | **landed (PR #524) — claims 1 and 2 split out** | The first row whose deliverable is a **query, not a patch**, and both issues say so in their own hypotheses. #492: `embed-verify` Pass A resolves work-level rule targets through `in_corpus_work_id` against editions only, so a target the corpus holds only in translation never binds — two defensible readings (deliberate and correct, or deliberate and too broad, which is the `_CONF_AMBIGUOUS` shape already used in `scripture_cite/lexicon.py`), and the count of translation-only rule targets is what decides between them. Do not change the join before that number exists. #493: three refs/rules gaps of different kinds — a missing `new_testament` module and a missing `descartes`→`hobbes` counterpart are bounded coverage work, and the bidirectional obligation applies (adding a target means updating existing authors' rules with it) — while "targets are free-text title literals" is the one whose audit-proposed fix is wrong in #125's way: `works.id` is reassigned by `index --reset`, so an integer id is *less* stable than a title, not more. A corpus slug plus a stable work key is the shape; the manifest is where it would live. Placed after the cheap rows because the two counts are cheap, and before batch 20 because their answers can change what that batch has to preserve. **The row is not "todo" until those two counts exist.** **Closed out 2026-09-06 (PR #524) — and the counts moved two of the three claims out of this row.** The row's own instruction held: it said the deliverable was a query and that the row was not `todo` until the two counts existed. They now do, and the counting is what changed the shape. **#492 resolves as a decision, not a fix** (precedent #289, #412, #494): exactly **1 of 160** in-corpus rule targets is translation-only, and it is not a work the corpus holds only in translation — it is Kant's KrV, which the corpus holds **twice** (work 741, the Guyer/Wood translation, and work 733, `Kritik der reinen Vernunft`, with edition text and no target naming it). Its live cost is **0 rows**: all 61 `cross_references` at that target have `quoted_phrase IS NULL`, and Pass A's SELECT requires a non-NULL one, so the editions-only branch is never entered for it. Reading 2 — the `_CONF_AMBIGUOUS` fallback — rests on "there is no alternative text to prefer", and there is one; building it would have scored German and Latin KrV quotations against English prose while the German original sat unreferenced. **#493 split three ways.** Claim 2 reproduced verbatim and its *hypothesis* did not: Hobbes is named **0 times** in 3,312 Descartes chunks, so the `AuthorMentionRule` the issue implies would fire zero times — he is the `speaker` on 51 Third-Objections chunks, and the true edge is the 31 untagged `Obj. III` replies, needing a `speaker` field on `ChunkInfo` that does not exist. Re-filed as **#522**. Claim 1 reproduced and understates itself sixfold: `_rules_for_author` keys on the author string, and the NT is in the corpus under **six** author names (47,667 chunks), so one `new_testament.py` covers **16.7%**; 19 of 48 authors have no module at all, 53.3% of chunks. Re-filed as **#521**. Only claim 3 shipped, and its drift is not in the rules files: 1 latent miss there (Gobineau's *Essai*, held as four volume-suffixed works, rule never fires), against **4 live misses in migration 0012's `_OUT_OF_CORPUS_SEED`** — Cicero targets that miss on capitalization alone, `'Tusculanae disputationes'` against `'Tusculanae Disputationes'` by one letter, in a seed whose own comment says it exists "without typo drift on day one". Fixed by folding case/accent/word-division in `ensure_target` (declining on ambiguity: 0 collisions across all 866 works) plus migration 0035 for the existing rows: **160 → 164 linked**, exactly the four predicted, idempotent, `foreign_key_check` clean. The audit's "resolve via slugs/IDs" and the issue's counter-proposal both aimed at identity; the measured defect was casing, which needs neither. |
| 19-bis | the verse-existence check batch 16-bis could not take | #519 | **backlog** | **Here rather than at 16-bis because the dependency runs the other way round than the defect's size suggests.** As a validator it is worth almost nothing — 2 impossible locators in 850 (0.24%), both producing an unbound row rather than a wrong edge. As a *disambiguator* it is the missing input to #493 directly above: `ad Cor. 5-14` is emitted as `1Cor 5:14` because bare `Cor` defaults to 1 Corinthians, 1Cor 5 has 13 verses, and 2Cor 5:14 exists and is what Aquinas quotes (*Caritas enim Christi urget nos*). So batch 19 should consume it, not duplicate it. Filed at close-out of 16-bis after that row's own proposed fix was voided — `cross_references.target_locator` is persisted, so "record why `target_chunk_id` is NULL" builds a distinction that already exists. **The open question is where the canon comes from, and #519 declines to pick on the next author's behalf:** (A) a DB lookup in the rule, smallest diff, but it breaks the documented "content-pure, no DB state" property that makes rules testable without a corpus — and every existing rule test would keep passing while it quietly stopped being true; (B) a committed verse-count artifact plus a drift gate, i.e. #292's baseline-pinned pattern, which keeps the property and costs a gate. `locations._BCV_BOOKS` is `(name, ordinal, abbr)` and carries no counts, so there is nothing to extend. |
| 19-ter | the NT coverage claim, at its real size | #521 | **backlog** | Split out of #493 claim 1 at close-out of batch 19, because the fix the issue implies is not the fix the corpus needs. `_rules_for_author` derives the module from `author.lower().replace(" ", "_")`, and the New Testament is in the corpus under **six** author names totalling 47,667 chunks, so `new_testament.py` reaches 7,939 of them — **16.7%**, in Greek only, while the Vulgate, KJV, Sacy and both Luthers quote the OT on the same verses in four other languages. The wider figure is 19 of 48 authors with no module, 227,658 of 426,969 chunks (**53.3%**), nine of them scripture corpora accounting for 225,120. `Aesop` and `Theognis` are *not* in that count — both ship a module declaring `RULES = ()`, which is the shape the presocratic fragment sets (782 chunks, Empedocles through Zeno of Elea) should almost certainly take too, and taking it would remove them from the number rather than leave them reading as unmet obligation. The first decision is structural, not about rule content: an author-alias layer in `_rules_for_author` (smallest surface, but it touches the function every author passes through and interacts with #287's memoized per-author fingerprint) against six modules importing one shared tuple (no core change, six files kept in step by hand, and the seventh scripture edition silently reopens it). **Carries an operator window either way** — 47,667 chunks means snapshot, `refs build`, then embed-verify *and* llm-verify. Corrects #493's "Every other in-corpus author with citing behaviour has one", which is false as measured and made the fix look like one missing file. |
| 19-quater | the descartes→hobbes edge, as the rule it actually is | #522 | **backlog** | Split out of #493 claim 2 at close-out of batch 19. The gap is real — `hobbes.py` targets Descartes twice and `descartes.py` names Hobbes only in a docstring — but **Hobbes appears 0 times in 3,312 Descartes chunks**, so a mention rule mirroring `hobbes_descartes_eng` would fire zero times and be indistinguishable from a working one, because nothing gates a rule that matches nothing. He is present structurally: `speaker='Hobbes'` on 51 `block_type='objection'` chunks, and the Third Objections are the one set printed objection-and-reply alternating, so there is no `Rép. III` — Descartes's replies are the **31 untagged chunks interleaved inside `Obj. III`**, and those are the ones that carry the edge. The 51 must not: they are Hobbes's words hosted in the Descartes corpus, a line `descartes.py`'s own docstring already draws. Prerequisite in the shared core: `ChunkInfo` is `(chunk_id, author, work, lang, section, text)` and the runner's SELECT reads the same six, though `chunks_full` already exposes `speaker`. So it is a field on the input every one of the 27 authors' rules receives, not the rules-file edit #493 scoped. Precedent for the shape is `aquinas.py`'s `_COMMENTARY_TARGETS` rule, structural on `chunk.work`. **Operator window**: a new rule changes `descartes`'s fingerprint, rescanning all 3,312 chunks and writing new rows — snapshot, then embed-verify *and* llm-verify. |
| 19-quinquies | the naming layer refs does not use | #523 | **backlog** | Found at close-out of batch 19, checking #493's proposed fix against the repo before implementing it. `work_aliases` (migration 0025) is a code-owned naming layer re-materialized from `authors/work_aliases.py` on every index run and keyed on the natural `(author, works.title)` pair — for the same #193 reason #493 gives for rejecting the audit's slugs/IDs proposal. `ensure_target` does not consult it, so two mechanisms answer "what work does this name mean?" and only `detect_work` can reach the better one. **Filed with a zero numerator and says so**: 0 of the 25 unlinked non-`*` targets would resolve through it today, and the table holds 14 rows over 8 keys. Two things to measure before writing the fallback, neither obvious: an alias can legitimately name several works (`Das Kapital` is an alias of 781/782/783), so the decline-on-ambiguity rule buys less than the row count suggests; and migration 0025 states the table is detection-only, so wiring `refs` in widens a contract that should be edited rather than quietly falsified. Related and larger, deliberately not settled there: `nietzsche.py:562` targets Gobineau's *Essai*, which the corpus holds as four volume-suffixed works — a work-level target meaning "this four-volume set" has no representation at all, and an alias cannot express it either. Latent: 0 Nietzsche chunks name Gobineau. |
| 20 | the splitters that fail silently, as one operator window | ~~#495~~, ~~#496~~, ~~#497~~, ~~#537~~, ~~#538~~, ~~#539~~, ~~#541~~, #542, ~~#543~~, ~~#545~~, #554, ~~#556~~, #561 | **code complete; #542 partial (→#554), window outstanding** | All three live in `src/minerva/corpus/split_*.py` and all three change parser **output**, which is why they are one row and one window rather than three passes paid three times: `section` feeds `chunk_id`, so a change to what a splitter emits churns every id after it (batch 4-op's argument, and the 17-stripped → 745-churned measurement behind it). #495: `split_kant.py:31-32`'s A/B page-marker branch accepts `[ivxlcdm]{1,8}` — any string over that alphabet, numeral or not — under `re.IGNORECASE`, so a line reading `Bild` is consumed as a page marker; the fix is a real roman-numeral pattern and dropping the case-fold on that branch, since Kant's prefaces number in lowercase roman and the body in arabic. #496: `split_hegel_pr_de.py:71`'s `_clean_ocr` runs `re.sub(r"-\s+", "", s)`, which fuses suspended compounds (`An- und` → `Anund`), and **the audit's recommended fix does not fix it** — it differs from the line as written only on the audit's own non-reproducing example; correction already on the issue and in batch 15's row. #497 is the pair of silent fallbacks: `split_spinoza_ethica.py:95-98` catches bare `Exception` around the `lxml` builder and falls back to `html.parser`, which the file's own comment says yields 90 KB pseudo-paragraphs (and `lxml` is declared only under the `hegel` extra, so an install that omits it takes the lossy branch with no diagnostic), and `split_descartes.py:119-123` slices each section from the **first** heading match, so a source carrying a TOC captures TOC text as body — that half **unmeasured on purpose**, with step 1 being to drive the splitter over each raw source rather than to patch the slice. The PRs can land as code plus tests with the operator pass batched once, the way 4-op was run: snapshot, re-ingest the affected corpora, refs rebuild, embed pass, and the churn measured positionally rather than joined on `section`. **Widened 2026-09-11 from three issues to ten.** The #533/#534 page-furniture branch left seven more defects in the same three files and none had a row; they fold in here rather than taking a batch of their own, because every one of them changes what a splitter *emits* and the window is the whole cost. Verified against `main` at `7506124` while placing them, not taken from the issue bodies. #542: `_is_editorial_heading` has four call sites and **only `split_paragraphic.py:374-398` stopped deleting on a match** — it tags the body `block_type="editorial"` and keeps it, which is what #534 was for; `split_kant.py:118` still drops the heading and `split_zeno.py:154` still `continue`s the entire page, so the fix #534 shipped is live in one place of three. #537 is the same site read twelve lines further: on an editorial heading `split_kant.py:112-124` flushes, sets `current_heading = None` and continues, so the editorial *body* survives under a null heading — the label is discarded and the prose is attributed to Kant, which is strictly worse than either dropping it or tagging it. #495 is a third defect in that same function, so `split_kant`'s A/B branch is opened once for all three. #539, #541 and #538 are one function — `split_trailing_notes` at `page_furniture.py:85` — with a missed marker shape, note text dropped when `_emit` rejects it, and an unreachable guard; there is no version of this where it is worth opening three times. **Two ordering constraints, and both are the kind that only hurt if discovered late.** #543 is the **read** side: `_PARAGRAPH_RE` at `locations.py:346` is `^\s*([§¶])\s*(\d+)([a-z]?)\s*$`, which cannot match the `¶N.note` siblings #539/#541 will produce more of, so landing the writers without it mints chunks that are stored and readable but carry no parsed locator and no term occurrences — a silent hole that looks like nothing at all until someone searches for a note. And **#545 goes first**, before any of it: `scripts/repair_stale_xrefs.py` is the tool that cleans up after exactly this window, and its `_ACCEPTED_WIDE_SNAPSHOT_RATIO = 0.6` exemption (`:61`, `:88`) cannot distinguish the accepted wide-snapshot population from a span that has **shifted** because text moved upstream of it — which is precisely what a page-furniture pass does to a chunk whose `chunk_id` survives. Two Hegel rows survived the last window for that reason. Running this one with the repair tool in its current state repeats that, and the residue is invisible to `audit_invariants.py`'s count because the count goes *down*. **Worked 2026-09-11, and two of the ten did not survive contact.** #545 landed first as PR #553 — its proposed containment test would have deleted 9 correct rows, so the discriminator changed before implementation. **#495 is closed as accepted, not fixed**: implementing its recommended pattern was measured to break 14 *real* A/B markers whose capital `I` had been OCR'd as lowercase `l` (`BXXVl`, `AVll`, `BXlX`), costing 12 churned `chunk_id`s in *Critique of Pure Reason* — and the defect it reports cannot occur, because `split_by_kant_ab` is reached by exactly one work, Guyer/Wood's **English** *Critique of Pure Reason*, while the 14 German Kant works go through `split_zeno`. A German word never reaches the pattern that eats it. The demangle-then-validate alternative was measured too and rejects `Bild` while still accepting `All`, `Bill`, `Ax`, `Am`, `Ad` — it fixes the impossible case and keeps the possible ones. A guard test pins the 14 damaged forms so the next attempt fails loudly. #542's fourth call site is split out as **#554**: `corpus_extract.py:282` drops editorial EPUB spine items during *extraction*, before any chunk exists, so tagging needs the return type to carry per-part metadata — more scope than this batch, and it also hides an undecided `break` that abandons the rest of the spine. The lesson the row should carry forward: **every remaining issue here was filed from reading the code, and two of the first three were wrong about what the code does.** Measure the call site against the corpus before writing the fix, not after. **#543 and #556 landed together**, and #543's *location* was wrong too: the gate is `_HEGEL_SECTION_RE` in `glossary_import.py`, not `_PARAGRAPH_RE` in `locations.py`, which is only the last resort and never sees these strings — widening the named pattern would have measured zero improvement. #556 came out of the same sweep: `_section_payload` documents "returns None when no parser matches" and its caller has no handler, but `format_sort_key` sat inside the same `try`, so a section a parser *accepted* and the encoder *rejected* escaped as an exception and aborted the whole import. One chunk corpus-wide does it. **Method note for whoever works the rest of this row**: measure through `_section_payload`, never `locations.parse_section` — doing the latter produced a phantom 88,590-chunk defect that only reading the caller caught. **The `split_trailing_notes` trio landed together**, and two more proposed fixes did not survive contact. #541's — re-append a rejected note to the body — makes the *combined* text bibliography-shaped, so `_emit` then refuses the body as well and the fix loses more than the defect did; the working fix is the one the issue's own Hypothesis names, exempting `block_type="note"` from `_looks_like_bibliography`, because a footnote citing `SURNAME, FIRSTNAME. Title. City, Year.` has that shape by definition. #538's guard was **kept, not deleted**: it is genuinely dead (True branch reached 0 times corpus-wide) but #539 loosens both regexes that make it dead *in the same change*, and deleting a guard in the commit that undermines its premise is the wrong order. #539's own rate was ~8x overstated — its sample of 8 gave 37%, the full 294 refusals give 4.4% (2 forward-glued + 11 corrupted sentinel). Net effect, positionally aligned: **+12 chunks, 34 changed of 11,525 (0.30%), all in `hegel`** — `split_trailing_notes` is reached by exactly one work, all 594 chunks of *Lectures on the Philosophy of World History*, which is also #540's re-source target. **#496 and #497 closed the code work.** #496 needed *both* guards, not either: the audit's recommended `(\w)-\s+(\w)` does not stop a suspended compound fusing, and the conjunction test alone leaves a spaced dash silently eaten — the issue measured the first and missed the second. The rule was derived rather than guessed: over `pr_de_zusaetze.txt`, 747 hyphen-plus-whitespace occurrences, 742 ordinary continuations, 5 followed by a conjunction, and those 5 *are* the corrupted tokens. **#497's second half does not reproduce**: driven over every Descartes source against all three section tables, no section pattern matches more than once, so `pat.search`'s first match is its only match and there is no TOC to capture. That half was left unmeasured on purpose by the issue and is now answered rather than deferred. A near-miss worth carrying: `LIKE '%Anund%'` reported the fusion in 80 chunks across 10 files, but almost all were `Anundfürsichsein` — Hegel's genuine *An-und-für-sich-sein*. Substring matching turned a real philosophical compound into a phantom defect; word boundaries drop it to 4. #561 was filed from the same inspection (inter-word spaces lost in 143 chunks across twelve files) and belongs to this row by theme, not by cause. |
| 20-bis | the two corpora the window cannot fix by re-chunking | ~~#540~~, ~~#535~~, ~~#557~~ | **row complete — all three landed** | Riders on batch 20's operator pass rather than a batch of their own — but **neither is a splitter defect**, so nothing in batch 20 fixes them and they must not be assumed along for the ride. #540: *Lectures on the Philosophy of World History* is pervasively OCR-corrupted, 45% of chunks carrying a stray capital mid-word and 31% a tilde — **closed 2026-09-12 by the re-OCR in PR #565**, which registered no closing link and was closed by hand afterwards, one of the three silent failure modes CLAUDE.md names. #535: De Cive's 18 Latin chunks are long-s misreads (`triwmph`, `Cbrifti`, `Damel`) at one chunk per chapter, up to 71,878 chars — so they fail the length gate *and* the text gate, and re-chunking alone would fix the first while leaving the second. Both need **sourcing** work before any re-ingest helps: a clean edition, or a cleaning script of the `scripts/clean-*-chrome.py` family. The corpus-quality memo's warning applies directly — long-s false positives are a known trap there — so measure the misread population before writing any substitution table, and do not let the 45%/31% figures stand in for that measurement. Placed here so whoever opens the window knows the choice exists and is theirs: doing these inside it costs one window, doing them later costs two. **#557 joined this row 2026-09-11** and fits its shape exactly: `Lam 3:7` is missing from the French Sacy edition, its text filed under `Lam 3:711` because the verse's own opening `Il` was read as `11` and absorbed into the number — plus 9 more verses where `Il`/`Ils` survived as `ll`/`lls` in the text with the numbering intact. Ten verses, one OCR confusion, two shapes. It looked like a one-line data edit and is not: `data/*` is gitignored, so `sacy/raw_fra/sacy.xml` is untracked, and an edit there reaches no PR, no CI and no other checkout and dies at the next re-download — it needs a `scripts/clean-*.py` pass or a re-source. **Two detectors are needed, not one**: the `verse > 200` range check finds the numbering shape and is blind to the text shape, and `^lls?\s` the reverse. Two dead ends recorded on the issue so nobody re-walks them — the 79 three-digit verse numbers are almost all Psalm 118, which genuinely has 176 verses, and the "ends in 11 + starts lowercase" signature is 47/48 ordinary Sacy continuations.  **#535 and #557 landed together 2026-09-12 as PR #573**, and the row's own warning — that these need *sourcing* work, not re-chunking — is what the close-out confirmed. #535 was re-sourced rather than repaired: Molesworth's 1839 *Opera Latina* reprints both Latin works in roman type, so the long-s problem is not fixed but absent. De Cive 55.3% → 86.0% vocabulary hit, Leviathan 71.0% → 87.0%, 65 chunks → 1,556, longest 127,001 → 5,976 chars, all 47 + 18 chapters recovered. The row's instruction to measure the misread population before writing a substitution table was followed and then made moot — no substitution table exists, because the edition changed instead. **Three things the row did not anticipate.** (1) The re-source *caused* a regression the row could not have known about: Molesworth cites scripture in the 19th-century convention (`1 Cor. ix. 9`) where the 1668 printing used Arabic chapters (`Cor. 9`), and the shared `_CITE_RE` matched none of them — 276 Vulgate cross-references fell to 4. Fixed with a sibling rule; the result is better than restored (298 → 482 rows, and 3 → 433 bound to an actual target chunk, because Molesworth prints the verse numbers the old OCR had eaten). **The lesson for any future re-source: it changes citation formatting, and the refs rules are keyed to the old formatting.** Count the cross-references before and after, or the loss is silent. (2) `scripts/clean-hobbes-latin-runon.py`, a documented step of this very pipeline, **deleted 101,209 characters of Leviathan — 11% of the file** when run against the new source, because its splitter is tuned to long-s damage that no longer exists. Caught by diffing before and after, by no gate. Deleted in the PR. Whoever re-sources anything should assume the same of any `clean-*.py` script attached to the corpus being replaced. (3) Both Hobbes Latin works had to leave `granularity.known_coarse`, and the hobbes count band had to move 3,633 → 5,123 — the stale-entry check fired exactly as CLAUDE.md says it does. #557 shipped as `scripts/clean-sacy-fra.py` with both detectors the row names; all ten verses repaired, idempotent, `Lam 3:7` present with its subject restored. **Four findings filed from the work**, none of which has a row elsewhere: #574 (marginal gloss debris surviving in 7.8% / 4.1% of body lines — the cost Molesworth's two-column page charges in exchange for the long-s fix, and a general stripper was tried and thrown away for cutting real body words), #575 (the *Appendix ad Leviathan*, Hobbes's own three-chapter 1668 addition, sits in the source volume uningested — deliberate, to keep the before/after comparable), #576 and #577 (both refs-coverage gaps found by the sibling-rule survey; they belong with row 19's #521 by shape, not here). **Correction, 2026-09-13:** a previous revision of this row said "#540 outstanding". It was already closed when that was written — by hand at 19:04 on 2026-09-12, after PR #565's re-OCR merged at 16:10 without registering a closing link. The row is complete. |
| 20-ter | the vocabulary the window would write unchecked | #536 | **backlog** | **Before batch 20, not after** — batch 4's precedent exactly: land the gate, then change the data. `block_type` is written by the splitters batch 20 rewrites and is unenforced in three places at once: `scripts/check_api_types.py`, the TS declaration at `web/src/api/types/reader.ts:19` (which names `body` and `blockquote`, **neither of which the database has**), and the `tei.py` writer. So the vocabulary has already drifted with nothing to notice, which is the argument: a window that adds `editorial` and note siblings to a field no layer validates drifts it again, and by construction the drift produces no error anywhere. Baseline-pin it in the shape this repo already uses for the granularity gate — the values currently in the database become a hand-edited policy file, the measurement is generated, and the policy is never regenerated from the thing it governs. Cheap, and its value is entirely in the ordering; landed after the window it is bookkeeping. |
| 21 | the registry's silent defaults, and the guards that pass when the source drifts | #498, #499 | **backlog** | Grouped because both are the audit's §8 theme 1 — silence is the pipeline's failure mode — on the **input** side, and each has one mechanical half and one half that needs a call. #498: an un-overridden work defaults to Hegel, a duplicate filename is last-wins in `filename_index`, an unknown corpus id becomes `paragraph`/`eng`. Raising on the duplicate is three lines; making `corpus`/`author` required touches every `CorpusWork(...)` literal, so count them before committing; raising on an unknown corpus id is right in principle but may break a legitimate state during a new-author ingest, which is what makes `strict=` (or raising only outside ingest) possibly the honest shape. #499: `if m is None: raise` on a missing Gutenberg `Language` header — check a couple of the `_DOWNLOADS` ids first, since those defaults were placeholders once — and absolute line offsets into live archive.org OCR replaced by content anchors that raise when not found, which is the pattern `_download.fetch_bytes_with_retry` already uses for the parking-page guard (`min_bytes` / `reject_markers`): assert something about the content, not about a position in it. After batch 20 because both change what an ingest **rejects**, and a new rejection firing in the middle of that batch's operator pass is the worst place to find out. |
| 22 | the duplication clusters the consolidation pass left | #501 | **backlog** | Alone, because the issue is explicit that its two halves must not be one PR, and because the gate that decides them is Sonar's duplication rating (≤3% on new code, no local equivalent) rather than coverage. Half one: extract `perseus/_zeno.py` (fetch + BFS + link filtering) from the five zeno crawlers and fix the broad `except Exception` **in the shared copy** — that is the whole point of extracting it — verifying by re-running one crawler against a known subtree and comparing the file list. `perseus/**` is coverage-excluded, so this half faces duplication and reliability only. Half two: a shared chunk-emit helper plus a `make_verse_chunk` factory. The *helper* is already shared (`_make_chunk_id` at `src/minerva/tei.py:136`, imported by 13 splitters); what is duplicated is the call pattern around it, which makes this higher-risk than it reads — `section` feeds `chunk_id`, so the only acceptable outcome is a byte-identical `chunks.jsonl` before and after, and that diff **is** the test. **Ordered after batch 20 for exactly that reason**: a byte-identical baseline taken while three splitters are still changing what they emit is a baseline against a moving target. |
| 23 | the frontend's third fetch idiom | #510 | **backlog** | The largest frontend item left, and the only one in the set that is behavioural rather than an extraction: 9 files on `useAbortableFetch`, 11 `createResource` uses, and the `_retry` synthetic-key hack still at `Concordance/components/IndexPage.tsx:623`, fed by a local `retryKey` signal at `:598` and re-exported at `:720`. The convergence's shared-plumbing half already landed — `ApiError { status }` at `api/client.ts:9-15`, one shared `qs()` at `:29` — so what is left is the half with call-site semantics to preserve, which is why it gets deferred by every batch that touches the area and recorded by none. **`retryKey` is the finish-line marker**: the July audit's dead-code sweep explicitly retained it ("used by concordance refetch", `docs/CODE_AUDIT_2026-07-03.md:209`), so the item is done when deleting it is safe. The Reader hooks' hand-rolled AbortControllers are the third idiom and are **assessed separately rather than converged by default** — several were touched by #481-era fixes (`useWordLookup.tsx:171-172` aborts both controllers in `onCleanup`) and may be deliberate. Gate to watch is duplication, not coverage. |
| 24 | model provenance, not just a pin | #500, ~~#530~~, ~~#531~~ | **syntax half landed; #500 outstanding** | Alone because half of it is a design decision the audit did not take. The embedding model, the spaCy models and Stanza all load with no `revision=`, so an upstream update silently re-encodes into a different vector space underneath stored embeddings. Pinning is the easy half, and **the issue's own warning is that a pin nobody bumps is a different failure** — stuck on stale weights. The useful half is detection: `embeddings` carries no record of which model produced it, while `bump_embedding_generation` already exists in `store/embeddings.py` as this repo's idiom for "these vectors are no longer comparable", so storing model name plus revision beside the generation and bumping on mismatch makes a model change self-detecting instead of requiring the pin to be remembered. Late in the order because it is the only item whose own fix can trigger a full re-encode, and because nothing else in the set depends on it. **Widened 2026-09-11 to three issues.** #530 and #531 are the same defect on the syntax side and had no row. #531: `chunk_syntax_state.parser` is **written but never read**, so 70 trees are still `stanza-de-1.13.0` under an installed 1.14.0 — the column that exists to detect this exact drift is the column nothing queries, which is a sharper version of #500's gap rather than a different one. #530 is its user-visible half: Stanza's model cache is keyed on the stanza version, so the 1.14.0 bump orphaned the German model and all three layers that could report it — `syntax/parse.py`, `http/serve.py`, `web/src/Syntax/loadError.ts` — stay silent, surfacing to the user as a 500. Together the row stops being "pin the models" and becomes one sentence: **record which model produced a stored artefact, and check it before trusting the artefact.** `embeddings` has no such column; `chunk_syntax_state` has one and ignores it. The second half is nearly free because the write already happens, which is an argument for doing #531 first and letting it establish the read-side idiom that #500 then copies. **#531 and #530 landed 2026-09-11.** #531 was exactly as described — 70 rows at `stanza-de-1.13.0` against an installed 1.14.0, and `load_parse` asking `SELECT 1` — but fixing it needed a second site the issue does not name: `syntax_cmd`'s selection joined on `s.chunk_id IS NULL`, so without it `syntax parse` would keep reporting "nothing to do" while serving stale trees, against its own docstring's offer to help "reparse after a model upgrade". **A trap worth recording**: passing a NULL parser id into `s.parser IS NOT ?` selects *every parsed row*, because `IS NOT NULL` is true for all of them — the null-safe operator inverts the intended meaning, so the clause has to be dropped rather than parameterised when Stanza is absent. **#530's third layer was a wrong call**: the issue says "all three layers that could report it stay silent", but `web/src/Syntax/loadError.ts` is silent *deliberately* and says so — a 5xx keeps generic wording because "reporting '502 Bad Gateway' where the reason goes would say something false about the text" (#235). Fixing that layer would have undone a considered decision. The two real layers are `warm_pipeline` swallowing the exception and `_start_syntax_warmup` printing only on success; the failure now names the exception and the remedy at startup, where it is cheap. |
| 25 | the tooling invariants and the dead API surface | #502, #504 | **backlog** | Grouped because both are decisions about what to keep, and both take a rename-or-delete shape that breaks someone's muscle memory once. #502: no `make post-ingest` target for the documented post-ingest sequence, no test that `INGEST_ID_TO_CORPUS` stays in sync with the registry — the check that will not rot is "every registered ingest source id either equals its corpus slug or has an explicit entry", derived from the registry rather than three hand-written assertions — and `make test` runs only the frontend, a naming trap for which the audit picked neither defensible fix. Prefer `test` → `test-web` plus a `test` that runs both; documenting the trap does not fix it. #504: five GET routes with no frontend caller, and `minerva/server.py` still a 67-line re-export shim with nine importers. The routes are unauthenticated local GETs, so "no frontend caller" is close to "no caller" — but `/api/terms` and `/api/terms/by_chunk/:id` are what an operator reaches for from `curl`, so the call is delete-with-fixtures-and-`api/types/terms.ts` or keep-and-record-why, not silence. `server.py`'s nine importers migrate to `minerva.http.*` in the same PR as the deletion: a deleted file counts as changed lines for the new-code gate, so a half-migrated tree pays that gate twice. |
| 26 | `scripts/` and docs housekeeping | #505 | **backlog** | Last, and last by its own sequencing constraint — which is now discharged. `scripts/` documents 4 of 40 with no `oneoff/` partition, and a hand-maintained list covering 10% is worse than none because it reads as complete, so the issue prefers generating the index from each script's module docstring (the codegen discipline the audit's §8 credits for why only two drift channels ever existed). Four documents the audit called archivable are still in `docs/`: three of them — `orthography-normalization-plan.md`, `aquinas_cite_survey.md`, `corpus-quality-audit.md` — are asserted settled by #505, and **that assertion is the one thing to check before `git mv`**, because "settled" is exactly what the July audit's own status header claimed while 23 findings were live. The fourth was the blocker: archiving `CODE_AUDIT_2026-06-10.md` before triage would have performed #481's defect deliberately. **Triaged 2026-09-03** — 64 findings, 61 fixed, 3 live → #509, #510 and one stale source comment corrected in place — so nothing now blocks the move. **Decided 2026-10-06: generated index + archive 3.** `docs/SCRIPTS.md` is now generated by `scripts/generate_scripts_index.py` from each script's docstring. Every script carries a `Role:` line (`workflow` or `oneoff`), and `make check-scripts-index` runs in `make check`. No files moved, and there is no `scripts/oneoff/`. Two of this row's claims were wrong. There are 43 scripts, not 40. And the check this row asked for before the move failed for one of the three: `corpus-quality-audit.md` is the default `--out` of `scripts/corpus-quality-audit.py:575`, so it stays in `docs/`. The other three moved to `docs/archive/`. |
| 26-bis | the confidence that is written once and never again | #518 | **backlog** | **Last because it is the least urgent and the most likely to grow when someone looks at it.** `insert_candidate` omits `confidence` from its dedup key and has no UPDATE path, so a rule whose confidence logic changes corrects new rows and silently leaves old ones: 22 of 887 Vulgate cite rows (2.5%) still carry the pre-#52 value, all `ad Cor.` cites stored at 0.9/`rule_strong` where the rule emits 0.65/`rule_weak`. Nothing here is a wrong edge — the drift is over-confidence, not a wrong target — but confidence is what the verify passes and the curation UI rank on, so a stale 0.9 buys an ambiguous row precedence it no longer earns. **The measured population is one rule family against one target author; the table-wide number is unmeasured and the issue says so.** Two things it deliberately does not settle: whether a backfill is in scope (a DB mutation, so a snapshot and a window, not a patch), and whether `source_method` should follow `confidence` or be treated as provenance. Found at close-out of 16-bis, checking #511's claim that `ad Cor. 5-14` "is emitted at 0.65" — true of the rule, false of the row. |
| 27 | the three that cost nothing and block nothing | ~~#529~~, ~~#547~~, ~~#528~~ | **landed** | Grouped only by size — an hour for all three, no corpus, no window, no decision — which in a table of operator windows is itself a grouping worth having. **#529 is already fixed on `main` and needs verifying, not doing:** PR #550 bumped js-yaml to 4.3.2 on 2026-09-10, `web/package-lock.json` now resolves `node_modules/js-yaml` at 4.3.2, and `npm audit --audit-level=high` in `web/` reports 0 vulnerabilities. That is a close plus a comment naming the PR, not a task. **#547 is also not what its title suggests** — the two colocated test files were already moved during PR #546, so the defect left is the *absence of the guard*: `make check` has no step failing when `find web/src -name '*.test.ts*'` returns anything, and `check-diff-coverage` cannot catch this class because it reads a vitest lcov report that excludes test files by nature. That makes it the one item here worth doing **early rather than cheaply**: until it lands, every batch below is exposed to a Sonar failure (65.2% vs 93.4% for the same tests) whose cause is invisible locally. #528 pins a Node version — no `.nvmrc`, no `engines`, CI floating `node-version: "22"`. **Landed 2026-09-11, and the sizing held: #529 was already fixed** (PR #550 bumped js-yaml to 4.3.2 the day after the issue was filed; `npm audit --audit-level=high` reports 0 vulnerabilities), closed with the verification recorded rather than silently. #547's guard is `scripts/check_test_location.py`, wired into `make check` — it also catches `*.spec.*`, since vitest collects those too and a guard knowing only `.test.` leaves the same hole one rename away. #528's floor turned out to be real and set by a direct dependency: `vite` declares `^20.19.0 || >=22.12.0` and 49 lockfile packages carry that or `>=20.19.0`, so Node 22.0-22.11 satisfies CI's `"22"` and violates the dependency. `.nvmrc` is now the single source of truth and CI reads it via `node-version-file`, which removes the CI-vs-pin drift by construction; a test pins `.nvmrc` against `engines` and `engines` against vite, which is the drift that remains possible. |
| 28 | the eval baseline that no longer reproduces | #526 | **backlog** | Alone, because its fix is a measurement nobody has taken. PR #527 corrected seven other README claims and **deliberately left this one open** — its `closingIssuesReferences` is empty, checked — because the other seven were wrong *about the code* while this one is a number that drifted for an unknown reason. All three headline figures are down (work recall 1.00 → 0.933, section recall 0.767 → 0.733, section MRR 0.643 → 0.579), the configuration is ruled out (a bare `minerva eval` already **is** the BM25-only English-Plato run the README scopes its claim to), and the gold set is still 30 questions, so the denominator did not move either. `pass: True`, so no gate is red; the defect is that a published benchmark does not reproduce and the drift flatters the published figure. The issue offers two unverified candidates and the first step is `git log` over the gold set and the retrieval path — **editing the README to match is the one fix that guarantees the cause is never found.** |
| 29 | the rebuild that is not incremental | #548 | **backlog** | Alone, and the only pure-performance item left. **Its documentation half already landed** — PR #549 (`31ae5f2`) corrected both stale comments on 2026-09-11, so the live figures are now in the docstring: 26,122,391 `chunk_lemmas` rows in, 4,487,900 `lemma_counts` rows out, 205.2s end to end, against comments that had said "~5s … ~10s". What remains is the defect those numbers describe: `lemma_counts` rebuilds **in full** on every `lemmatize`, so a 1,176-chunk scope pays a whole-corpus aggregate. Grouped with nothing because it lives in `concordance/aggregate.py` rather than in the writer, but there is a case for doing it early despite the `tech-debt` label — every other batch that runs a lemmatize pass pays this, including batch 20's window. |
| 30 | a data repair that records success without repairing | #551 | **backlog** | Groups with nothing, and the reason earns the row: this is not a defect *in* a migration, it is a defect in **what `schema_migrations` means**. `0035_relink_targets` ran against a developer index on 2026-09-08 while its own branch was still in progress, found the data not yet in the state it expects, did nothing, and is now permanently skipped — `store.open_db` never revisits an applied version. The four Cicero rows the migration names in its own docstring are still unlinked on merged `main`, while the resolver it calls succeeds on all four *today*: the logic is right, the data is ready, and the one mechanism that would apply it is switched off. Same shape as 26-bis (#518) one layer down — state written once, never revisited, trusted by everything downstream — and the reason it is not filed under that row is that the blast radius is different in kind: **every data-repair migration merged since is suspect by the same argument**, so auditing them is part of this fix rather than a follow-up to it. |
| 31 | the SQLite read-path audit | ~~#641~~, ~~#643~~, ~~#644~~, ~~#645~~ | **landed (PRs #646, #647, #650)** | Not found by closing anything — found by auditing the read path against the live 8.4 GB index on 2026-09-21, which is why the row sits after the numbered batches. Two structural shapes account for nearly all of it, and the grouping is by shape rather than by symptom. **Scan-then-group through `chunks_full`**: the view's three-way join runs once per chunk whenever the GROUP BY keys are functionally determined by `work_id`, which is #641 (landing stats, 225 → 13 ms, PR #646) and the already-landed #642. **Same WHERE, run N times**: `lemma_detail` paid one 57k-row seek plus per-row joins **six** times for one request (#643) — consolidated to one grouped pass, 745.6 → 277.2 ms for `haben`/deu and 3,569 → 1,681 ms for `der`/deu (PR #647). #644 rode the same PR because it edits the same six WHERE clauses and wanted them to be one first: the leaderboard has partitioned on `COALESCE(cl.lang, cf.lang)` since #430 while KWIC still matched the chunk's own language, so **2,869 leaderboard cells listed a count and returned no rows** — now 0, with 4,369 tokens recovered. #645 is the connection rather than any query: the corpus store ran SQLite's default 2 MB page cache against 8.4 GB (PR #650, 64 MiB, −29% on the concordance rail). **Every issue in this row needed a number corrected**, which is the thing to carry forward: #643's chunks-vs-view −16% was noise (156.6 vs 153.6 ms) and its 733 ms was not the worst case (3,569 ms is); #644's 3,160 dead cells needs `merge_case=0` **and** a `pos` filter, neither of which the frontend sends, so the user-visible figure is 2,869; #645's proposed 256 MB is 8× oversized, since the curve is flat from 32 MB up. #643's claim that KWIC "carries no production telemetry" was wrong in the other direction — `router.py:150` registers it; it had simply never been clicked in a 995-span window. Three findings spun out and are **not covered by any other row**: #648 (the cross-script detector splits on script, not language, so German apparatus inside `grc` chunks is lemmatized as Latin — `'der'` is a Latin `NUM` 50 times), #649 (KWIC's remaining page query — filed as a sort of every matching row; **corrected 2026-09-24**: the sort is free and the cost is the per-row probe into `chunks`, see row 31-bis), #651 (cold start costs seconds and a page cache cannot fix it: the 4,785 ms `landing stats` outlier is 0.3% SQLite; gated behind #628, since `sqlite_ms` is a lower bound). |
| 31-bis | the audit's KWIC remainder | ~~#649~~, ~~#655~~, ~~#656~~, ~~#657~~, ~~#658~~ | **landed (PRs #659, #660, #661, #662)** | #649 was filed as "the page query sorts every matching row to return 50", and **the sort turned out to be free**: `ORDER BY … LIMIT 50` keeps a 50-row heap, and a `COUNT(*)` over the same join costs what the page does (470 vs 462 ms for `der`/deu). The whole cost was the per-row probe into `chunks` for `lang`, `ord` and `work`, which both of `lemma_detail`'s statements paid for every matching row. Fixed by copying those three onto `chunk_lemmas` (migration 0036), kept current by triggers, with two indexes the endpoint answers from: `der`/deu **1,642 → 73 ms**, `the`/eng 1,376 → 40, `haben`/deu 261 → 11, measured on a clone and asserted identical apart from tie order. **The trap is `index --reset`**: it renumbers `ord` and reassigns every `works.id`, then restores the lemma rows by `chunk_id`. Restored before the insert, every row had to be rewritten through the triggers, and the naive version took a full reset from 8 m 31 s to 26 m 01 s. So the restore now runs after the insert and rebuilds the indexes around its copy: 8 m 06 s, zero drift over 26,119,646 rows. Four findings from the work, none covered by another row: #655 (the Concordance *index* route, re-measured at 90–230 ms after #650, regroups every lemma of the language twice per load); #656 (corpus-scope KWIC orders by each work's own paragraph number, so page 1 of `der` is 50 opening verses from 47 works, and 197,561 of 557,214 lemma/language pairs are multi-work); #657 (the part #649 scoped out: a rare `pos`/`surface`/`morph` filter still walks every index entry, 361 ms for 37 matches); #658 (`meta.timing.index` stores the last run's time without its kind — 74.9 s, against a full reset's 8 m 31 s — and this row's own planning quoted it as a budget until a clone run corrected it). **Closed out 2026-09-25.** Every issue reproduced on a clone to within noise, and none picked its fix, so three went to a go/no-go before any code (#655 stored key, #656 Reader order, #657 cost-based switch). #658 (PR #660): `timing.<cmd>.<mode>`. #655 (PR #661, migration 0037): stored `lemma_key` + a covering index, deu's index load **230 → 99 ms**, identical over 19 query shapes. The issue's cause was corrected on the issue: the rail's larger cost was table-row lookups, not the temp B-tree, since a covering index with the SQL unchanged took it 141 → 77 ms. #656 + #657 (PR #662, migration 0038): the page is planned from the aggregate's per-work counts in `work_sort_key` order and read with one seek per work, so page 1 of `der` spans 2 works instead of 47. A rare filter reads `chunk_lemmas_by_facet` when a measured cost rule says so: `pos=NOUN` **396 → 101 ms**, the rest being the aggregate pass (row 31-ter). Four findings: #665 and #666 go to row 31-ter, #663 and #664 to row 33. |
| 31-ter | what the KWIC close-out left | ~~#665~~, ~~#666~~ | **landed (PR #668)** | Both found timing PR #662, and both are the next term down now that the page selection costs ~0. #665 is the part #662 scoped out: a scoped request never takes the facet path, because its groups cannot size a facet range that spans every work, so `scope=author&author=Hegel&pos=NOUN` still walks (26.6 of 67.2 ms, against ~0 via facet). The corpus-wide range sizes are already in `lemma_counts`. #666 is the aggregate pass itself: its filtered `SUM(CASE …)` costs 76–94 ms against 56 unfiltered on `der`, and a zero-match request (no page query) still costs 114.5 ms, with ~20 ms of it being the Python fold of 12,691 groups. Measure the SQL and Python halves separately before choosing; the issue says why summing in Python conflicts with `_lemma_aggregates`' stated reason for doing it in SQL. **Closed out 2026-09-25.** Both reproduced on the live index. #666's group count was stale (16,075 on the live index, not 12,691). Its choice between the per-row `CASE` and a Python sum had a third answer that kept both of its constraints: the filter columns are all group-key columns, so the same predicate runs **once per group, in SQL**, in the outer SELECT. That makes it 16,075 evaluations instead of 671,411, and the filtered aggregate now costs what the unfiltered one does. With a fold that parses each of `der`'s 143 distinct `feats` strings once (14.2 → 5.6 ms), filtered `der`/deu requests go from 99–117 to 77–92 ms. #665 sized the scoped facet range from `lemma_counts` as the issue proposed, which matches the real range exactly at 0.01 ms: Hegel `pos=NOUN` goes from 70.3 to 28.3 ms. 648 request shapes compared identical against `main`. |

| 32 | the two databases that reported success and did nothing | ~~#551~~, ~~#639~~ | **landed (PR #652)** | Paired by shape, not by code — both are a mechanism that records success while the thing it exists to do did not happen. #551: `schema_migrations` records that a migration's code *ran*, which is the same fact as "the schema changed" and a different fact from "the repair happened"; `0035_relink_targets` ran three days ahead of its own branch, found nothing, and was never revisited. The repair itself was applied 2026-09-11 and this PR closes the structural half: a data repair returns its row count, the runner stores it in `schema_migrations.rows_changed` and warns when an **established** database gets 0 — suppressed on a fresh one, where finding nothing is correct and a warning would be a false positive in front of every checkout. **The issue's item 3 was the measurement that sized the fix**: all five other guard-based repairs show 0 rows left in the pre-repair state (0/428,982 chunks three ways, 0/4,396,162 `lemma_counts`, 0/428,982 embeddings), so 0035 is the only one that ever ran to no effect, and 1 failure in 21 migrations does not pay for the issue's proposal 2 (a separate `scripts/repair_*.py` home). #639: `metrics.sqlite` joined WAL in #630 and inherited the `cp`-loses-the-`-wal` hazard without inheriting the warning — `snapshot-db.sh` now takes all four satellites through `.backup`, and `docs/MEMORY.md` gains a `never-cp-a-sqlite-database` rule. **Both issues' numbers needed correcting in the same direction — the measurement was stale, not wrong.** #639's 926-vs-938 no longer reproduces at all (the live WAL has since been checkpointed, and `cp` now agrees at 995), so the hazard is *intermittent*, which is worse than constant: reproduced deliberately, `cp` lost not 12 rows but the entire table. Its unverified item 3 is measured — the other three satellites are `journal_mode=delete` and would survive a `cp` today, and are routed through `.backup` anyway so no per-file rule has to be re-checked when one changes mode. One finding, **#653**, and it is one this round *caused*: `snapshot-db.sh` resolved `data/` from its own location with no override, so the first red run of the new tests snapshotted the live 8.4 GB corpus three times and its keep-5 rotation destroyed the three oldest real snapshots, including the `before-0035-post-apparatus` one that #551's own comment cites. `MINERVA_DATA_DIR` closes that route and the test now verifies support **before** invoking rather than asserting on the output after — by which point the 8 GB copy has happened. What #653 tracked was the residue: rotation `rm -rf`s rollback points with no dry-run, no confirmation, and no notion of which snapshot is worth more — **landed the same day (PR #654)**: every pruned directory is named with its reason tag *before* removal, a `KEEP` file protects a snapshot without consuming the keep budget, and `MINERVA_SNAPSHOT_DRY_RUN=1` writes nothing. Its own `## Measured` needed correcting too, in the direction that changed the fix: the claim "nothing prints what is about to be deleted" was wrong — a count was already printed, so the defect was a signal carrying none of the information needed to act on it, and "add logging" would have looked like a fix while changing nothing. The keep-N policy is deliberately untouched; a disk budget expresses the real constraint better but evicts oldest-first too, so it would not have saved the lost snapshot. |
| 33 | two gates that answer wrong, one silently and one falsely | #663, #664 | **backlog** | Paired by shape, like row 32: a gate whose answer is wrong in a way nobody sees. #663: `-W error::ResourceWarning` (#246/#249) cannot fail a test for a leaked SQLite connection. The warning fires on deallocation, pytest reports it as a `PytestUnraisableExceptionWarning`, and 27 leak on every run with the suite green (reproduced in a 4-line test; `-W error::pytest.PytestUnraisableExceptionWarning` does fail it). 18 of the 27 look like test fixtures misattributed as production by `_owner_is_test_code`, and 8 are `cmd_serve` with `serve` stubbed; which side owns those is the first question. #664: `check-pr-link`'s ~2 s retry (#331) produced a false `[missing]` when the hook ran right after `gh pr create` on PR #662; the re-query a moment later found both links. It hedged correctly, so the cost is a wasted look, not a wrong edit. |
| 34 | editorial matter counted as the author's words | #648, #673, ~~#674~~, #675, #676, #679, #680, #681, #683 | **#674 landed (PR #678); #673 + #680 landed (PR #682), re-ingested 2026-09-27; the rest backlog** | Decided 2026-09-26 on #648: editorial apparatus is **not** lemmatized. It is the editors' text, and counting it under any model misattributes it. So the fix moves upstream of #648's model routing, and it has two halves that only work together. **#673** separates DK's apparatus at ingest: 16.6% of the DK `grc` lemma rows are Latin-script, about three-quarters of them editorial, and 21% of its `grc` chunks carry apparatus, through a `continuation` branch that routes apparatus lines by script. **#674** makes a tag mean something to the concordance: 348,868 rows from chunks already typed `note`/`editorial` are lemmatized and counted today (67% of English `cf`). Do #674 first, since #673's natural output is exactly such a tag. The trap it has to avoid: #649's KWIC indexes need any new predicate copied onto `chunk_lemmas`, or KWIC regresses to the per-row probe. **#675** is the same class in two Cicero "English" files that are Latin/English editions (27% and 24% Latin chunks). **#676** is 336 empty Homer note chunks, small and churn-sensitive. **The correction to carry forward:** *Economics*'s 1,745 Latin rows, which #648 listed beside the DK editions, are genuine text: the Latin of Book III, whose Greek is lost. Any exclusion keys on what a span *is*, marked at ingest, never on its script. **#674 landed 2026-09-26 (PR #678), as skip-at-lemmatize**, the direction #648's decision names, not the count-time exclusion. So the KWIC trap above never arose: the rows are deleted, and no new predicate needs copying onto `chunk_lemmas`. `terms lemmatize` leaves `note`/`editorial`/`cast` out of its candidates and, on every pass, purges the rows and attempt markers earlier passes wrote for them. That is why it is not a migration: a chunk re-typed in place, or rows restored from an older snapshot, are cleaned by the next pass. The live index is already purged: **349,100** rows (348,868 note/editorial as #674 measured, plus 232 `cast`). English `cf` fell 6,234 → 2,046 and `hegel` 5,466 → 3,641, each exactly the predicted drop. `cast` was excluded against the issue's guess that it is semi-authorial, because `retrieve.py` already defines it as apparatus attributed away from the author. So #673 now needs only to type DK's apparatus `editorial`, and the concordance drops it on the next lemmatize pass. **#679** joined the row the same day: *Leviathan*'s table of contents is 48 untyped chunks under 14 section labels made from wrapped title lines (349 lemma rows), found checking the one `editorial` chunk in *Leviathan*. Typing it `editorial` would keep every `chunk_id`, as in the Kant precedent. **#673 and #680 went in together (PR #682).** Verifying #673 found #680: the regex that let unnumbered apparatus into the text also dropped *numbered* verse as apparatus, 66 pure-Greek lines including Parmenides B 8.20–60. So #673's sticky-apparatus direction, taken alone, would have swallowed more verse. The parser now follows the page layout (Greek, German, apparatus, page break) and emits the apparatus as `editorial` chunks, which #674 already drops from the concordance. The Latin-script share of DK's Greek body text falls 15.5% → 9.7% of words at parser level; the live index moves only after the operator re-ingest. **Correction:** a DK re-ingest does not churn all 737 `chunk_id`s: 693 keep their id (101 of them with changed text, which the `text_hash` passes since #461 rebuild), 44 go and 187 are new. **#681** joined the row: misread fragment openers, pinned by a strict xfail on the committed excerpt. **#683** too: the doubtful-fragment skip is inert (3 openers taken inside it), the forged/spurious headings are never recognised (`GEFÄLSCHTE`, `UNECHTES`), and Latin fragments (Parmenides B 18) are dropped. Needs a decision first: exclude DK's non-canonical fragments, or keep them typed. **Re-ingested 2026-09-27:** DK 737 → 880 chunks (120 `editorial`, 0 lemma rows on them); the Latin-script share of DK's Greek lemma rows fell **16.6% → 10.7%** (3,671/22,099 → 2,454/22,876). `embed` re-encoded 288 = 187 new + 101 kept-id chunks with changed text, exactly the predicted count, so the `text_hash` self-heal held. No cross-references touch DK. |


Reformatting last is a measured choice, not a default. Batches 1–4 add
tests to files that currently sit *below* the 80% gate and are therefore
un-reformattable, so running them first shrinks batch 7's blocked tranche
instead of fighting it — and batches 1–6 never rebase across a 130-file
diff. The `-bis` batches add tests to the same files, so they shrink it
further; run 2-bis, 3-bis and 4-bis before re-cutting tranche 1.

### Sequencing measured 2026-08-09, after every numbered batch had landed

The rows above are grouped by *what found them*, which is what makes them
cheap to pick up. What follows is the order to run them in, which is now
set by different things — the numbered batches are all landed, so "whose
context is freshest" no longer discriminates. Nothing above is superseded;
this only says which row goes next and why.

**Run order: 2-bis + 3-ter → 5-bis → 4-bis → 6 → (4-op + 6-bis) → 7.**

> **Superseded 2026-08-09 by the scope cap.** Everything left of `6` has
> landed, and `4-bis` and `6-bis` are spawned rows that the cap moves out
> of scope. **The remaining order is: 6 → (#314 as 4-op's setup) → 4-op →
> 7.** The `(4-op + 6-bis)` pairing below is the one thing the cap
> changes rather than merely reorders — see "Decision taken" above. The
> rest of this section still explains *why* the order is what it is, and
> is left standing for that.

Three measurements set it, and two of them correct claims made higher up
this page:

- **4-bis is no longer a coverage lifter, and the paragraph above says it
  is.** That claim was true when written. Measured today, #291's code is
  `retrieve.py`, which batches 3 and 4 carried to **89.0%** — above the
  gate, so 4-bis no longer shrinks batch 7's blocked tranche and its
  position ahead of 7 needs some other reason. 2-bis still does the work
  that paragraph describes: #284's code is `lemmatize.py` at **38.7%**
  (235 statements, the largest blocked file left) and
  `cli/terms/lemmatize.py` at 76.1%. Had we trusted the paragraph, 4-bis
  would have been run early to unblock a reformat it cannot unblock.

  **Corrected 2026-08-09, having run 2-bis: it is not a coverage lifter
  either, and the sentence above names the wrong file.** #284's code is
  `cli/terms/lemmatize.py`; `src/minerva/lemmatize.py` is the *library*
  the CLI imports `is_valid_lemma` and `Token` from, and #284's defect is
  not in it. Measured after 2-bis landed, with its four new tests:

  | file | before | after |
  |---|---|---|
  | `src/minerva/lemmatize.py` | 38% | 38% — untouched |
  | `src/minerva/cli/terms/lemmatize.py` | 76% | 75% |

  So both `-bis` rows are now in the same position: neither shrinks batch
  7's blocked tranche, and both keep their place ahead of 7 for the
  original reason — they are cheap while their batch's context is still
  loaded. The lifter that remains is the `corpus/split_*.py` cluster in
  the 4-op + 6-bis window. This is the second time this page has claimed
  a coverage benefit that measurement did not support; the pattern is
  that the claim is made from the issue's title rather than from the
  diff, and #284's title says `terms lemmatize`.

- **4-op and 6-bis are one operator window, not two.** #285 changes how
  `chunk_id` is computed, so *every* id in the corpus churns — a full refs
  rebuild, an embed re-encode and the llm-verify tail. #176 part 2
  re-chunks a handful of works, churning a subset. Run separately, that
  rebuild is paid twice for no gain; run together, #176's churn is
  subsumed. This also picks up the `corpus/split_*.py` cluster (four files
  at 18–26%), the other real lifter for batch 7.

- **6 stays ahead of that window**, which is the existing 6-bis argument
  doing double duty: batch 6 adds the last table keyed on `chunk_id`, so
  building it *before* the churn puts it in the rebind script. The
  alternative — churn first, build 6 on final ids — means designing 6
  against a scheme that is about to change anyway.

**5-bis is unordered on purpose.** `perseus/**` is coverage-excluded and
touches no DB, so it has no gate risk, no churn interaction and no
coverage debt. It can run at any point, including alongside another batch.
It is placed second above only because its context is the freshest.

### Sequencing for the audit rows, set 2026-09-04

Batches 16–26 sit outside this document's 2026-08-09 cap for the same
reason batch 15 does: the table has been the de-facto backlog index since
batch 8, and phase 7 needs somewhere to slot eighteen issues. They are
ordered **cheapest-verifiable first** rather than by subsystem, because
the open list is 23 issues and 18 of them are these — momentum is worth
more here than thematic tidiness.

Four constraints are real, and they are the only reordering this section
asserts:

- **#509 before batch 20.** Same file, different halves —
  `split_spinoza_ethica.py:58` is a call-site fix, `:95-98` is a parser
  fix. Doing the latent one first keeps the parser PR's diff about the
  parser.
- **Batch 20 before batch 22's chunk-emit half.** That half's only
  acceptable outcome is a byte-identical `chunks.jsonl`, and the baseline
  cannot be taken while three splitters are still changing what they
  emit.
- **Batch 20 is one operator window, not three.** All three of its issues
  change parser output, and `section` feeds `chunk_id`, so three separate
  passes pay a full refs rebuild and embed re-encode three times for one
  churn.
- **Batch 19's deliverable is two counts, not two patches**, by both its
  issues' own hypotheses. Its patches stay blocked until the counts
  exist; the counts are queries and can be run at any time.
- **Batch 16-bis after batch 19**, added 2026-09-04. Its half 1 (validate
  a locator against the target book's verse inventory) is a
  disambiguator for `_AMBIGUOUS_BARE`, not merely a validator — #493's
  ambiguity work should consume it rather than duplicate it.

Everything else is unordered on purpose. Batches 16, 17, 18, 23, 24 and
25 touch no corpus data and share no file, so they can run in any order
or alongside one another — the sequence above is a cost order, not a
dependency graph. Batch 21 is placed after 20 only because it changes
what an ingest *rejects*, and the middle of 20's operator pass is the
worst place to discover a new rejection.

---

## Batch 1 — refs verify follow-ups (#272, #276)

### #272 — `LLMError` counted as `parse_errors`, never retried

`src/minerva/refs/llm_verify.py:654` increments `n_parse_errors` on the
backend-error path. Two independent halves: do the counter split, decide
the retry separately.

- Add `backend_errors: int = 0` to `LLMVerifyStats`
  (`llm_verify.py:164-177`); count the `LLMError` path into it.
- Print it in the CLI summary (`src/minerva/cli/refs/build.py:317-326`).
- `tests/test_refs_llm_verify.py::TestBudgetAndErrorHandling::test_llm_error_counted_and_processing_continues`
  asserts `stats.parse_errors == 1` today. The test is correct about
  current behaviour and must be **updated, not deleted** — it is the pin.
- Bounded retry with backoff on `LLMError`: in scope only if it stays
  inside the existing `pending`-queue loop. `sleep_between_calls` is fixed
  pacing, not backoff. If it grows past ~20 lines, leave it and say so in
  the PR body — the counter split is worth landing alone.

### #276 — lexical quote binder picks arbitrarily on a tie

`refs/quote_match.py:178-240`. `best_lexical_match` keeps one winner and
breaks ties on lowest `chunk_id`. Two real Psalm ties exist today
(Ps 113:12 / Ps 134:15 both carry *simulacra gentium argentum et aurum,
opera manuum hominum*), and the count grows once the formulaic-quote rule
extends past the Psalter to the synoptics.

Approach — cosine among tied candidates only:

- Return every candidate tying at the winning `_sort_key`
  (`quote_match.py:243-247`). Either add `all_lexical_matches` beside
  `best_lexical_match` or have the latter return a list; the sole caller
  is `refs/embed_verify.py:320`, so either is cheap.
- In `embed_verify.py:320-350`, when more than one ties: score
  `phrases[i]` against each tied chunk's embedding via the existing
  `_load_embedding_for_chunk` and take the argmax. This is a legitimate
  use of cosine — the choice is between two known-correct texts, not a
  search over 2,527 verses, which is the distinction #269 turned on.
- Record the runner-up in `curator_note` via the existing `_lexical_note`,
  so the pick is visible rather than silent.
- Keep the `chunk_id` tie-break as final fallback when no tied candidate
  has an embedding — the stable-pick rationale (no parallel rows through
  `insert_candidate`'s dedup key) still holds.

Verification: the two ties are `chunk_id` 15474 and 53753. Re-run the
uniqueness audit from #276's body; both resolve by cosine among
{Ps 113:12, Ps 134:15}, and the 121 uniquely-determined rows are
unchanged.

---

## Batch 2 — `terms lemmatize` (#262, #263)

### #262 — `--n-process 4` default cannot run for `lat`

LatinCy's `la_core_web_sm` holds a module-level lambda and `spawn` cannot
pickle it. The traceback prints and the process then **hangs** — 18m47s
wall for 1.62s CPU, requiring `kill -9`.

**Corrected 2026-08-08 while implementing, on two counts. Both were
measured; the plan as written above would not have fixed the bug.**

1. *"Wrap the `nlp.pipe` call so `PicklingError` falls back."* This does
   not stop the hang. spaCy primes its worker queues (`sender.send()`
   twice) **before** `for proc in procs: proc.start()`, and its cleanup
   `try/finally` begins only after that loop — so a failed spawn leaks
   `mp.Queue` objects whose feeder threads
   `multiprocessing.util._exit_function` joins at interpreter shutdown,
   blocked forever in `os_write` on a pipe no child will drain.
   Demonstrated: a script that *caught* the `PicklingError`, printed, and
   ran off the end was still alive at 45 s and had to be killed. Had the
   plan been followed, the operator would have got a friendlier message
   and the same `kill -9`. The payload has to be checked **before** the
   pipe is entered — `Lemmatizer._safe_n_process`.
2. *"`la_core_web_sm` … cannot be parallelised"* / #262's "Latin only …
   it is `la_core_web_sm` that will not pickle". The **model** pickles
   fine. What does not is spaCy's process-global `Underscore.get_state()`
   extension registry, which importing `la_core_web_sm` poisons with a
   `Token.set_extension(..., getter=lambda …)` at
   `la_core_web_sm/functions.py:121-126`. Measured in one process, after
   that import, `en_core_web_sm`, `de_core_news_sm`, `fr_core_news_sm`
   and `grc_dep_web_sm` are *all* unpicklable, each reporting the
   *Latin* lambda; each is picklable in a fresh process. So a probe of
   the pipeline object alone — the natural reading of the plan — reports
   "picklable" and prevents nothing, and the defect is not confined to
   `lat`: any language lemmatized in a process that has already loaded
   LatinCy hangs the same way.

- Correct the help text at `src/minerva/cli/terms/__init__.py:303-313` —
  "4 is a safe default" is false. Changing the default to 1 is defensible
  but is the lesser fix alone: it leaves `--n-process 4` a trap. With the
  pre-flight probe in place the default stays at 4, since it is now
  honoured wherever it is safe and downgraded with a notice where it is
  not.

### #263 — zero-lemma chunks reprocessed forever, and miscounted

419 eng / 299 fra / 126 deu / 15 grc chunks re-tokenize on every
incremental pass. `chunk_lemmas` serves as both output table and
done-marker, so a chunk yielding no valid lemma writes no row and is never
recorded as attempted.

- Add a separate attempt marker. **Follow the `chunk_syntax_state` /
  `work_aliases` precedent, not `refs_scan_state`** — the latter is
  precisely what #264 is about: no FK, so it accumulates orphans forever.
  `chunk_lemma_state(chunk_id PK REFERENCES chunks(chunk_id) ON DELETE
  CASCADE, text_hash, token_count, lemmatized_at)` gets orphan reaping for
  free.
- Migration `0027_chunk_lemma_state.sql` — **corrected while
  implementing: it must be `.py`.** The table cannot ship empty. Moving
  the skip predicate off `chunk_lemmas` while no state rows exist means
  the next incremental pass sees the whole corpus as unattempted and
  re-lemmatizes 26M tokens. So the migration backfills a marker for every
  chunk that already has lemma rows, which needs `sha1` over
  `chunks.text` — and SQLite has no builtin for it. `.py` plus
  `sqlite_util.register_text_hash`, the same shape as 0021's
  canonicalizer.
- `text_hash` is not redundant with the content-derived `chunk_id`, which
  is the obvious objection to it: `tei._make_chunk_id` hashes only
  `text[:120]`, so a chunk edited past that point keeps its id and would
  inherit its stale marker.
- Add the new table to the preservation path in
  `src/minerva/store/preserved_state.py`. Otherwise the first
  `index --reset` annihilates it and the bug returns silently — the #192
  failure mode. Do not skip this.
- Amend the candidate predicate (`cli/terms/lemmatize.py:66-72`) to skip
  on the state table rather than on `chunk_lemmas`.
- Report productive chunks separately from attempted at
  `lemmatize.py:165-173`: `done · N chunks (M productive) · T tokens`.

Out of scope, and to be said in the PR body: why 126 clean German Plato
chunks (`KLEINIAS: Das ist recht von euch…`) produce zero lemmas. #263
records the observation without diagnosing it, and the caching fix is what
makes it visible. File the diagnosis as its own issue if this batch does
not answer it.

**Answered 2026-08-08 — no issue needed.** They were never attempted, not
attempted-and-failed; the deu pass had simply not been run over them, which
is the ambiguity the whole batch exists to remove. `KLEINIAS: Das ist recht
von euch…` yields 19 lemmas on its first actual pass. Of the 126 deu
candidates, 2 are productive and the other 124 are Marx footnote citations
(`(131) l.c.p. 35 u. p. 455, 456.`). The remaining residue is Cicero
apparatus (eng) and Renan/Gobineau OCR garbage (fra) — 857 chunks that are
legitimately unlemmatizable and now recorded as such. Correction filed on
the issue.

---

## Batch 2-bis — lemma-row hygiene (#284)

**Landed 2026-08-09**, with 3-ter, in the PR that closes both.

The fix is the delete the issue asked for, in `_flush`, in the same
transaction as the insert. Two things the issue did not have:

- **Its suggested fix is scoped too narrowly.** "Delete the chunk's rows
  before inserting in the `--all` path" leaves the defect live on the
  default path, which re-processes any chunk whose `text_hash` moved —
  and a chunk can keep its `chunk_id` across an edit past `text[:120]`
  (#285), which is the case `chunk_lemma_state.text_hash` was added to
  catch in the first place. Same stale rows, no `--all` involved. The
  delete is unconditional. Correction filed on the issue.

- **The delete keys off `attempts`, not off the rows being written.** A
  chunk that yields nothing this pass contributes no row to `inserts`,
  and it is exactly the chunk whose *entire* previous output is now
  stale. A delete driven by the insert batch would skip it — the one
  chunk where every surviving row is wrong rather than merely surplus.
  Tested directly (`test_a_chunk_that_becomes_barren_loses_its_earlier_rows`).

**An operator step IS owed — the issue's "no corpus damage" evidence is
wrong.** #284 states that its detection query "returns 0 rows on the live
index today, so no corpus damage has occurred through this path yet".
Run against `data/index.sqlite` while preparing this batch's operator
step, it returns **18 rows**: 18 chunks carrying **906 surplus lemma
rows** between them, every one of them Hobbes's *De Cive* (lat), all
stamped `lemmatized_at = 2026-08-08 20:46:56` — the first pass after
migration 0027 created `chunk_lemma_state` empty and made every chunk a
candidate.

The surplus rows are stale, not merely extra, and it is checkable rather
than inferred: their `surface_start`/`surface_end` address text that is
no longer there. Sampling three per chunk, 54 of 54 point past the end of
the current text or at a different string.

```
idx 1818: stored 'quoque'    at [13569:13575] -> text holds ''  MISMATCH
idx 1819: stored 'excepto'   at [13578:13585] -> text holds ''  MISMATCH
idx 1820: stored 'unomanda-' at [13586:13595] -> text holds ''  MISMATCH
```

`unomanda-` names the cause: the Latin Hobbes long-s/OCR repair shortened
the text, the `chunk_id` survived because it hashes only `text[:120]`
(#285), and the re-lemmatize produced fewer tokens than the rows already
present. **That is the incremental path, not `--all`** — so this is the
defect the issue's own suggested fix would have left in place, found in
the corpus rather than argued from the code.

Bounded: 906 of 26,156,875 lemma rows, 0.0035%, all in one work. No
orphaned lemma rows and no chunk carrying lemmas without a state row, so
this is the whole population.

Repair and the rules-hash rescan are one operator window — see
Verification.

---

## Batch 2-quater — NFC-layer offsets (#311)

**Landed 2026-08-09.** `terms lemmatize` handed the pipeline
`unicodedata.normalize("NFC", row["text"])` and stored the offsets that
came back against `chunks.text`. The normalization moves into
`Lemmatizer` — `lemmatize._pipeline_text` — where `_SourceOffsets`, built
for #307's tokenizer rewrite, maps the spans back onto the caller's
string. The CLI now yields `row["text"]` verbatim; the model sees exactly
what it saw before.

**The issue's proposed fix is the one thing that must not be done, and it
says so as an untested proposal.** #311's Hypothesis reads "pass
`row["text"]` unchanged and let the existing `_SourceOffsets` path handle
any rewrite the tokenizer performs", with the model-quality question
listed as a thing to check first. It was checked, and it fails: fed the
stored decomposed text, `grc_dep_web_sm`'s lookups miss and it falls back
to something close to the surface form. Over 300 live non-NFC grc chunks,
2,313 of 51,549 lemmas changed —

```
'λέγων'      -> NFC 'λέγω'      | raw 'λέγων'
'ἔφη'        -> NFC 'φημί'      | raw 'ἔφη·'      <- ano teleia in the lemma
'κρείττονος' -> NFC 'κρείσσων'  | raw 'κρείττονος'
'πράξεις'    -> NFC 'πρᾶξις'    | raw 'πράξης'
```

— so shipping it as written would have traded 203,610 wrong offsets for
roughly 4.5% of 2.9 million grc lemmas going wrong instead, in a table
whose only consumer is the concordance. The issue's own alternative
("keep feeding NFC and store `NFC(text)` in `chunks.text`") is the
corpus-wide migration it calls it. The third option — normalize for the
model, map the offsets — is the one both halves of the issue skip past,
and it is a dozen lines because #307 already built the map.

**The row count in the issue is one of two failure modes, and it is the
smaller one.** #311 measures 1,866 rows "wrong vs stored text" (grc
1,497, eng 369, deu 0). That reproduces exactly — but only for rows whose
*span* moved. Audited across the whole corpus:

| lang | non-NFC chunks | rows in them | span drifted | span right, form differs |
|---|---:|---:|---:|---:|
| grc | 16,010 | 837,850 | 1,497 | 201,722 |
| eng | 5 | 4,818 | 369 | 3 |
| deu | 17 | 4,654 | 0 | 19 |
| **all** | **16,032** | **847,322** | **1,866** | **201,744** |

203,610 rows fail `text[surface_start:surface_end] == surface_form`, not
1,866. The 201,744 are NFC's *singleton* mappings, which change a
character without changing the length — Greek's "oxia" letters fold onto
their "tonos" twins, U+1F7B → U+03CD:

```
eb3446f78ac9d3702a8d[16:22]
   stored surface_form 'κύριος'  [3ba, 03cd, 3c1, 3b9, 3bf, 3c2]
   chunks.text slice   'κύριος'  [3ba, 1f7b, 3c1, 3b9, 3bf, 3c2]
```

Same span, same word, different string — invisible when rendered and a
miss for any consumer comparing or searching on `surface_form`. So the
issue's "the exposure is length-changing composition, not non-NFC-ness as
such" is backwards for 99% of the population, and its "deu … 0" is 19.
Had it been trusted, the repair would have been scoped to the 103
length-changing chunks instead of all 16,032, and the verification query
would have been the drift query — reporting success with 201,744 rows
still wrong. The true grc rate is **93.09%**, not the 99.67% #311 quotes
from the 2-ter sampling. Correction filed on the issue.

**The two things #311 asked to check before assuming the map is safe,
answered.** Neither was a formality:

- *Model degradation on decomposed input* — real, and fatal to the
  proposed fix. Above.
- *The word-count invariant under NFC* — holds. Composition never merges
  or splits a whitespace-delimited word, and it was measured rather than
  argued: over all 16,032 non-NFC chunks, 853,894 words, **zero**
  unusable maps and zero words landing on the wrong span. Re-running the
  live `grc_dep_web_sm` over 400 affected chunks then gives
  54,330/54,330 spans reproducing the stored text, with the lemma
  sequence unchanged on every one.

**The Stanza path is fixed too, with nothing to repair.** heb/ara have no
non-NFC chunks, so this is not a live defect there — but the
normalization the CLI was doing applied to those models as well, and
moving it without giving `_tokens_from_stanza_doc` the same map would
have changed what they are fed. It takes the same `source` argument and
the same refuse-rather-than-guess rule. The one asymmetry is deliberate
and kept: a multi-word-token sub-word borrows its parent's span, so its
`surface` stays `w.text` rather than a slice that would hand every clitic
the whole parent word.

Operator step: see Verification. It found #314, which is batch 2-quinquies
below.

---

## Batch 2-quinquies — Stanza's rewritten surface (#314)

**Todo.** Found verifying 2-quater's operator pass, in the function this
batch gave a `source` argument to. Every language came back at 100.00%
except `ara` at 82.51%, and #311's "Not a defect, for the record" section
accounts for most of that gap and not all of it: 13,871 of the 15,300
mismatching rows share their span with a sibling (the documented
multi-word-token expansion), 1,215 more are the same case with the
sibling dropped by `is_valid_lemma`, and **214 in 210 chunks are neither**
— the span is right and the stored `surface_form` is Stanza's rewrite of
the word at it.

```
e6c65fb06d06331dc5fb[22:31]   stored 'تققوا۟'  span 'ٱتَّقُوا۟'
c2d883df3f1072926ee5[76:85]   stored 'مَرؤض'   span 'مَرْضَاتَ'
```

Grouped here because it is one function away from 2-quater and the whole
audit is already loaded, but it is **not** the same defect: `ara`'s
offsets were correct before this batch and still are. What is wrong is
the text stored beside them, so a fix churns `surface_form` for a
language whose spans never moved — which is why it was not folded into
PR #313. `heb` is clean, so it is `ara`'s pipeline rather than the Stanza
backend as such.

---

## Batch 3 — `index --reset` preservation (#274, #264)

### #274 — `reference_targets` restored only when xrefs exist

`src/minerva/store/preserved_state.py:115-128`. The outer gate ignores
`reference_targets` entirely, and both the `DELETE` and the restore sit
inside `if xref_count:`. A targets-only snapshot therefore keeps migration
0012's seed rows and loses the curator's `citation_system` and `notes`.

- Probe `target_count` alongside the other four counts
  (`preserved_state.py:105-112`).
- Add it to the outer early-return condition at line 115.
- Decouple the two `DELETE`/`_restore_from_snap` pairs so a targets-only
  snapshot round-trips. Restore `reference_targets` **before**
  `cross_references` — the FK direction requires it.
- #273's PR seeds an xref as a workaround, with a comment pointing here.
  Remove that workaround as part of this fix so it cannot become the
  expected behaviour.

**Corrected 2026-08-08 while implementing. The plan above names only the
restore gate, and fixing only that leaves the bug in place.** The
snapshot gate has to change too. `cmd_index` calls
`_maybe_snapshot_pre_index` and then `store.reset_db`, which *unlinks
the DB file* — so on a targets-only DB the probe's early return fires
(all five counts zero), no `.bak.pre-index` is written, and there is
nothing for the restore to replay however well-gated it is. Measured:
with only the restore fixed, the new regression test still failed
`the curated target did not survive --reset`. `reference_targets` must
be counted in **both** functions.

Consequence, accepted and filed as #289: migration 0012 seeds 20 targets
into every migrated DB, so the snapshot probe is now effectively
unconditional and its "no-op for fully-empty DBs" property is gone. A
narrower predicate cannot be made sound by row count or by which
`(author, work)` pairs are present — the case #274 names is a curator
editing a seed row's `notes` in place, which changes neither.

### #264 — `refs_scan_state` orphans (part 1 only)

31,629 of 460,235 rows point at deleted chunks. Because `chunk_id` is
content-derived, a chunk deleted and later recreated gets **the same id
back** and inherits the stale "already scanned" marker — so a rules module
edited in between never fires for it, and the run looks like a clean
exit 0.

- Reap at the end of `index`, beside where the other derived tables
  reconcile: `DELETE FROM refs_scan_state WHERE chunk_id NOT IN (SELECT
  chunk_id FROM chunks)`. Prefer this to adding an FK — the table rebuild
  needs the PRAGMA/view dance, which is separate risk for no extra benefit
  here.
- One-off cleanup of the existing 31,629 rows: `scripts/snapshot-db.sh`
  first, then the same `DELETE` inside a `BEGIN; … ROLLBACK;` preview with
  a verifying `SELECT` before committing for real.

**Part 2 is out of scope**: keying the skip predicate on a hash of the
loaded rules modules, so `refs build` rescans affected chunks itself
instead of relying on the operator remembering `--rescan-all`. That is a
design change. Either use `Refs #264` and state that part 1 landed and
part 2 did not, or file part 2 separately and close #264.

**Done 2026-08-08: filed separately as #287, so #264 closes.** Also
found while reaping: `refs_scan_state` is *not* on the `--reset`
preservation path, so a single `index --reset` discards all 428,606
markers and the next rules build is a full-corpus pass (#288). The two
defects are opposite — the cache is over-kept in the non-reset path and
under-kept in the reset path — and neither was visible from the other.

---

## Batch 3-bis — refs scan cache (#288, then #287)

Scouted 2026-08-08. **Not one batch.** #288 is a clean fix with no design
decision; #287 is a design change whose calls are now taken; #289 is
closed without code.

### #288 — `refs_scan_state` is not on the `--reset` preservation path

**Landed 2026-08-08.** Scouted as "a clean fix with no design decision"
and it was, with one thing the scout did not see: the guard is not
optional. `refs_scan_state.chunk_id` is a PRIMARY KEY and
`_restore_from_snap` is a plain `INSERT`, so adding the table to the
restore list *without* also adding it to the "live table is already
populated, leave it alone" tuple turns a non-reset re-index into an
`IntegrityError` for any DB whose refs are built but whose lemmas and
embeddings are not. `chunk_lemma_state` did not surface this because it
was added to both lists at once. The fourth test in
`tests/test_index_refs_scan_state_preservation.py` is that regression.

428,606 markers, discarded by one `index --reset`. Verified: the table
appears nowhere in `src/minerva/store/preserved_state.py` — not in the
probe, the summary, or the restore list.

**The obvious objection is that restoring 428,606 FK-less rows
reintroduces what #264 part 1 fixed. It does not, and the reason is why
this is landable now rather than a design question.** Both hazards are
already covered by work that shipped earlier:

- *Orphans* — swept by the end-of-index reap #264 part 1 added. Measured
  at 0 on the live DB today, so the reap holds.
- *Stale markers on a changed chunk* — invalidated by the `text_hash`
  comparison already in the skip predicate. This matters because
  `chunk_id` hashes only `text[:120]` (#285), so an edit past that point
  keeps the id; `text_hash` is what catches it.

So the fix is the `chunk_lemma_state` shape batch 2 established — add to
the probe counts, the summary line, and the restore list. Schema for
reference:

```
CREATE TABLE refs_scan_state (
    chunk_id   TEXT PRIMARY KEY,
    text_hash  TEXT NOT NULL,
    scanned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
```

### #287 — the skip predicate ignores rules changes

**Landed 2026-08-09**, as designed: a per-author hash of the compiled
rule set in a new nullable `refs_scan_state.rules_hash` (migration 0028),
compared alongside `text_hash`. `refs/rules/fingerprint.py` computes it;
51 authors fingerprint in ~25 ms, deterministically across processes.

Two things the design note did not anticipate, both found by building it:

- **"The compiled rule set" is three things, not one.** Rules keep
  behaviour-affecting configuration in instance fields (`forms`,
  `confidence`), in class-level `ClassVar`s (the scripture-cite
  `lexicon` and `cite_re`, which `dataclasses.fields` cannot see), and in
  plain module globals (`StructuralCommentaryRule` holds *no*
  configuration at all — its behaviour is `_COMMENTARY_TARGETS` and
  `_SECTION_LIB_RE` in `aquinas.py`). A fields-only digest — the obvious
  reading of "hash the compiled rule set" — would have shipped as a check
  that validates nothing for the rules most likely to need it. The
  globals are reached by walking method bytecode's `co_names` and
  recursing through project helper functions, which is what catches the
  Latin formulaic rule's quote bounds (read only by `_formulaic_pattern`)
  and the Quran rule's surah table (`minerva.authors.quran_works`).
- **`ALTER TABLE ADD COLUMN` is not free after all** — not for the table,
  for the *restore*. `_restore_from_snap` copies by the live column list,
  and the `.bak.pre-index` snapshot is taken before the fresh DB is
  migrated. So the first `--reset` after this migration would have raised
  `no such column: rules_hash` and taken the index run with it, losing
  the 428,606 markers #288 had just finished protecting. Fixed by
  intersecting the two column sets; this is the first column-add to an
  already-preserved table, so nothing had exercised it before.

The residue is #304: the fingerprint covers rule *configuration*, not
rule *logic*. 307 of 350 rules are pure configuration and fully covered;
the 43 that are not belong to eight classes shared across 16 of the 27
rule-carrying authors. `--rescan-all` stays for that case.

**Operator step run 2026-08-09** against the live DB, after
`scripts/snapshot-db.sh 287-rules-hash-migration`. Migration 0028 applied,
then the one-time NULL-driven rescan:

| | before | after |
|---|---|---|
| markers carrying `rules_hash` | 0 / 428,606 | 428,606 / 428,606 (28 distinct) |
| `cross_references` | 65,741 | 65,899 |
| a second `refs build --strategy rules` | — | `scanned 0 chunks` |

**The 158 new rows are the part worth reading.** They are references the
rules already knew how to find and had never emitted, because the chunks
were scanned before the rule existed and the cache never re-offered them:
Aquinas 133, Augustine 12, Plato 6, Hegel 2, Hobbes 2, and one each for
Epictetus, Nietzsche and Origen. That is the standing cost of the defect,
paid once — and it is a floor, not a total, since #304's logic-only edits
are still invisible.

Note also that 28 distinct fingerprints cover 51 authors: 24 authors have
no rules module at all and share the empty-tuple digest. A rules module
added for any of them invalidates only that author.

The original design note follows. Two of the issue's three open questions
turned on facts the issue did not have:

- **Granularity is not blocked.** The issue says per-module hashing "needs
  a mapping from rules module to the chunks it can match, which the loader
  does not currently expose". That mapping is already the dispatch key:
  `_rules_for_author(author)` selects by source author, modules are *named*
  for their author, `chunk.author` is read inside the rule classes, and
  `refs build --source-author` scopes the same way. Downgraded estimate,
  not a promise — shared `_figures.py` rules may need attribution care.
  Worth getting right because a global hash invalidates all 428,606
  markers whenever any one author's rules change, which is what
  `--rescan-all` already does.
- **Hashing `.py` source would validate nothing for some authors.** Not
  all rules are Python — `loader.py` exposes
  `load_author_rules_from_yaml` / `spec_path_for_author`. A source-text
  hash ignores every YAML-defined rule, so editing one leaves the cache
  valid and reproduces this exact bug for a subset of authors while
  appearing fixed. The compiled rule set is the one representation both
  sources converge on. The formatting-churn argument stands too, and has
  a date: batch 7 reformats these files.
- **Schema:** `ALTER TABLE ... ADD COLUMN`, no rebuild, so no PRAGMA/view
  dance. Nullable, where NULL means "scanned before hashing existed" and
  forces one rescan per author — bounded, and no migration has to
  synthesise hashes for 428,606 rows.

**Sequence #288 first.** There is little point teaching the cache to
invalidate itself precisely while a single `--reset` still discards all of
it.

### #289 — closed as accepted, not fixed

The observation is verified (273 live `reference_targets` against
migration 0012's 20 seeds, so the probe's early return is unreachable).
What was declined is building the sound predicate.

The cost of leaving it is one extra whole-file copy per `index --reset`,
only in the window where nothing else is populated — and any DB big enough
for that copy to hurt has left that window. The cost of fixing it is
structural and permanent: a constant shared between runtime code and a
*migration's data payload*, which means that migration can never be
squashed or superseded without silently changing the probe. The docstring
was already corrected in #274's PR, which is the part that mattered — an
unconditional-but-cheap snapshot is not a trap; a docstring claiming
otherwise was.

Reopen with a number: repeated `index --reset` during a large fresh ingest
measurably slower, with the snapshot copy identified as the cost.

**This is the one place the plan recommends *not* doing tracked work.**
Recorded here because "grouped into a batch" was starting to read as
"will be implemented", and for #289 the right outcome was a decision.

---

## Batch 3-ter — rules fingerprint residue (#304)

**Landed 2026-08-09**, with 2-bis. The row above says this "may resolve
as a decision, like #299 — the issue says to measure how often a rules
edit changes `scan` and not configuration before building anything." The
measurement was run and then a second one overturned the reason for not
building.

**Measurement 1 — frequency, as asked. Zero.** Every commit touching
`src/minerva/refs/rules/` was replayed: check out `C^` and `C`, drop
today's `fingerprint.py` into each tree, fingerprint every rules module
on both sides, and compare against the files the commit edited. 13
commits, and not one changed a rule's logic while leaving its
configuration alone. Two results are worth keeping:

- The three commits whose edits the digest did *not* see were all
  behaviour-preserving — a `_figures.py` extraction that moved 19
  authors' form tuples into shared constants without changing one of
  them, a ruff-format pass, and a comments-and-docstrings commit
  (dd30678). Not seeing those is the digest working. The one author that
  *did* move in the `_figures` refactor, Locke, moved on a reordered
  tuple that `_compile_forms` sorts anyway — a spurious invalidation, in
  the direction the module says to resolve unknowns.
- The single genuine gap in 14 months was 70183ed, which rewrote
  `insert_candidate` in `refs/rules/__init__.py`. That is scan-pipeline
  logic rather than a `scan` body, so it is adjacent to #304 rather than
  in it — but it is covered now, because the walk reaches it.

On frequency alone the answer was #289's: leave it, document it, keep
`--rescan-all`.

**Measurement 2 — the stated blocker, which is false.** #304's Hypothesis
says bytecode is unusable because "code objects carry line numbers … so a
reformat that moves a rule module's functions down a line changes every
digest in it — and batch 7 of the close-out plan reformats these files."
A code *object* does carry them; `co_code` does not, and an AST dumped
with `include_attributes=False` carries no position information at all:

```
firstlineno      A=2 B=5      (B is A with blank lines and comments added)
co_linetable ==  A/B False
A original       8624085b843e0efcfff830d7
B reformatted    8624085b843e0efcfff830d7  SAME
C logic edited   1e4a536194b950325b7ce22d  DIFFERENT
```

Had we trusted the issue, 3-ter would have closed as "cannot be fixed
without breaking batch 7" — declining a fix on a constraint that does not
exist. AST is used rather than `co_code` for the one cost bytecode really
does carry: it differs between CPython versions, which would make an
interpreter upgrade a full-corpus rescan.

**What shipped.** The digest gained a fourth input: the AST of every
method the rule can reach, over the same walk that already collected the
module globals it reads, with docstrings stripped first. Docstring
stripping is not fastidiousness — dd30678 is a commit in this very
directory that changed nothing else, and hashing prose would have
invalidated 16 authors' markers for it.

Two things found while building, both fixed here rather than filed:

- **The #287 digest already depended on CPython internals.** The walk
  seeded itself from every method in the MRO, which for a frozen
  dataclass includes the generated `__replace__` — whose module is
  `dataclasses`, and which dragged `MISSING`, `_FIELDS`,
  `_FIELD_CLASSVAR` and `_FIELD_INITVAR` into every author's
  fingerprint. A CPython release renaming any of those would have
  invalidated all 428,606 markers with no rules change at all. No rules
  class defines a dunder by hand, and a dataclass's generated methods
  derive from fields the digest already covers, so the walk now stops at
  them. Every input is project code (`test_digest_inputs_are_project_code_only`).
- **Cost measured, not assumed.** 51 authors, 28 distinct digests, 25.0 ms
  → 38.9 ms cold, 11.1 ms once the per-code-object memo is warm. Paid once
  per process. The distinct count is unchanged, so per-author invalidation
  is as sharp as it was.

**Operator step owed on the next rules pass.** All 27 rule-carrying
authors' digests move; the 24 authors with no rules module keep the
empty-set digest and stay skipped. So the next `refs build --strategy
rules` re-scans those 27 authors once and settles — the same one-time
shape #287's own landing had, and idempotent.

---

## Batch 4 — chunk-length gates (#268, #176)

### #268 — `min_chunk_chars=60` hides short chunks from search entirely

`src/minerva/retrieve.py:447`, applied to both BM25 and vector paths, with
nothing in the app overriding it (`agent/retrieval.py:221` omits it). The
floor's rationale is real — Nietzsche letter signatures outranked his
philosophy on queries naming him — so it cannot simply be dropped.

**Approach: exempt verse-addressed works via the existing
`works.citation_system` column.** Measured on the live index:

| citation_system | chunks under 60 chars |
|---|---:|
| `bcv` | 15,968 |
| `surah_ayah` | 1,937 |
| `paragraph` | 31,610 |
| others | 4,259 |

Exempting `citation_system IN ('bcv','surah_ayah')` makes 17,905
legitimately short verses reachable — all 1,937 Quran chunks, plus
`Non occides.` (Exod 20:13, 12 chars) and `Ego et Pater unum sumus.`
(John 10:30, 24 chars) — while leaving the 31,610 `paragraph` ones
filtered. Sampling confirms those are what the floor is for: Renan
footnote markers (`2. Zach., I, 1-6.`), French OCR garbage, running heads.

No new taxonomy and no hardcoded corpus list. `block_type` cannot carry
this — it is NULL on 49,728 of the 53,774 short chunks.

- BM25 (`retrieve.py:145-185`): widen `AND length(chunks.text) >= ?` to
  `AND (length(chunks.text) >= ? OR <exempt>)`. The work's citation system
  is **not** in `chunks_full`, and `<exempt>` must cover **both**
  `chunks.edition_id` and `chunks.translation_id`.

  **Corrected 2026-08-08 while implementing.** The reason given above —
  "scripture is present as editions (Vulgate, SBLGNT) *and* as translations
  (KJV, Luther), so a predicate on one silently misses half" — is false.
  Every short scripture chunk is on the **edition** side; the verse-addressed
  works have no `translations` rows at all, and the KJV and Luther are
  `editions.name` values, not translators:

  ```
  $ sqlite3 data/index.sqlite "SELECT count(*) FROM translations t
      JOIN works w ON w.id=t.work_id
      WHERE w.citation_system IN ('bcv','surah_ayah')"
  0
  ```

  17,905 short chunks on the edition side, 0 on the translation side. Both
  halves are still worth writing — a chunk reaches its work through exactly
  one of the two columns, and the next scripture ingest could land either
  way — but the *verification* changes: the translation half cannot be
  exercised against the live index and needs a fixture, which is what
  `_seed_verse_db` in `tests/test_retrieve.py` is for. Had the claim been
  trusted, "confirmed on both paths" would have been reported on the
  strength of a path that has no data in it.
- Vector (`retrieve.py:330-340`): filtering is numpy over
  `meta.text_lens`. Do **not** extend `EmbeddingMeta`
  (`src/minerva/store/embeddings.py:179`) — `meta.work_ids` is already
  there, so compute the exempt `work_id` set once and use
  `keep &= (meta.text_lens >= min_chunk_chars) | np.isin(meta.work_ids, exempt)`.
- `_reserved_term_ids` (`retrieve.py:250-306`) passes the floor through to
  `_fts_match` and should inherit the fix for free — confirm, don't assume.

Verification: both Latin verses above retrievable by exact phrase where
they were not before, and the regression the floor exists to prevent stays
fixed — a query containing "Nietzsche" must not surface letter signatures.

### #176 — chunk granularity: gate, then the worst outliers

**Part 1, the gate.** Reuse the existing snapshot pattern rather than
inventing one: `scripts/chunk_count_validation.py` already has
`build_snapshot` / `write_snapshot` / `validate_chunk_counts` against a
committed `data/authors/chunk_counts.json`, wired into
`make generate-authors` and validated in CI without the DB
(`.github/workflows/check.yml:133`). Add a granularity check the same
way — a committed snapshot of per-work/lang max and mean chunk length —
called from `scripts/check_author_ingest.py::main` beside
`validate_corpus_authors`.

**The gate must be baseline-pinned, failing only on new violations.** A
bare "no chunk over N characters" assertion fails immediately on all 753
existing ones and is unlandable — the same trap that has #229 stuck.

**Built 2026-08-08, with one addition the plan did not specify.** The
policy and the measurement had to go in *different* files, because the
counts pattern this copies regenerates its snapshot from the DB — and a
gate whose baseline is regenerated the same way blesses every new
violation and checks nothing. So: thresholds and the reviewed
`known_coarse` baseline live in `manifest.yaml` (hand-edited),
measurements in the generated `data/authors/chunk_granularity.json`. Both
dimensions the issue names are gated — per-pair `max` (8,000) and `mean`
(3,000) — because a max-only gate misses a uniformly coarse work, which is
the Epictetus asymmetry. 94 pairs are on the baseline; `tolerance_pct: 5`
keeps an ordinary text edit from failing CI, and a stale entry fails as
loudly as a new violation so the list shrinks as part 2 lands.

**Part 2, re-chunk the clear parser failures only**: Aeschylus
*Agamemnon* (eng), Hobbes *De Cive* and *Leviathan* (lat), Epictetus
*Discourses* (eng, where **four** chunks hold 97% of the text — see the
correction below). The Aquinas commentaries are **out of scope** — their
coarseness is a real structural level, and changing it is a
chunking-design decision, not a bug fix.

**Corrected 2026-08-08 while implementing #176's baseline.** This plan and
#176 both say "one chunk holds 97% of the English *Discourses*", from the
issue's `max=560,187`. No chunk that large exists, anywhere in the corpus:

```
$ sqlite3 data/index.sqlite "SELECT max(length(text)) FROM chunks"
151427
```

The work has 85 chunks (not 81) and its four largest are 151,427 /
146,461 / 131,035 / 129,821 = 558,744 characters, 97% of its 573,263 — so
the *proportion* holds and the *singular* does not. The earliest snapshot
on disk, `data/snapshots/20260808T013610Z-…`, already reads 85 / 151,427,
so this is not recent drift. Consequences, both material:

1. A part-2 fix verified by "the mega-chunk is gone" would have declared
   success with three 130,000-character chunks still in place.
2. The granularity baseline would have been pinned at 560,187 — a ceiling
   3.7× the real maximum, so a genuine regression up to half a million
   characters would have passed the gate silently. It is pinned at 151,427.

Corrected on the issue as well.

### 4-op's scope, corrected 2026-08-15 while scoping part 2

**Measured before opening the window, and it does not survive.** Three
findings, each changing what part 2 *is* rather than how it is run.
Recorded on #176 as well.

**1. Hobbes is not a parser failure.** Part 2's scope above reads
"re-chunk the clear parser failures only: Aeschylus *Agamemnon* (eng),
Hobbes *De Cive* and *Leviathan* (lat), Epictetus *Discourses* (eng)".
Two of those four are deliberate. `src/minerva/sources/hobbes_la.py` says
so in its module docstring — "Each chapter becomes one ``Chunk``. The OCR
is noisy enough that finer-grained per-article chunking would be
unreliable" — and the parser does exactly that:

```
Leviathan: 47 chunks   (I-XLVII = 47 chapters)   max=127,001 mean=17,632
De Cive:   18 chunks   (I-XVIII = 18 chapters)   max= 71,878 mean=26,356
```

47 for 47 and 18 for 18. Re-chunking these overrides a stated trade-off,
which is the same *kind* of decision this document already excludes
Aquinas for. **What would have gone wrong:** part 2 would have reversed a
documented choice as though it were a bug, and rediscovered the
OCR-reliability question from the output.

**2. The two genuine failures have different causes, and neither is the
one #176 names** ("a parser that found no structural divisions and
emitted the whole document"):

- *Aeschylus* — `tei_drama.py` chunks on leaf `<div type="textpart">`
  and its siblings prove the strategy works (Eumenides eng 54 chunks /
  avg 967; Persians eng 64 / avg 565). Agamemnon eng alone yields 1 chunk
  of 82,256. One file, not the strategy.
- *Epictetus* — a different path entirely, `tei.py`'s `_ChunkBuilder`.
  `discourses_en.xml` is TEI.2 with **no milestones at all**, so
  `_detect_chunk_boundary_units` returns an empty frozenset and the body
  becomes one chunk. Its docstring calls that case "rare". The structure
  it ignores is present: `div2[type=chapter]×96` in body0 alone. So the
  fix is a fallback to `div[type=chapter]`, not a re-source.

**3. It is five parsers, not one.** 111 work/lang pairs exceed the
8,000-char threshold (105 excluding Aquinas), across five ingest paths:

```
.txt 13,511 chunks · .html 11,949 · .xml 5,277 · .pdf 1,585 · .epub 754
```

**The useful discriminator is raggedness, not coarseness** — max/median
chunk size *within* a work. A working parser is uniform; a failure spikes:

```
ratio >= 20x:  59 pairs   ragged  -> parser dropping structure on an input
ratio <  20x:  31 pairs   uniform -> a granularity choice, Hobbes-shaped

  1211x Epictetus Discourses    eng  n=  85 median   125 max 151,427
   105x Nietzsche Nachg. Frag.  deu  n=3,345 median  311 max  32,778
    51x Hegel     Encyclopaedia eng  n= 246 median 2,311 max 118,716
```

Hobbes does not appear — its chapters are uniform, which is the point.

**Consequence.** "Re-chunk the outliers" is not one change. It is at
least five, one per ingest path, plus a per-work ragged/uniform judgment.

### The four non-XML paths, scoped 2026-08-15

The paragraph above said these "have not been investigated and cannot
currently be sized". **They now have been, and the answer is much smaller
than the pair count suggests.** Of 58 ragged pairs (max/median ≥ 20×),
**44 are `.xml`**. The other four paths hold 14 between them, and only
**5 are parser defects**:

```
ext      ragged>=20x  uniform<20x
.xml            44          15
.html            6           6
.txt             5           4
.pdf             2           1
.epub            1           0
```

**Genuine defects — 5 pairs, 3 parsers:**

| pair | evidence |
|---|---|
| Hegel *Encyclopaedia* eng (`.pdf`) | §244 is 118,716 chars ending `…Zeno of Elea, 145, 164 Zeus, 120, 221` — the volume's index. ~1,300 chars are Hegel. **#385** |
| Hegel ~~*Philosophy of Mind*~~ *Encyclopaedia* eng (`.pdf`) | §82 is 84,516 chars, ~~editorial footnotes at the head and the 1830 preface at the tail~~ — **corrected again 2026-08-15: it is ~76% Hegel**, holding all three prefaces (1817, 1827, 1830 — 64,134 chars), and it is a *front*-matter mis-split at `ord=1`, before §1, not accretion. **#385** — **corrected 2026-08-15: §82 is in the *Encyclopaedia* file, the same volume as §244, not the sibling.** *Philosophy of Mind*'s two largest chunks (§406 at 66,265 and §408 at 53,592) are genuine Hegel on mental illness; its back matter accretes onto **§577** (43,001), third in that volume. This matters because #385 proposes bounding section length as one of two fixes, and a size threshold tuned to catch §244 would relabel 119,857 characters of Hegel as apparatus. |
| Cicero *Brutus* eng (`.txt`) | 64 paragraphs, median 1,749, top five 33,241 / 28,156 / 17,701 / 15,936 / 12,604 — ~~paragraph detection failing repeatedly~~ **corrected: the source is sparsely paragraphed, see below** |
| Aesop *Babrius* grc (`.txt`) | section label is garbled apparatus criticus (`V. V1 πατὴρ conicias κἀσποίει \| 66 ἐτέρῳφϑη A, corr. Bgk`); the 22,615-char body is an index of fables — **corrected: #385's class, not this one, and the English half has the opposite defect. #398, #399** — **#398 landed 2026-08-15 by re-sourcing, not by filtering.** Babrius is First1KGreek **tlg0614**; our own `aesop_works.py` said no TEI existed because it probed **tlg1670**, which 404s. 498 chunks / 501,783 chars → 285 / 71,217, zero apparatus markers, real `1.N.¶M` locators, and the garbled `book` label disappears without a locator fix. **#399 landed the same day**: the English extractor's `_PERRY_REF` was dropping half the fable boundaries (81 of 142 matched), so 92 of ~143 fables were recovered; loosening it gives **131**, and a `fable` locator takes the pair from 2,139 chunks at a 44-char median to 131 at 796. |
| Hobbes *De Cive* eng (`.txt`) | the dedicatory epistle emitted as a single 10,709-char `¶1` |

**Faithful to a real source unit — not defects:**

- **Augustine *De civitate Dei*** — the apparent gaps are in the **source**,
  not the parser. Source markers: 600; corpus chapters: **600**; every book
  matches exactly. `[CIV.22.5]`–`[CIV.22.11]` and `[CIV.18.32]`–`[CIV.18.43]`
  are simply absent from `civitate_dei.txt`, and the 53,414-char chunk
  reproduces its source span (53,428, the difference being the marker line).
  Coarse addressing is a re-sourcing question, not a chunking one.
- **Spinoza** `E I, App.` — the real Appendix to Part I, one undivided unit.
- **Kant** *Anfangsgründe* — a real chapter.
- **Nietzsche** *Nachlass* `NF-1888,24[1]` — one fragment that happens to
  contain an entire *Ecce Homo* draft. The fragment id is the citable unit.
- **Hegel** *Elements* `§140 Remark` (`.epub`) — genuinely one of the longest
  Remarks in the work.
- **Locke** *Essay* — an 8,643-char paragraph, barely over the threshold.

**#385 is a different defect class and must not be folded into #176.**
#176 is granularity — units too coarse but the right *text*. #385 is
apparatus ingested *as* text: splitting §244 into ten 12,000-char pieces
would yield ten index chunks instead of one. Same window, separate fix,
separate issue — the relationship #177 already has to this family.

**Recommendation, not yet taken: narrow 4-op to the TEI path's ragged
pairs** (Epictetus and the tragedians, ~5,277 chunks, one parser), land
it with #298 and #383 in one window. The five non-XML defects are now
sized and can be scheduled on their own merits; three of them
(Cicero, Aesop, Hobbes eng) are single-work parser fixes, and two are
#385.

#### Cicero *Brutus*, worked 2026-08-15 — not a detection failure

The table above calls it "paragraph detection failing repeatedly". The
splitter detects every blank line the file has; the file is simply
paragraphed sparsely in one half and not the other:

```
BRUTUS: chars=251,812  blank-line breaks= 66  paras= 65  median=1,726  max=33,241
ORATOR: chars=206,726  blank-line breaks=205  paras=199  median=  744  max= 5,039
```

Same file, same splitter, same translator — Jones runs Cicero's dialogue
continuously, and the largest "paragraph" is 461 lines with no break in
it. There is nothing to detect better. **What would have gone wrong:**
the fix would have been sought in `_HEADING_RE` or the blank-line regex,
where the defect is not, and a working splitter would have been tuned
until something else broke.

What the source *does* carry is speech turns — `…"--"…`, 148 of them
across the Brutus — so a paragraph over the cap now splits there, and an
oversized turn splits again at its sentence ends. **The cap is opt-in per
work** (`CorpusWork.max_paragraph_chars`), because this same splitter
serves Hegel's `§244`: a global rule would have done to that section
exactly what the #385 row forbids. Measured: 270 → 288 chunks, max
33,241 → 7,958, chunks over 8,000 10 → 0, and 21 of the 22 Cicero
work/lang pairs byte-identical. The pair leaves `known_coarse` at the
window (mean 1,599, max 7,958 — under both thresholds).

#### Babrius, worked 2026-08-15 — one of the five "genuine defects" is two, and neither is this issue's

The row above lists Babrius grc among 4-op's parser defects, on evidence
that already describes a different defect class: "the 22,615-char body is
an index of fables". Read before writing a split for it, and the split
would have been wrong.

**Greek — #385's class, at 409 chunks rather than one.** Apparatus
criticus is interleaved with the verse throughout, because the source is
a critical edition that prints each fable's apparatus beneath it:

```
under 'V. V1 πατὴρ conicias κἀσποίει | 66 ἐτέρῳφϑη A, corr. Bgk':  409 chunks, 450,696 chars
elsewhere (¶1 … ¶89):                                               89 chunks,  51,087 chars
chunks with >=3 apparatus markers: 100 of the 409, and 25 of the other 89
```

Splitting the 22,615-char chunk yields three apparatus chunks instead of
one — the exact objection this document already records against folding
#385 into this issue. Filed as **#398**, which also carries the separable
locator half: `_HEADING_RE` matched an OCR'd apparatus line as a chapter
head, so those 409 chunks cite as `V. V1 πατὴρ conicias …, ¶N`.

**English — the opposite defect, and the gate cannot see it.** ~~1,823 of
2,239 chunks are under 100 characters, median 44~~ — **corrected
2026-08-15 verifying #399: that row is `Aesop|*|eng`, not Babrius.** It
sums in the 100 correctly-chunked Phaedrus eng chunks; Babrius alone is
`n=2,139 median=44 mean=71 under-100=1,813`, which is *finer* than the
figure quoted, not coarser. The cause holds — the Davies scan carries
OCR-inserted blank lines (2,307 breaks in 6,171 lines) and the splitter
emits one chunk per blank-line paragraph, correctly. Filed as **#399**,
where the correction is posted. Worth noting for the gate's own sake:
`max_chunk_chars` and `max_mean_chunk_chars` bound coarseness only, so a
work can fragment to 44-character chunks and pass. This page has been
treating the gate as covering granularity; it covers half of it. **Now
filed as #404** rather than left as an observation here.

~~**What would also have gone wrong:** #399 proposes accumulating lines to
the next `[Fable N]` marker. The file carries **92 markers for ~143
fables** … so that fix silently merges the ~51 unmarked fables into their
predecessors.~~ **Corrected 2026-08-15 while landing #399: that was my own
error, and it pointed away from the real fix.** The 92 markers are
consecutive 1–92 with no gaps, so nothing was there to merge. The missing
fables were absent from the *extraction*, not the scan: `_PERRY_REF`
matched 81 of the 142 Perry-index lines that mark fable boundaries, and
loosening it recovers 131. Trusting this paragraph would have sent the
next reader looking for a merge policy governing text that is not in the
file.

**What would have gone wrong:** applying #397's `max_paragraph_chars` to
Babrius — the obvious next step, since it was next in the same list —
would have made the Greek worse by multiplying apparatus chunks and done
nothing at all for the English, whose chunks are already 44 characters.

#### The `.xml` path, worked 2026-08-15 — and it is **three** parsers, not one

Taken, and the parenthesis above is wrong twice. The 44 ragged `.xml`
pairs are split across `tei_drama.py` (39, the tragedians — PR #393),
`tei.py` (3, Epictetus's English — PR #396) and `tei_p5.py` (2,
Aristotle's *Problems* and *Parts of Animals* in Greek). Both fixes are
parser-only; neither has touched the database.

**The two `tei_p5.py` pairs are not defects, and this section's own
discriminator says they are.** The table above reads "ratio >= 20x →
parser dropping structure on an input". Measured:

```
problems:         n=889 median=359 max=10,269  chunks over 8,000: 1
                     book='30' section='30.1.¶1' len=10,269
parts_of_animals: n=466 median=395 max= 8,474  chunks over 8,000: 1
                     book='4'  section='4.1.¶1'  len= 8,474
```

`tei_p5.py` emits **one chunk per `<p>`** — the finest unit these files
carry. Each work has exactly one paragraph over the ceiling, and the
ratio is high because the median paragraph is ~360 characters. That is
the Hobbes case in miniature: a real source unit that happens to be long,
which this document already excludes from part 2's scope. **What would
have gone wrong:** the `.xml` path would have been left open pending a
`tei_p5.py` fix that has nothing to fix, and the natural "fix" — splitting
a paragraph mid-sentence — would have damaged a working parser.

So the `.xml` half of 4-op is **done pending the window**: 42 pairs
re-chunked, 2 correctly left alone. What the two PRs deliberately left,
~~both blocked on the same locator question,~~ is #394 and #395.

**Corrected 2026-08-15, closing out #395: they were never blocked on the
same question, and treating them as one pair is what kept the cheap half
sitting in the backlog.** #395's *Fragmenta* was not missing a locator —
its body carries 111 milestones numbering Schenkl's fragments and the two
Stobaeus gnomologia, which `_detect_chunk_boundary_units` discarded for
not being `section`/`bekker page`/`card`. Honouring the source's own units
took it from one 25,244-char chunk to 111, and the "check the `<p>` runs
against Schenkl's numbering" the issue asked for was never needed. #394's
*Discourses* eng has no milestones at all and nothing numbered below
`chapter`, so its locator genuinely had to be chosen: **`IV.1a`, decided
2026-08-15** and recorded on the issue. **What would have gone wrong:**
whoever unblocked #395 from its markup would reasonably have expected the
same trick to unblock #394, and gone looking for sub-chapter markers that
are not there — after designing the fix around them. The property that
made the misdiagnosis reasonable is filed as #405.

**Two things to settle *before* this window opens, added 2026-08-09.
Both are cheap now and expensive afterwards, which is the whole reason
they are written here rather than left to whoever runs it.**

- ~~**#314 must land first.**~~ **Done — #314 landed 2026-08-15 as PR
  #382 and the issue is closed.** The reasoning stands and is worth
  keeping: this window re-lemmatizes, #314 was a defect in the lemma
  *writer*, and running the window first would have baked its output in.
  The batch table above has recorded it as landed since it merged; this
  line kept the imperative, which is the one a reader opening the window
  would act on. **Corrected 2026-08-15 while scoping that window.**

  Worth knowing if it is ever re-checked: the defect was `ara`-only —
  every other language measured 100.00% correct on the same audit — and
  no Arabic corpus churns in this window, so it would not in fact have
  gated *this* re-ingest even had it still been open. The prerequisite
  was right for the general case and over-broad for this one.
- ~~**Decide whether the Marx corpus gets a chrome audit, and decide it
  now.**~~ **Done — the audit ran on 2026-08-15 and its finding is #383.**
  This entry described an unexamined area with a deadline; the area has
  been examined. All three layers of the 2026-05-31 cleanup were checked
  in one read-only pass: **(a) Gutenberg site chrome — 0 chunks**,
  **(c) duplicate paragraphs ≥60 chars — 0**, and **(b) 33 chunks of
  Internet Archive crawl-provenance boilerplate**, all in *Die deutsche
  Ideologie*, carrying 198 `chunk_lemmas` rows, 33 embeddings and **0**
  `cross_references`. Row 4-op-bis above has recorded this since it was
  filed. **Corrected 2026-08-15 while scoping the window**, for the same
  reason as the entry above it: the batch table knew and the checklist
  did not, and the checklist is the half that gets acted on.

  The decision the entry asked for has therefore been taken, and it is
  the one this entry predicted: #383 costs nothing extra inside the
  window — same re-ingest, same refs rebuild, and with 0 cross-references
  nothing to re-anchor — so it rides along rather than buying its own
  slot.

  Kept from the original entry because it is still the reason the audit
  was worth running: #298 audited a single string,
  `Seitenzahlen verweisen auf:`, and the 2026-05-31 round had found
  **three** distinct chrome layers.

#298's own corpus repair rides here too — 745 Marx `chunk_id`s, for the
reason recorded in batch 5-bis.

Part 2 is an operator job needing its own session:

1. `scripts/snapshot-db.sh chunk-regranularize`
2. Measure churn by aligning parser output **positionally**. Never join
   before/after on `section` — it repeats per book and inflated a previous
   measurement 20×.
3. `minerva index --incremental --corpora <those>`
4. `minerva embed` (incremental by default), then `terms lemmatize`.
   **Corrected 2026-08-08: this step used to read "`--n-process 1` for
   `lat` until batch 2 lands".** Batch 2 has landed (PR #286), so the
   default `--n-process 4` is now correct for every language —
   `Lemmatizer._safe_n_process` (`src/minerva/lemmatize.py:560`) probes
   the payload before entering the pipe and downgrades to 1 with a notice
   on stderr where spawn cannot pickle it. Passing `--n-process 1` by
   hand now just makes the pass slower for no reason.
5. Full refs rebuild: rules, then `--strategy embed-verify`, then
   `--strategy llm-verify`. Source-side chunk churn invalidates anchors;
   `refs build` alone is not enough.
6. **Remove each re-chunked pair from `granularity.known_coarse` in
   `data/authors/manifest.yaml`.** The gate fails on a stale baseline
   entry as loudly as on a new violation, so a work that has been fixed
   but left on the allowlist breaks `make check-authors` — which is
   deliberate, and is what keeps the list shrinking. Keys are
   `author|title|lang`.
7. `make generate-authors` and commit, including the regenerated
   `data/authors/chunk_granularity.json`.

**Status, 2026-08-08: part 1 landed in PR #292; part 2 has not.** This is
the one place the document records state, against its own rule at the top,
because the open-issue list cannot express it: #176 is open, and reading
only the issue list would suggest the gate still needs building. Nothing
else here is tracked twice.

Part 1 carried `Refs #176`, so the issue is still open by design. Part 2's
PR is the one that should carry the closing keyword for it.

**Written that way on purpose, and the reason is worth reading.** An
earlier revision of this line spelled the keyword out next to the issue
number. That sentence went into a squash-merge commit message, GitHub's
parser read the keyword out of the surrounding prose — backticks are no
protection — and shut the issue on the spot, three minutes after the same
paragraph explained that it must stay open. Reopened by hand. Never put a
closing keyword adjacent to an open issue's number in any text that can
reach a commit message, including this document.

**And this paragraph broke its own rule until 2026-08-09**, which is the
best evidence that the rule is easy to break: the sentence above read
"…and clos&#101;d #176 on the spot", a closing keyword directly against an
open issue's number, sitting inside the warning against exactly that. It
never fired only because GitHub parses commit messages and PR bodies, not
file contents — so it was one quotation away from repeating the incident
it describes. Found by grepping this file for
`(close|fix|resolve)\w*\s+#\d+` before a commit; worth doing again
whenever this page gains a paragraph. Two hits are benign, so do not
spend the check on them again: one names #264, which is closed and
cannot be re-closed, and one names #229, which is a **pull request** —
closing keywords act on issues only.

**Corrected 2026-08-15: the sentence above said those were the only two
hits, and two more were live at the time it was written.** Both sat
against **open** issues, and both have been reworded in this edit:

| line | shape | issue |
|---|---|---|
| ~115 | a closing keyword used as a *noun* — "one of the three &lt;keyword&gt;s &lt;issue&gt; offers" | open |
| ~3054 | a sentence quoting the literal trigger, keyword against number | open |

Neither the keywords nor the numbers are reproduced here, and the HTML
character-entity escape this page uses two paragraphs up is **not** the
way to reproduce them. An entity spliced into the middle of a keyword
renders as that keyword, and *scans* as the keyword followed by the
entity's decimal code read as an issue number — `make check-pr-link`
rejected a body of that shape on PR #396, naming an issue number nobody
had typed. Safe in a file, which GitHub never parses; a fresh hazard the
moment the paragraph is quoted into a PR body, which is the one thing
this page's paragraphs are for. Describe the shape instead.

Neither had fired, for the same reason the paragraph above gives: GitHub
parses commit messages and PR bodies, not files. But this page is quoted
into PR bodies constantly — that is what it is *for* — and either
quotation would have shut an open issue silently. **What would have gone
wrong had the "both are benign" line been trusted:** the grep would have
been skipped as already-done, which is precisely how these two survived
the round that wrote the warning. Re-run it, and check each hit's issue
state rather than the list here — a benign hit stops being benign when
its issue reopens.

---

## Batch 5 — perseus scraper verification (#151, #152)

**Landed 2026-08-08.** Both issues closed; four new issues filed
(#297–#300) and corrections recorded on both. The measurements are in the
PR body and in each script's docstring; what follows is the plan as
written, annotated where it was wrong.

Both hold values written in #149 that were never checked against live
pages. Both scripts are manual one-shots nothing imports, and both raised
`NameError` before #149, so neither can have contaminated the corpus
through this path. `perseus/**` is coverage-excluded, so no Sonar gate
applies.

**Confirmed: no contamination, on every path checked.** The committed
`deutsche_ideologie.txt`, the six PG-DE files and all 14 Cicero Latin
files carry none of the chrome the broken skip-sets let through, and the
live index has none of it either. The defect was an *inert guard*, not a
dirty corpus.

**Corrected while implementing — `data/*` is gitignored, so "fetch the
missing work" is an operator action, not a commit.** The plan and #151
both describe fetching `de_officiis_lat.txt` as filling a gap in
`data/cicero/raw_la/` (15 declared, 14 present). It does — but in the
*local* data tree only:

```
$ git ls-files data/cicero | wc -l
0
$ git check-ignore -v data/cicero/raw_la/de_officiis_lat.txt
.gitignore:13:data/*	data/cicero/raw_la/de_officiis_lat.txt
```

So the file cannot ride along in the PR, CI cannot verify it, and a fresh
clone will not have it. Had this been trusted, the batch would have been
reported as "gap filled" on the strength of a file no reviewer could see.
The work is real and done locally (715 lines, 237,829 bytes, three Libri,
ending at the true `[121] Habes a patre munus, Marce fili`); it is staged
for the next ingest on that machine, and re-fetching it elsewhere is one
`--only` invocation.

- **#152** — fetch one page each from projekt-gutenberg.org (Marx) and the
  archived mlwerke.de `me03_NNN.htm`, inspect what `_extract_paragraphs`
  returns, and confirm or extend `_SKIP_CLASS_TOKENS` in
  `perseus/download_marx_pgde.py` and `perseus/download_marx_archive.py`.
  Expect layers: the Kapital MEW re-source found three (site chrome,
  Wayback wrapper, intra-file duplicate paragraphs). If the wrapper needs
  more than class tokens, note that in the docstring rather than widening
  the set — `"footer"` and `"navbar"` are already generic enough to eat
  real content.

  **Measured: worse than "some tokens are stale". Of the eleven tokens
  across the two scripts, exactly one matched anything.** All seven in
  `download_marx_archive.py` matched **zero** elements on all three of
  its sources, and three of four in `download_marx_pgde.py` did too
  (`site-header` was the only live one). The reason no widened class set
  can fix the wayback half: the toolbar carries **no class at all** — it
  is keyed on `id` (`id="wm-ipp"`, `id="donato"`). The guidance above was
  right that the wrapper needs markers beyond class tokens, and the
  answer was `skip_id_tokens` plus web.archive.org's own
  `<!-- BEGIN/END WAYBACK TOOLBAR INSERT -->` boundary comments, because
  attribute skipping alone still leaked — see #297.

  The predicted third layer was there: PG-DE renders each chapter body
  **twice**, text-identical, so the pre-fix parse emitted every Marx
  paragraph twice. Taking the body's own container
  (`div.book-reader__chapter-content-wrapper`) both de-duplicates it and
  survives WordPress theme churn, which enumerating chrome classes does
  not — after widening the set to every chrome class actually present,
  four paragraphs still came through.

  And the caution about generic tokens was well aimed: `sidebar` would
  have been harmless only by luck, since PG-DE's one `sidebar`-ish token
  is `no-sidebar` **on `<body>`** — a substring match there empties the
  document. Token matching is exact per whitespace-split token; there is
  now a test pinning that.
- **#151** — fetch the one genuine gap, `de_officiis_lat.txt` (15 declared
  works, 14 present), which exercises the multi-Liber path for real.
  Dry-run the other 12 works **to a scratch directory** and diff. Decide
  and encode whether per-Liber page titles and Arabic section markers are
  matched or deliberately diverged from; `_ROMAN_ONLY_RE` already filters
  the Roman ones and the Arabic are the same class of artifact.

  **Decided and encoded: filter the markers, and do *not* touch the
  titles.** `_ROMAN_ONLY_RE` was `^[IVXLC]+$`, which caught only the bare
  form — 18 of the 543 markers present across a full 15-work re-fetch,
  3%. The dotted Roman form (`XIII.`) is the commonest at 381, Arabic adds
  144, and De re publica carries 46 `(*****)` lacuna sigils. The
  committed files contain **zero** of any form, so the lost original
  filtered them all. The widened filter also had to be applied to the
  root page, not just sub-pages, which is where the 18 survivors were.
  Result: `de_amicitia` went from 70.5% to **100.0%** line-identical,
  `topica` stays 100%, and 11 of 14 works are now ≥97%.

  **Corrected: #151's "per-Liber page titles absent from the
  reconstruction" is false, and acting on it would have been actively
  harmful.** The reconstruction emits them correctly wherever the source
  still has them — `de_legibus` produces `M. TVLLI CICERONIS De legibus -
  Liber I` and `- Liber II` exactly as committed. Only De natura deorum's
  Liber II and III are missing, and those sub-pages now contain no
  `M. TVLLI` string at all upstream; the committed file preserves titles
  la.wikisource has since deleted. Had the issue been trusted, the fix
  would have synthesised per-Liber titles — fabricating source text, and
  injecting titles into the ~10 works that never had them, churning their
  `chunk_id`s to "fix" two lines in one work.

  Also worth not re-deriving: the committed Latin files are
  **post-cleanup** artifacts (`scripts/clean-cicero-chrome.py` strips a
  title/breadcrumb header after the fetch), so a raw scraper-vs-committed
  diff conflates two transformations.

**Do not re-run either script over the committed corpus.** Residual
differences would churn `chunk_id`s and cost those works their embeddings,
lemmas and cross-references. Byte-identity is unreachable in principle —
la.wikisource has changed since the May 2026 fetch — so the target is
"correct and structurally stable", not "reproduces the old bytes".
Honoured: every fetch in this batch went to a scratch `--data-root`, and
nothing was written under `data/` except the one missing work.

**One process note worth keeping.** A half-finished version of the
void-tag fix — guarding `handle_starttag` but not `handle_endtag` — turned
a latent bug into an active one, letting la.wikisource's `ws-noexport`
header chrome (`EPUB MOBI PDF RTF TXT`, `fons: incognitus`) into 15 of 15
Cicero files. The original code leaked none of it. The new fixture test
for the self-closed `<br/>` case is what caught it, before any of it
reached `data/`. Asymmetric guards on a paired counter are the failure
mode; test both halves.

Second process note: a background dry-run silently did nothing because
the backgrounded shell did not inherit an earlier `cd`, and
`grep -rl` over the missing output directory returned "0 chrome, 0
markers" — a clean bill of health measured against an empty set. Check
that a verification actually ran over files that exist before believing
its zero.

---

## Batch 5-bis — perseus follow-ups (#297, #298, #299, #300)

**#297 and #300 landed 2026-08-09. #298's parser half landed and its
corpus half is an operator step. #299 stays open, with its premise
corrected.**

### #297 — the skip-depth counter, replaced by a tag stack

The fix the issue calls "the real fix", and it is small: push the tag
name on entering a skip, and on an end tag unwind to the innermost
matching entry instead of decrementing. An end tag naming nothing open
is then dropped, which is what a browser does and what stops a stray
`</form>` from ending a `<div>` skip.

Two things the issue did not have, both found by writing the tests:

- **The counter fails in the opposite direction too, and no one had
  noticed.** `<div class=chrome><span><p>junk</div>` — unclosed
  descendants inside a skipped subtree — leaves the counter at 2 when
  `</div>` arrives, so the skip never ends and **the entire rest of the
  document is discarded**. #297 documents only the early-exit direction
  (chrome leaking out). Truncating the stack rather than popping one
  entry is what covers both, and a fix that only ignored unmatched end
  tags would have left this half live.
- **The blast radius is 5 scrapers, not 8.** The issue lists
  `download_descartes_wikisource`, `download_spinoza` and
  `download_augustine` among the callers passing `skip_class_tokens`.
  They do not — each carries its own private `_ParagraphExtractor` that
  predates the shared class and skips by tag name only:

  ```
  $ grep -rln "skip_class_tokens\|skip_id_tokens" perseus/*.py
  perseus/_download.py
  perseus/download_cicero_wikisource.py
  perseus/download_marx_archive.py
  perseus/download_marx_pgde.py
  perseus/download_pascal_fr.py
  perseus/download_rousseau_fr.py
  ```

  Material because a fix "verified across eight scrapers" would have
  been verified across three that cannot reach the code.

  **Corrected while filing 5-ter: it is *two* private copies, not
  three.** `download_spinoza.py` imports the shared class and defines
  none — the grep that found "three" hit its call site. The two real
  ones are `download_descartes_wikisource.py` and
  `download_augustine.py`, and neither carries #297's bug; they are
  tech-debt, filed as #317.

Verified on live pages: a two-work Cicero re-fetch to a scratch tree
differs from the committed files by trailing newline only, plus one
`FRAGMENTA` heading la.wikisource has since added. No chrome, nothing
lost.

### #298 — the mlwerke edition note: right defect, wrong file

The issue's Hypothesis names `perseus/download_kapital_mew.py` and
proposes reusing `_drop_mlwerke_chrome`. **Both are wrong, and neither
would have worked.** The scraper saves the raw `.htm` verbatim; the
chrome strip lives in `src/minerva/corpus/split_kapital_mew.py`, which
already has one — it just only sees `<small>`:

```
$ grep -rln "Seitenzahlen" perseus/ scripts/ src/
perseus/download_marx_archive.py
src/minerva/corpus/split_kapital_mew.py
```

The real cause is a markup variant, and it is narrower than "not in
`<small>`". 54 raw files carry the note; 37 of them wrap it in `<FONT
SIZE=2>` **outside** any `<p>`, where it never becomes a chunk. The 17
that leak open it with `<FONT SIZE=2><P>` and close the font *before*
the `</P>`, so it reaches the body loop as an ordinary paragraph:

```
</P>\n<FONT SIZE=2><P>Seitenzahlen verweisen auf: … S. 627 - 652<BR>
Dietz Verlag, Berlin/DDR 1983</FONT> </P>
```

Fixed by matching the note's own opening words, anchored to the start of
the paragraph — not by tag, because `<FONT SIZE=2>` also wraps ordinary
inline prose here, and not by substring, because Marx discusses page
references. Measured over the whole raw tree: the new rule removes
**exactly 17 paragraphs**, and a full re-split produces 7,113 chunks with
zero carrying the note.

**The 18th chunk is not this defect and needs no code.** `Lohnarbeit und
Kapital` comes from `data/marx/raw_deu/lohnarbeit_kapital.txt`, a
PG-DE-sourced text file, and `_drop_mlwerke_chrome` already removes that
line today — confirmed by feeding it the exact en-dash paragraph. It is
a stale artifact of a fetch predating the filter, which is also why its
dash differs; the issue reads the dash as evidence of a second live
code path.

**No Marx prose is contaminated — and the damage is nonetheless larger
than 18 chunks.** All 18 are *standalone* chunks of 141–162 characters
consisting only of the note; not one has real text appended to it. But
the note is a paragraph, so it takes `¶ 1` and pushes every real
paragraph in its chapter up by one. Chapter 37's opening paragraph is
`Siebenunddreissigstes Kapitel: Einleitendes, ¶ 2` in the live index and
becomes `¶ 1` once the note is gone:

```
$ sqlite3 data/index.sqlite "SELECT section, substr(text,1,40) FROM chunks
    WHERE section LIKE 'Siebenunddreissigstes Kapitel: Einleitendes, ¶ %' …"
Siebenunddreissigstes Kapitel: Einleitendes, ¶ 2 | Die Analyse des Grundeigentums …
```

So **745 chunks across the 17 chapters currently carry a paragraph
number one too high**, which is a citation defect rather than a text
one — the words are right, the address is not.

**Corrected 2026-08-09, same day, on this page and on PR #315: both said
"the 17 Band III `chunk_id`s change".** `section` is an input to
`_make_chunk_id`, so renumbering churns the id of every body paragraph in
those chapters, not only the 17 removed:

| | |
|---|---:|
| pre-fix chunks from the 17 files | 790 |
| post-fix chunks | 773 |
| **`chunk_id`s the fix introduces** | **745** |

The 28 that survive are footnote chunks, whose section is `Fn. (n)` and
carries no `¶`. Had the 17 figure been trusted, the operator step would
have been sized as a trivial repair and would have silently orphaned 745
chunks' embeddings, lemmas and cross-reference anchors.

**The corpus half is an operator step and did not land.** Repairing it
means re-ingesting the marx corpus — and `--only` replaces
`chunks.jsonl` per *corpus*, so all three marx sources have to go in
together or the siblings are wiped. 745 changed ids require a full refs
rebuild including the llm-verify tail. That is the same shape as 4-op and
belongs in a window with it, not at the end of a code round; the 745 also
ride free there, since #285 re-derives every `chunk_id` in the corpus
anyway. #298 accordingly carries `Refs`, not a closing keyword.

**Corrected 2026-08-29: it landed, and not the way predicted.** #285's
recommended fix does not re-derive every `chunk_id` (see the correction
above this table, dated 2026-08-15) — but 4-op's window (PR #403) closed
#298 directly, ahead of and independent of #285, with the mlwerke-note
chrome measured at 0 corpus-wide afterward. The "rides free with #285"
reasoning was never exercised; the repair happened inside 4-op's own
window instead. Caught cross-referencing every plan-table issue against
live GitHub state while answering a backlog-completion question.

One thing checked and clean: the committed parser reproduces **7,130 of
7,130** live Kapital `chunk_id`s before the fix, so the index has not
drifted from the code by any other route.

### #299 — still a decision, but not the one the issue frames

**The premise moved and the issue's mechanism does not reproduce.** #299
concludes the 403 is "a deliberate signal from the site operator" whose
block "keys on the literal substring `minerva`". Measured 2026-08-09
across all six works, canonical UA against `foo/1.0`, every other header
held equal:

```
der-18-brumaire-des-louis-bonaparte                   minerva=200  foo=200
lohn-preis-und-profit                                 minerva=403  foo=200
lohnarbeit-und-kapital                                minerva=200  foo=200
das-elend-der-philosophie                             minerva=403  foo=200
die-heilige-familie-oder-kritik-der-kritischen-kritik minerva=403  foo=200
zur-kritik-der-politischen-oekonomie                  minerva=403  foo=200
```

The verdict is **per-URL and unstable**: `brumaire` is served to the
canonical UA on every attempt, and `lohnarbeit-und-kapital` returned 403
six times running and 200 a few minutes later. That behaves like a
bot-mitigation layer with a short-lived per-(UA, URL) verdict, not like
a substring blacklist — so "this script cannot fetch" is too strong, and
so is "the operator has decided". The docstring the batch-5 PR wrote is
corrected in this round.

**What does not change is the response.** Rotating the UA or giving this
script a private fetcher is still off the table. The three options in
the issue remain the repo owner's call; what the measurement changes is
that option 1 (accept) now costs less than it appeared to, since most of
the six are reachable most of the time. The durable engineering finding
is separate: 403 is not in `_RETRY_CODES`, so the script dies on its
first refused work with no partial output — the same gap #300 fixes for
the batch loop.

### #300 — both halves, and the redirect was checkable after all

Item 1 as the issue orders it: collect `(filename, reason)` per skip,
print a summary block, name the `--only` retry, and return non-zero.

Item 2 the issue hedges — "check *why* `urllib` did not follow it before
adding a retry". The 301 no longer reproduces, so the *why* is not
recoverable; but the redirect target is, and it is a drop-in.
`/api/rest_v1/page/html/<title>` is the deprecated endpoint and 301s to
`/w/rest.php/v1/page/<title>/html`. Measured byte-identical — same
sha1, same length — for De re publica, De officiis, Laelius de Amicitia,
Topica and the `De re publica/Liber I` sub-page, on both the space and
underscore spellings. So `_rest_url` points at the target directly,
which honours the redirect rather than masking it and removes the class
of failure instead of retrying it.

---

## Batch 5-ter — perseus follow-ups, second round (#316, #317)

**Landed as PR #453** (#317 closed; #316 narrowed and partially fixed, the
rest spawned as #452 / 5-ter-bis). Both filed 2026-08-09 while working
5-bis, both in files it edited, and both were assumed to be the
*un-generalized* half of a 5-bis fix rather than a new defect class — true
for #317, corrected twice for #316 below.

### #316 — #300's accounting fix reached one script of fourteen

PR #315 taught `download_cicero_wikisource.py` to collect what it
dropped, print a summary and return non-zero. An AST walk over every
`main()` in `perseus/` said thirteen other downloaders swallow per-item
failures inside a loop, and **twelve cannot signal failure to their
caller at all** — no value-returning `return`, no `sys.exit`:

```
downloaders whose main() swallows per-item failures in a loop: 14
…of those, unable to signal failure to the caller: 12
```

**Corrected twice on the issue while scoping the fix, 2026-08-29.** First,
the count of 12 is 11: `download_kapital_mew.py` already accumulates
per-page failures and calls `raise SystemExit(...)` at the end, which is
exactly `sys.exit()` by another name — the AST walk evidently checked for
a literal `sys.exit(...)` call and missed the equivalent `raise
SystemExit(...)` form. Second, and more material: four of the remaining
eleven — `download_perseus_aristotle.py`, `_homer.py`, `_plato.py` and
`_tragedy.py` (on any non-404 error) — do not match this row's diagnosis
at all. Their per-item `except` prints a message and **re-raises**, so one
dead work aborts the entire remaining batch rather than being isolated —
the opposite of "swallows and exits 0". Reproduced directly: stubbing the
first of nine Plato Greek volumes to a 500 wrote **0 of 9** files,
including the eight that never touch the failing URL. Applying this row's
proposed fix (add a summary + exit code to an already-isolated loop) would
have been a silent no-op for these four, since there is no isolation to
summarize. Filed separately as **#452** (5-ter-bis) rather than folded in,
since it needs a different fix — adding isolation, not reporting on
isolation that already exists.

**Landed for the real remaining seven** in PR #453: `download_descartes_objections`,
`download_first1kgreek_aristotle`, `download_first1kgreek_lxx`,
`download_hebrew_mt`, `download_ica_aristotle`, `download_sblgnt_nt`,
`download_vulgate` — via a new `_download.FailureAccumulator` (record +
summary + exit code), the shared collector this row asked for.
`download_kapital_mew.py` and `download_cicero_wikisource.py` were left on
their existing (already-correct) accounting rather than retrofitted onto
the new collector — that would be cosmetic consistency, not a fix, so it
is out of scope here.

### #317 — the two private extractor copies, and what they are *not*

The part of #297 that PR #315 scoped out.
`download_descartes_wikisource.py` and `download_augustine.py` each carry
a private `_ParagraphExtractor` predating the shared class, so none of
its fixes — the void-tag guard, the tag stack, attribute skipping —
reach them.

**Filed with no demonstrated defect, deliberately.** They skip by tag
name only, so a stray end tag cannot desynchronise their counter, and on
unbalanced markup they behave exactly as the fixed shared class does:

```
html = "<p>FIRST</p><table><tr><td>junk<p>SECOND</p><p>THIRD</p>"

download_descartes_wikisource    -> ['FIRST']
download_augustine               -> ['FIRST']
shared, after PR #315            -> ['FIRST']
```

Two corrections to what this round first assumed, both caught by running
it rather than reading it. The plan and #297's comment said *three*
private copies: `download_spinoza.py` imports the shared class and has
none — the grep hit its call site. And the copies were assumed to carry
#297's bug; they do not, which is why this is tech-debt rather than a
second instance of it.

**Landed in PR #453.** Verified against the real thing rather than only
the synthetic no-defect markup above: fetched the live Wikisource pages
(Latin/French *Principia*/*Principes*, Augustine *Confessiones* Liber I)
and compared old-vs-migrated extraction. `download_augustine.py`'s output
is identical, as expected (its start/end flush was already symmetric with
the shared class). `download_descartes_wikisource.py` diverges by exactly
one paragraph-list split — its private class flushed only on a `<p>`
*start* tag, never `<li>`/`<div>` starts, though all three are in its own
`_BREAK_END_TAGS` — but the split lands in page-title front matter with no
article marker, so the rendered `.txt` output is byte-identical before and
after (`_render_latin_principia`/`_render_french_principes` discard both
halves the same way). Both private `_ParagraphExtractor` classes deleted;
both scripts now call `_download.ParagraphExtractor(skip_tags=..., break_end_tags=...)`.

---

## Batch 5-ter-bis — the four that don't swallow at all (#452)

**Landed 2026-08-29 as PR #454**, closing #452 and (via comment, since neither
landing PR carried a direct `Closes #316`) #316 itself. Found scoping 5-ter's
fix onto all eleven scripts #316 still named, 2026-08-29 — see the
correction above.
`download_perseus_aristotle.py`, `download_perseus_homer.py` and
`download_perseus_plato.py` shared the identical shape:

```python
try:
    download_one(base_url=BASE, doc=doc, dest=path, user_agent=args.user_agent)
except urllib.error.HTTPError as e:
    print(f"  HTTP error {e.code}: {e.reason}")
    raise
except urllib.error.URLError as e:
    print(f"  URL error: {e.reason}")
    raise
```

`raise` re-raised the caught exception with no outer handler in `main()`,
so it propagated and killed the whole run. Reproduced against the real
`main()` with `download_one` stubbed to fail on the first of 9 Plato Greek
volumes: `files written: []` — zero, not eight. `download_perseus_tragedy.py`
was the same for any *non*-404 error; its per-language candidate loop
correctly treats 404 as "try the next edition," but a 500 on the first
candidate still aborted the run (reproduced: 1 of 7 Aeschylus plays written
before the abort).

Fixed by wrapping each per-item fetch in the same `record-and-continue`
shape 5-ter retrofitted onto the other eleven, using
`_download.FailureAccumulator`: record the failure, exit non-zero, name
what was lost. `_tragedy.py`'s fix is narrower, as planned — only the
non-404/`URLError` branch of the candidate loop stops re-raising; its 404
fallback is untouched. `tests/test_perseus_downloaders.py::TestDltextIsolationScripts`
covers all four (one failure test each, plus a clean-run-exits-0 test for
plato and tragedy), watched fail against the pre-fix code first. Found
landing it: 11-octies's `~~#430~~` strikethrough was wrong (#430 is still
open), corrected in the same PR.

**Found landing it, second item:** SonarCloud's quality gate failed on the
first push — `new_maintainability_rating` (all four `main()`s flagged for
cognitive complexity) and `new_duplicated_lines_density` (11.2% vs the 3%
allowed). Checked against `main` before assuming the PR caused it: three of
the four (`aristotle`/`homer`/`plato`) were already at complexity 22/15 on
`main`, flagged as "new" only because the diff touched lines inside those
functions — the same shape as 5-ter-bis's own headline. Only `tragedy.py`'s
complexity genuinely worsened from this PR's own added branch (47→61). Fixed
by extracting the batch-download loop shared verbatim across the three
dltext scripts into `perseus/_dl.py` (`run_dltext_batches`/`_fetch_one`),
and splitting `tragedy.py`'s `main()` into `_fetch_play`/`_process_play_lang`.
Gate went green (`new_maintainability_rating` 2→1, `new_duplicated_lines_density`
11.2%→2.4%) in the same PR, verified with SonarQube's own snippet analyzer
before pushing.

---

## Batch 6 — named-passage index (#182)

Two verified instances: the divided line (Politeia 509d–511e) and Meno's
slave boy (Menon 82b–85b). Both fail the same way — the query names no
work, and the passage is known by words its text never contains.

Two constraints already established on the issue, both of which hold:

- `terms` / `term_occurrences` is the **wrong** vessel. It is a
  lemma-keyed lexical glossary anchored on character offsets; "the divided
  line" has no lemma, no `source_form` in any source language, and no span
  to anchor to.
- Anything keyed on a surrogate id rots. `works.id` is reassigned by
  `--reset` (#193), and tables outside the preservation path get wiped
  (#192) — which is why `terms` is empty today despite a curator having
  authored nine Aristotle entries.

**Follow the `work_aliases` pattern** (migration 0025, issue #195). It was
built for this class of problem and satisfies both constraints: the data
lives in code (`src/minerva/authors/work_aliases.py`) keyed on the natural
key `(author, works.title)`, and is re-materialized into the DB on every
index run, so it cannot rot and cannot be wiped.

- **Phase 0 — measure before building.** `work_aliases` already resolves
  an arbitrary string to a `work_id`, and `detect_work`'s matcher requires
  every significant token of the name to appear in the query. On a scratch
  branch, add "the divided line" → Politeia and "slave boy" → Menon as
  aliases, then re-measure both queries through the real chat ordering.
  #182's own numbers suggest work-level scoping alone reaches rank ≤3
  (work-scoped queries already rank the divided line at 3), in which case
  the table's remaining value is semantic honesty plus section ranges for
  citation, not retrieval. Decide against that number, not in advance.

  **Measured 2026-08-08, and the answer is: build it. Work resolution is
  necessary and sufficient; the rank estimate above is optimistic.**
  Measured through `prepare_chat_turn`'s own sequence — `detect_corpus` →
  `strip_author_keywords` → `detect_work` → `retrieve_passages` — at
  `top_k=6`, `lang=eng`:

  | query | corpus | work_id | rank |
  |---|---|---|---:|
  | `the divided line` | None | None | absent |
  | `the divided line in the Republic` | plato | 941 | **6** |
  | `Where does Plato set out the divided line?` | plato | None | absent |
  | `Plato's divided line` | plato | None | absent |
  | `the slave boy` | None | None | absent |
  | `Meno's slave boy` | plato | 919 | **2** |
  | `Where does Socrates question the slave boy?` | None | None | **2** |
  | `the Copernican revolution` | None | None | absent |
  | `Kant's Copernican revolution` | kant | None | 5 |

  The failure tracks work resolution and nothing else: every query that
  resolved a `work_id` returned the passage, every one that did not is
  absent bar the Socrates phrasing, which is discriminating on its own.
  So Phase 1 as designed — a label consulted where `_best_title_matches`
  runs — is the fix, and **keeping the section range out of the retrieval
  filter stands**.

  Two corrections to the paragraph above. **Rank 6, not 3.** Inside
  `top_k` but at its edge; one more competing chunk pushes it out. That
  argues for having the range available as a tiebreak — an enhancement,
  not the fix. **And one of #182's two instances is already fixed:**
  `Meno's slave boy` resolves `work_id=919` today and returns the passage
  at rank 2 with zero apparatus in the top 6, and `the divided line in the
  Republic` — listed in #182 as absent — is now rank 6. Presumably #164's
  `title_local` work. So the live failing set is the queries naming
  *neither* author nor work, plus `Where does Plato set out the divided
  line?`, where the author is named and stripped but no work is.

  **Do not curate "the divided line" as a `work_aliases` entry**, which is
  the shortcut Phase 0 invites. `detect_work` requires every significant
  token, so it would scope *any* divided-and-line query to the Republic,
  and the alias file's own docstring rules this out: aliases are "names a
  reader would actually type" for the work. "The divided line" is not a
  name for the Republic. That is the semantic-honesty argument for a
  separate table, and it is load-bearing rather than decorative.

  **Method warning, learned the expensive way.** Three successive
  harnesses gave three different answers here. Calling
  `retrieve_passages` directly bypasses `strip_author_keywords`, which
  lives in the *caller* — and with it disabled the divided-line query
  returns 6/6 Shorey footnotes, which reads exactly like a real apparatus
  defect and is not one. A second harness compared every case's hits
  against one case's target set. Both produced confident, wrong
  conclusions that were briefly written into #182. Any measurement here
  must go through `prepare_chat_turn`'s sequence, print the resolved
  `corpus`/`work_id` beside every rank, and assert the target set is
  non-empty.
- **Phase 1** — `named_passages`: migration `0028_named_passages.sql`
  (0027 is taken by batch 2), source of truth
  `src/minerva/authors/named_passages.py` keyed on `(author, title)` →
  `(label, section_start, section_end, tradition)`, materialized in the
  index run next to `work_aliases`.
- **Phase 1 hook** — resolve labels where `_best_title_matches`
  (`src/minerva/agent/detect.py:190`) runs, so the same conservative
  token-matching applies and #194's corpus fallback gets it for free:
  "the divided line" with nothing else named then resolves both corpus and
  work in one step.
- Keep the section range **out of the retrieval filter** for now.
  `work_id` scoping already exists end to end; a section-range filter is a
  second change the measurements do not yet call for. Use the range for
  citation and display.

Do not curate broadly on the first pass. Seed the four labels the issue
names — divided line, Meno's slave boy, Kant's "Copernican revolution",
Hegel's "master and slave" — and measure the last two, which have never
been tested. Curation scope is a decision for after those numbers.

**Landed 2026-08-30.** Built as designed above — migration 0034
(`named_passages`), `authors/named_passages.py`, a full-replace sync
next to `sync_work_aliases`, and the Phase 1 hook in
`_best_title_matches`. Two things the design above did not anticipate,
both caught by re-measuring live before shipping rather than trusting
the design:

- **Kant's Kritik/Critique is two `works` rows, not one.** Unlike
  Politeia/Menon, whose English lives in `translations.title_local` on
  the same row, "Kritik der reinen Vernunft" (deu, 1489 chunks) and
  "Critique of Pure Reason" (eng, 1138 chunks) are separate rows with no
  `work_aliases` link. Seeding the label on the German row alone pinned
  `detect_work` to a `work_id` with zero English chunks — under the
  default `lang="eng"` this returned nothing at all, worse than the
  pre-fix behaviour of searching unscoped. Fixed by seeding both rows:
  `detect_work` now ties across them and correctly refuses to pick one
  (the same-author-tie case `test_work_title_fallback_resolves_a_same_author_tie`
  already covers for titles), while `detect_corpus`'s tie fallback still
  resolves "kant" — exactly matching how the already-working
  author-named phrasing behaves.
- **Hegel's "master and slave" is not just unmeasurable, it is unsafe.**
  The design above already flagged it "unmeasured" for lack of a
  range-selectable locator. A corpus-wide collision check — run because
  the Kant finding above raised the question of what else the design
  hadn't priced — found "master" and "slave" co-occurring in Plato's
  *Nomoi* (26 chunks), Epictetus (20), Aristotle's *Politics* (18),
  Locke's *Second Treatise* (9) and more, none of it Hegel's dialectic.
  `_COMMON_TITLE_TOKENS` guards the analogous single-ordinary-word case
  for titles; nothing generalizes it to a multi-token phrase, and
  `named_passages` is 3 entries — not yet enough to justify building
  that guard for one row. Filed as #463 instead of seeded.

Live re-measurement through the real `prepare_chat_turn` sequence, all
nine phrasings from #182's own evidence table, against a clone of
`data/index.sqlite`:

| query | corpus | work_id | rank in top 6 |
|---|---|---|---:|
| `the divided line` | plato | 941 | 3 |
| `the divided line in the Republic` | plato | 941 | 4 |
| `Where does Plato set out the divided line?` | plato | 941 | 5 |
| `Plato's divided line` | plato | 941 | 3 |
| `the slave boy` | plato | 919 | 1 |
| `Meno's slave boy` | plato | 919 | 1 |
| `Where does Socrates question the slave boy?` | plato | 919 | 1 |
| `the Copernican revolution` | kant | None (correct tie-refusal) | 2 |
| `Kant's Copernican revolution` | kant | None (correct tie-refusal) | 2 |

Every previously-absent case now resolves; nothing regressed.

---

## Batch 7 — ruff reformat (#136 fact 2), last

Fact 1 is already fixed by #230: the `[tool.ruff.format]` exclusion is in
`pyproject.toml:148-156`, so `make format-py` no longer breaks
`make check`. Fact 2 is the drift plus the missing gate — **130 files**
would be reformatted as of 2026-08-08, up from 122 in the issue's audit
comment and 109 at filing. Draft PR #229 carries the full reformat and
fails Sonar at `new_coverage 64.9%` and
`new_duplicated_lines_density 3.7%`.

### Do not merge #229 as it stands

Re-checked 2026-08-08 after batch 4, because "BLOCKED" in a PR title is a
claim like any other. It holds — the gate is genuinely red, not stale:

```
$ gh pr checks 229
SonarCloud Code Analysis   fail   ...      # every other check passes
```

| condition | threshold | actual |
|---|---|---|
| `new_coverage` | ≥ 80 | **64.9** |
| `new_duplicated_lines_density` | ≤ 3 | **3.7** |

SonarCloud is a **required** check (#158), so merging this would mean an
admin bypass of a red gate — `enforce_admins` is false, so it is possible,
and it is still the wrong move. Two reasons:

1. **It is superseded by this batch's own plan.** #229 is the single
   130-file reformat; the tranche cut below exists precisely because that
   shape cannot pass. Merging it whole would land the version the plan was
   written to replace, and forfeit the one thing the tranches buy —
   knowing which files are safe.
2. **Its numbers predate batches 1–4** (last analysed 2026-08-06). Those
   batches added tests to several of the below-80% files, so 64.9% is
   stale in the *favourable* direction. Re-measure before deciding
   anything, including whether to close #229 in favour of tranche PRs.

**The drift keeps growing while this waits**, which is the argument
against deferring it forever. Measured on `main` at `38554e1`, after
batch 4:

```
$ ./.venv/bin/ruff format --check src tests | tail -1
136 files would be reformatted, 245 files already formatted
$ ./.venv/bin/ruff format --check src | grep -c '^Would reformat'
70
```

136 files / 70 under `src/`, against the 130 / 69 recorded above the same
day — every batch that adds a file adds to it.

**First move for whoever picks this up**, before writing any code:
`git rebase origin/main` on `fix/136-enforce-ruff-format`, then
`make check DIFF_BASE=origin/main` and read `check-diff-coverage`. That
evaluates the same thing Sonar does (#255), so the current coverage
position is knowable locally without burning a CI run — and the tranche-1
file list should be cut from *that* measurement, not from the 48/21 split
recorded below, which is itself from 2026-08-08.

**Separate PRs do work, but the cut is by file coverage, not by
directory.** Splitting by directory was already tested and cannot help:
`sonar.tests=tests` means the test files never counted toward coverage, so
the `src/` files were always the whole problem. Splitting by coverage is a
different cut, and the numbers are favourable:

- 69 `src/` files need reformatting.
- **48 are already at ≥80% coverage** on `main`. Reformatting those should
  clear the new-code gate, because the lines that become "new" carry their
  file's existing coverage.
- **21 are below 80%** and stay blocked: `lemmatize.py` (22.7%),
  `cli/terms/lemmatize.py` (68.4%), `llm.py` (70.6%), `refs/schema.py`
  (64.1%), `refs/spec.py` (75.9%), `reader/queries.py` (78.7%), the
  `authors/*_works.py` data modules at 0%, and the `corpus/split_*.py`
  scripts.

So:

- **Tranche 1** — the 48 files at or above 80%. Before pushing, run
  `make check DIFF_BASE=origin/main` and read `check-diff-coverage`: it
  evaluates the same thing Sonar does (#255), so the gate can be predicted
  locally without burning a CI run. Watch duplication too — #229 hit 3.7%
  against a 3% threshold and whether a smaller tranche clears it is
  unmeasured.
- **Tranche 2** — the 21 below-80% files, after batches 1–4, which add
  tests to several of them (`lemmatize.py`, `cli/terms/lemmatize.py`,
  `refs/schema.py`). Re-measure before assuming any specific file has
  crossed; batch tests may not lift a 22.7% module to 80%.
- **Residue** — whatever remains below 80% needs the gate decision the
  issue already frames: a Sonar-side exemption, or a visible admin push
  (`enforce_admins` is false). That is not a code problem.
- **The `ruff format --check src tests` gate lands with the final
  tranche.** It cannot be added while any file is unformatted, so #136
  fact 2 does not close until then; earlier tranches carry `Refs #136`.

One caveat to state in the PR: file-level coverage ≥80% is a strong
predictor, not a guarantee. Sonar measures the *changed lines*, and a
well-covered file's reformatted lines could still be its uncovered ones.
`check-diff-coverage` settles it per tranche before pushing.

**Tranche 1 landed 2026-08-30 as PR #465.** Re-measured from scratch
against `main` rather than reused from the 2026-08-08 numbers above, per
this section's own instruction — the drift had grown again, to **160
files** (73 `src/`, 87 `tests/`), and the 48/21 split had moved to
**52/21**: several files crossed 80% since filing (`lemmatize.py`
22.7%→74%, most `authors/*_works.py` modules 0%→100%), a couple stayed
just under (`cli/terms/lemmatize.py` 68.4%→79%, `reader/queries.py`
78.7%→79%), and three `corpus/split_*.py` scripts crossed into tranche 1
that weren't named as examples before. Tranche 1 is exactly the 52
`src/` files at ≥80% plus all 87 `tests/` files; `check-diff-coverage`
against `origin/main` landed at 89.7% (gate ≥80%) — the predicted-not-
guaranteed caveat above did materialize on six individually-≥80% files
(a handful of their own reformatted lines sit on uncovered branches),
but not enough to threaten the aggregate. The two codegen-owned files
stayed excluded (verified via empty `git diff --stat`), and the
`ruff format --check` CI gate still isn't added — 21 files remain.
**Tranche 2 (21 files) and the CI gate are still open** and need a
follow-up once those files carry more coverage.

---

## Batch 8 — PR-gate tooling (#320, #321, #322, #330, #331)

The one row here that is not about the corpus. Batches 1–7 fix Minerva;
this one fixes the harness they are worked with — the three deterministic
checks that had each failed at least once by being forgotten, and that
lived as prose competing for attention with the work itself.

Agreed with the repo owner 2026-08-09 as a round to run *before* resuming
the remaining batches, on the reasoning that a batch worked with a broken
gate has to be re-verified afterwards anyway. **Recorded here 2026-08-11**,
having previously existed only in session memory — which is precisely the
failure this document is for.

| # | what | state |
|---|---|---|
| #320 | whole-corpus invariant audit script | landed as PR #323, commit `7439713` |
| #321 | the `/close-out` command | landed as PR #328 |
| #322 | move the gates into `.claude/` hooks | landed as PR #441 |
| #330 | `scan_closing_refs` missed a documented closing form | landed as PR #332 |
| #331 | `check-pr-link` reported a false `[missing]` | landed as PR #332 |

### What #330 and #331 turned out to be

Both were found in the whole-branch review of #321's PR, and both are the
same shape one level up from the gate's own subject: **the check's inputs
are not final when it runs.** #331 is the API half — `closingIssuesReferences`
is eventually consistent, so a single read fails a correct PR. #330 is the
text half — the scanner's separator could not see a form GitHub documents.

#330's verdict was `CORRECTED`, twice, and the second correction is the
useful one:

- **In phase 1**, its framing — a hole "exactly the width of one word" —
  understated it. `KEYWORD OWNER/REPOSITORY#N` is documented closing
  syntax and the scanner matched none of it, no experiment required. Its
  proposed fix gated everything on an experiment that merges a throwaway
  PR into `main`, which does not gate the fix at all: `scan_closing_refs`
  feeds the `hazard` check and nothing else, so its error directions cost
  differently and widening is right either way.
- **Mid-implementation**, that asymmetry argument turned out to be half an
  argument. It says over-matching is cheap without ever pricing it. Priced
  across all 760 PR texts in the repo, a one-word filler matches 6 texts
  the shipped scanner does not — **all 6 false positives**, against zero
  real occurrences of the form it was meant to catch. Two shapes are
  endemic: a `Refs` line after a sentence ending in "fixed.", and this
  repo's own `/close-out` command name before a bracketed number. A gate
  that flags the sanctioned non-closing form is a gate people learn to
  override, so the filler was built, measured and removed.

The documented qualifier stayed: **zero** behaviour change across the same
760 texts, so it is purely additive.

The lesson for the rest of this page, which has now happened twice: an
argument about which direction an error should lean is not a measurement,
and this document has a track record of claims made from an issue's title
rather than from the diff. Both #330 corrections came from running the
thing over the whole corpus of PR texts rather than over the examples in
the issue.

### Batch 8-bis — the gate's own blind spots (#333, #334)

Found working the above, in the file it edited.

- **#333** — whether GitHub's *merge-commit* parser acts on
  `KEYWORD <word> #N`. Still unmeasured, deliberately: the answer needs a
  merge into a default branch, and `main` should not carry a junk commit
  for it. Run it in a scratch repo. The PR-body path is backstopped by the
  `unexpected` check; the merge-commit path is backstopped by nothing.
- **#334** — `main()` had no test, so the retry's only real caller was
  unwatched. `scripts/**` is coverage-excluded, so neither
  `check-diff-coverage` nor Sonar had anything to say about it. **Landed as
  PR #336**, which extracted a `GitHubReader` seam and added nine tests.

Neither touches the DB or the coverage gate, so like 5-bis this row is
**unordered** — it can run at any point, including alongside another batch.

#### What #334 got wrong, and the pattern it belongs to

Verdict `CORRECTED`. The defect was real and is now *demonstrated* rather
than argued: mutating the retry's `reads == 1` branch to answer from the
cache forever left all 40 tests passing while a live run printed `read the
link 3x` having issued exactly one query. A gate reporting that it
outwaited a lag it never waited for.

But of the four risks the issue listed as unexercised, the most concrete —
that a `--json` field typo raises `KeyError` and reports
"indistinguishable, in output, from GitHub being down" — **does not
exist**. `gh` validates the field list itself and refuses the call, so the
operator gets the most specific message the tool produces anywhere,
including the correct spelling. No `KeyError` is reachable that way at all.

Taking it at face value, the natural first test pins the `--json` string —
an assertion that a literal equals the literal on the next line. It passes
by construction, fails the day someone legitimately adds a field, and would
have crowded out the one test the mutation proves is needed. The `--json`
list is therefore deliberately **not** asserted, and `GitHubCLI`'s docstring
says why.

That is now three rows on this page whose *diagnosis* needed correcting
while the *defect* held: #262's fix would not have stopped the hang, #330's
fix would have left the documented hole open, and #334 named a risk that
`gh` already covers. In all three the pointer was durable and the
explanation was not — which is the reason the `## Measured` / `##
Hypothesis` split exists, and #334 is the first where the author of the
wrong half was the same session that filed it.

### Batch 8-ter — worked examples cite live numbers (#335)

Found working 8-bis, by a grep for something else.

Four wrong PR/issue numbers across two files: `scripts/check_pr_link.py`'s
usage block claimed `328` closes nothing (it closed two issues) and cited
`330` as a PR (it is an issue), and `Makefile:160-161` carried the identical
pair. PR #332 fixed the first pair and did not grep for duplicates, so the
second pair survived it. A third instance of the same confusion — `PR #320`
for what is PR #323 — was in this document.

Nothing in `make check` sees any of it; the numbers are prose to every gate
in the repo. **May resolve as a decision not to gate it**, like #299: the
cheap fix is to stop citing real numbers, which costs the one property that
made the examples worth having — you can paste them and watch them pass,
which is how three of the four errors surfaced.

#### What 8-ter turned out to be — the wrong population

Verdict `CORRECTED`, and the correction is about *which text rots*. Landed as
PR #338, which built `make check-pr-citations`.

All four measured numbers reproduced, and all four were already fixed. The live
question was the issue's own option 2: gate the worked examples. Sweeping the
repo first — the step the issue itself flagged as "unmeasured and worth knowing
first" — showed that option would have been **green on the day it was written**.
Every runnable example was already correct, because an example is
self-correcting: paste it, watch it fail, fix it. That is how three of the
original four were found at all.

The same sweep found issue #297 cited as the pull request that carried #297 and
#300 — in `tests/test_check_pr_link.py`, in a design spec, and in the plan doc
the spec came from. PR #315 is the one. A sentence is never executed by anyone,
so nothing was ever going to catch it, and the gate's first live run found all
three: 60 citations across 201 files.

So the class is not "worked examples cite live numbers". It is **any prose
citation of a live number**, of which the runnable examples are the small,
self-correcting minority. The issue named the population that had the visible
errors rather than the one that retains them.

Two false-positive traps were priced rather than argued, which is the lesson
this page has now recorded three times. Test fixtures at 999000+ are skipped by
rule, because flagging the repo's own sanctioned numbering is how #330's filler
earned its removal. And a sentence *reporting* a wrong citation has to contain
one, so exemptions are hand-written entries with reasons — backticks cannot be
the discriminator (#293) — and a fixed entry must be removed. Exactly one entry
exists: this page's own account of the defect, three paragraphs up.

That makes four rows here whose *diagnosis* needed correcting while the
*defect* held.

### Batch 8-quater — the citation gate's blind spots (#337)

Found building 8-ter, in the globs it had just written.

- **#337** — `check-pr-citations` scans five globs and one direction.
  `src/minerva/refs/rules/quran_cite_fr.py:7` and `.github/dependabot.yml:34`
  both cite a PR and sit outside it, and the mirror-image error — a PR number
  called an issue — is unchecked. Both measure at **zero defects today**, so
  this is hardening, not a bug fix, and the cheap half is widening the globs.

Same shape as 8-bis one level down: the blind spots of a gate, found while
building the gate. Touches neither the DB nor the coverage gate, so this row is
**unordered** and can run at any point.

---

## Verification

Per PR:

```
make check          # after every edit, not only at the end
gh pr view <n> --json closingIssuesReferences \
  --jq '[.closingIssuesReferences[].number]'      # must be non-empty
```

Per batch, the end-to-end check:

1. Re-run #276's uniqueness audit — the 2 ties resolve by cosine among the
   tied pair, the 121 unique rows unchanged. Force an `LLMError` and
   confirm `backend_errors=1, parse_errors=0`.
2. `minerva terms lemmatize --lang lat --skip-aggregate` at the default
   `--n-process` completes (or warns and falls back) instead of hanging.
   Run an incremental pass twice; the second reports 0 candidates, not 419.
3. Create a `reference_targets` row with no xref, `index --reset`, confirm
   it survives. `refs_scan_state` orphan count is 0 after an index run.
4. `Non occides.` and `Ego et Pater unum sumus.` retrievable by phrase; a
   "Nietzsche" query still free of letter signatures; the granularity gate
   fails on an injected oversized chunk and passes on `main`'s 753.
5. `de_officiis_lat.txt` present and structurally consistent with its
   siblings; scratch-dir diffs for the other 12 reviewed; nothing written
   into `data/`.
6. Both measured queries reach the target passage corpus-wide with only
   the label in the query; `index --reset` does not lose the table.
7. `ruff format --check src tests` exits 0, and `make format-py &&
   make check` both pass.

Before any DB-mutating step in batches 3, 4 (part 2) or 6:
`scripts/snapshot-db.sh <reason>`. For any cleanup running more than one
`UPDATE`/`DELETE`, preview inside `BEGIN; … ROLLBACK;` with verifying
`SELECT`s first. See [MEMORY.md](MEMORY.md) for the operator rules.

### Operator step run 2026-08-09 — batches 2-bis and 3-ter

After `scripts/snapshot-db.sh 284-304-operator`
(`data/snapshots/20260809T142513Z-284-304-operator`), and after PR #306
merged so the repair matched the code that would now produce it.

**2-bis — the 906 stale rows.** Previewed inside `BEGIN; … ROLLBACK;`
first; the rollback restored both counts exactly, then the same statement
was committed.

| | before | after |
|---|---|---|
| `chunk_lemmas` | 26,156,875 | 26,155,969 |
| chunks where `token_count != COUNT(rows)` | 18 | **0** |
| *De Cive* (lat) lemma rows | 66,723 | 65,817 |
| `lemma_counts` | — | rebuilt, 4,575,612 rows in 142.2s |

**A larger defect surfaced while verifying, and it is not this one.** The
preview checked that surviving rows still address text that exists. They
do not: 241,736 rows across 32,842 chunks have `surface_end` past the end
of their own chunk. Sampling 400 chunks per language, `lat` offsets
reproduce the stored text **40.0%** of the time, `grc` 95.2%, and
deu/eng/fra 100%. Filed as #307.

> **Corrected 2026-08-09 while fixing #307 — two claims above were
> wrong, and both were mine.**
>
> **"every one of those chunks has a `text_hash` matching its current
> text — so the offsets were wrong when written rather than stale."**
> The equality is real and the inference from it is not. Every one of
> the 428,606 `chunk_lemma_state` rows carries `lemmatized_at =
> 2026-08-08 20:44:01` — one timestamp, which is migration 0027's
> backfill, not a lemmatize pass. That backfill sets `text_hash =
> text_hash(c.text)` and `token_count = COUNT(*)` from whatever rows
> already existed, so the hash certifies the text as of the migration
> and says nothing about when the offsets were written. Staleness was
> never ruled out — and it is in fact the whole of the largest
> contributor. Hegel's *Philosophy of Right* (eng) supplies 93,504 of
> the 241,736 rows, in a language whose pipeline rewrites nothing: its
> chunk `26a0b85e…` stores 516 characters and carries 6,409 lemma rows
> reaching offset 38,139, and 85.8% of them reproduce against that
> chunk concatenated with its 37 successors. It was one ~39.6 k
> chunk when it was lemmatized, was later split, and the head kept its
> `chunk_id` because that id hashes only `text[:120]` (#285). Those
> rows are #284/#285 residue, not #307. Had the "not staleness" claim
> been trusted, the #307 fix would have been scoped to make the eng
> rows correct and could not have done it.
>
> **"the hypothesis is LatinCy's deliberately-enabled
> `normer/harmonizer/uv_normalizer/remorpher` rewriting the doc."**
> Those four do not rewrite the doc: `normer` assigns `token.norm_`
> (`la_core_web_sm/functions.py:508`) and leaves `token.text` alone.
> The rewriting is in `LatinTokenizer.preprocess()`
> (`functions.py:1052`), which runs before tokenization — ligature
> expansion, macron and combining-mark removal, v→u/j→i, and
> `norm_spacing`, which **collapses every whitespace run to one space**
> and is what actually shifts the bulk of the offsets. It is the
> tokenizer, so it cannot be switched off through `spacy.load(...,
> disable=[...])` at all. The issue's third suggested direction —
> "disable the normalizers and accept worse lemmas" — would have paid
> the measured lemma-quality loss and fixed nothing.
>
> The per-language split of the 241,736 (`chunk_lemmas` joined to
> `chunks`, not sampled): eng 93,504 / lat 89,648 / grc 55,574 / heb
> 2,766 / fra 162 / deu 82. Only the lat share is #307; the rest is
> residue. And the over-run count was never a good measure of #307
> anyway — most wrong lat offsets land *inside* the chunk.

This is worth reading as a process result, not just a bug. #284's
detection query cannot see it — those chunks' `token_count` agrees with
their row count, because the pass wrote a consistent number of rows at
wrong offsets. It was only found because the repair preview asserted
something the issue never claimed.

**3-ter — the rules-hash rescan.**

| | before | after |
|---|---|---|
| authors rescanned | — | **27**, as predicted; 196,460 chunks |
| candidates emitted | — | 30,222 |
| **new `cross_references` rows** | — | **0** |
| `cross_references` | 65,899 | 65,899 |
| markers carrying `rules_hash` | 428,606 | 428,606 (28 distinct) |
| a second `refs build --strategy rules` | — | `scanned 0 chunks` |

**The zero is the result worth keeping.** #287's landing surfaced 158
references the rules already knew how to find and had never emitted,
because the cache had been hiding genuine rule changes. This rescan
emitted 30,222 candidates and inserted none of them: every one deduped
against a row already present. That is the correct outcome and it was the
prediction — no rule's *behaviour* changed here, only what the digest is
computed from — but it is worth having measured, because "the digest now
covers more" and "the digest now finds more" are different claims and
only the first is true.

Every author's stored hash equals a freshly computed
`rules_fingerprint(author)` for all 27; 0 disagree.

### Operator step run 2026-08-09 — batch 2-ter

After `scripts/snapshot-db.sh 307-309-surface-offsets`
(`data/snapshots/20260809T153108Z-307-309-surface-offsets`), and after PR
#310 merged so the pass wrote offsets the fixed code produces.

`minerva terms lemmatize --lang <l> --all` for all seven languages, one
process each, then one `terms aggregate-lemmas`. **`--all` was not
optional**: `chunk_lemma_state.text_hash` matched the current text for
every affected chunk, so an incremental pass would have skipped all of
them. One language per process, because loading LatinCy's
`la_core_web_sm` poisons the spawn payload for every later model in the
same process (#262).

| | before | after |
|---|---|---|
| `chunk_lemmas` | 26,155,969 | 26,005,053 |
| `lemma_counts` | 4,575,612 | 4,527,497 |
| **rows with `surface_end` past their chunk** | **241,736** | **0** |
| `chunk_lemma_state` rows written by a real pass | 0 | 428,606 |

`text[surface_start:surface_end] == surface_form`, 400 chunks per
language:

| lang | before | after |
|---|---|---|
| lat | 27.69% | **100.00%** |
| grc | 95.85% | 99.67% |
| heb | 98.87% | **100.00%** |
| deu / eng / fra | 100% | 100% |
| ara | 81.99% | 81.99% |

Chunks and tokens: lat 67,370 / 4,608,336 · deu 115,078 / 6,185,648 ·
eng 86,300 / 8,715,850 · fra 73,696 / 3,108,629 · grc 56,713 · heb
23,213 / 356,768 · ara 6,236 / 87,478. Wall clock ≈ 50 min end to end,
`lat` about 15 of it.

**The 150,916-row drop is the point, not a loss.** Almost all of it is
#309's residue: rows written against a pre-split, longer text that
survived because `chunk_id` hashes only `text[:120]` and nothing deleted
them. #284's delete-before-insert, landed the day before, is what let a
re-pass reclaim them.

**Neither of the two languages short of 100% is this defect, and both are
explained.**

- **`grc` 99.67% is #311**, filed from this verification. `terms
  lemmatize` feeds the model `NFC(text)` but stores the offsets against
  `chunks.text`, and 16,010 of 56,713 grc chunks are not NFC. Every one
  of the 1,497 mismatching rows reproduces against the NFC form —
  1,497/1,497 — so the accounting is exact rather than approximate.
  Corpus-wide the same defect costs 369 eng rows and 0 deu rows.

  **Corrected 2026-08-09 while working batch 2-quater: 99.67% and
  "1,497" are both this sampling's artifact, and the real numbers are
  much worse.** The 400-chunk-per-language sample is drawn in `ord`
  order, so for `grc` it lands almost entirely outside the affected
  works; and the mismatch it counts is only the subset whose *span*
  moved. Audited over every grc lemma row: 203,219 of 2,942,344 fail
  `text[surface_start:surface_end] == surface_form`, i.e. **93.09%, not
  99.67%** — 1,497 drifted spans plus 201,722 rows where NFC's
  oxia→tonos singleton mapping changes the character without changing
  the length. deu is 19, not 0. Had the sampled figure been trusted,
  2-quater would have been scoped as a 1,866-row cleanup. See batch
  2-quater.
- **`ara` 81.99% is intended behaviour.** Stanza's multi-word-token
  expansion gives a clitic sub-word the parent token's span, because
  `w.start_char` is `None` for the expansion;
  `_tokens_from_stanza_doc` documents the fallback. 234 of 246 sampled
  mismatches share their span with another row, and the other 12 are the
  same thing with the sibling dropped by `is_valid_lemma`. Nothing to
  fix; recorded so the number is not re-investigated.

A second point worth keeping: **`lemmatized_at` is now evidence again.**
Before this pass every one of the 428,606 state rows carried migration
0027's timestamp, which is what made #307's "not staleness" reading
possible. All 428,606 now carry a real pass, so the next time that column
is consulted it means what it says.

### Operator step run 2026-08-09 — batch 2-quater

After `scripts/snapshot-db.sh 311-nfc-offsets`
(`data/snapshots/20260809T204241Z-311-nfc-offsets`), from the #313 branch
so the pass wrote offsets the fixed code produces.

**`--all` was the wrong tool here, and the targeted alternative is worth
keeping.** `chunks.text` never changed, so `chunk_lemma_state.text_hash`
still matched for every affected chunk and an incremental pass would have
skipped all 16,032 — the same trap 2-ter hit. But `--all` re-lemmatizes
258,091 chunks across three languages to repair 16,032. Deleting just
those chunks' state rows makes exactly them candidates, and the
incremental pass then does the rest:

```
non-NFC chunks: 16032
chunk_lemma_state : 428606 -> 412574 (-16032)
chunk_lemmas      : 26005053 -> 26005053 (must be unchanged)
ROLLED BACK (preview)
```

Previewed under `BEGIN … ROLLBACK` with the `chunk_lemmas` count asserted
unchanged — the delete must not cascade — then committed. Then
`minerva terms lemmatize --lang grc|eng|deu --skip-aggregate`, one
process each, then one `terms aggregate-lemmas`. grc 16,010 chunks /
837,850 tokens, eng 5 / 4,818, deu 17 / 4,654; ≈9 min end to end against
2-ter's 50.

| | before | after |
|---|---|---|
| `chunk_lemmas` | 26,005,053 | 26,005,053 |
| `lemma_counts` | 4,527,497 | 4,527,497 |
| rows failing `text[start:end] == surface_form` | 203,610 | **0** |

**Nothing churned, which is the confirmation.** The token counts come
back identical to the row counts the audit found in those same chunks
(grc 837,850, eng 4,818, deu 4,654), and both aggregates are unmoved —
the pipeline saw the same input it saw before, so only the offsets and
the surfaces were rewritten. That is what separates this fix from the one
#311 proposed, which would have moved 4.5% of the grc lemmas.

Whole-population verification, every row rather than 400 per language —
the sampling is what made 2-ter report grc at 99.67%:

| lang | rows | wrong | ok |
|---|---:|---:|---:|
| lat | 4,608,336 | 0 | **100.00%** |
| grc | 2,942,344 | 0 | **100.00%** (was 93.09%) |
| eng | 8,715,850 | 0 | **100.00%** |
| deu | 6,185,648 | 0 | **100.00%** |
| fra | 3,108,629 | 0 | **100.00%** |
| heb | 356,768 | 0 | **100.00%** |
| ara | 87,478 | 15,300 | 82.51% |

**`ara` is the only language short of 100%, and it is not all the MWT
case #311 says it is.** 13,871 of the 15,300 share their span with a
sibling and 1,215 more are that case with the sibling dropped by
`is_valid_lemma` — both intended. The remaining **214 in 210 chunks** are
a third class: the span is right and the stored `surface_form` is
Stanza's rewrite of the word at it. Filed as #314, batch 2-quinquies.

One operational note for the next round: `--n-process 1` was silently
dropped from the `grc` invocation because **zsh does not word-split an
unquoted parameter**, so `$N` holding `"--n-process 1"` reached argparse
as a single token and the language was skipped with
`unrecognized arguments`. It failed loudly and was re-run, but a loop
that built flags in a variable and piped through `tail` also hid the
failure from `set -e`. Write the flags literally.

---

## Batch 9 — reader latency (#339, #340, #342)

Found by timing the two calls a demo would show — loading a text, loading
a syntax diagram — rather than by working any batch above. That is why it
groups with nothing: batches 0–8 are corpus, ingest or harness defects,
and this is the first row where the defect is *how long the product
takes*.

One symptom, three layers. A Reader page load cost **357.9 ms** against
the live 428,606-chunk index, and each issue owns a different reason:

| | |
|---|---|
| #339 | `chunks` had no secondary index, so every page full-scanned it 4–6 times |
| #340 | one global `corpus_lock` serialized the reads, and held across the Stanza parse |
| #342 | the Reader is a `<Switch>` branch, so every side route unmounts it |

### What landed, in order

- **PR #341** — migration 0029 (`chunks(edition_id, translation_id, ord)`),
  the Stanza parse moved outside `corpus_lock`, and a startup warm-up.
  Page load 511 → 346 ms; first syntax request 4,499 → 248 ms; the
  cross-request stall 1,078 → 36 ms. Carried `Refs`, not `Closes`, on
  both issues — correctly, since both were partial.
- **PR #343** — `readCache`, a module-scope response cache keyed on the
  full request path, so returning from a side route stops refetching.
  Covers all four side routes — three of them after PR #347, which
  removes the syntax overlay from that set entirely. `Refs #342`.
- **#339 part 2** — migration 0030 denormalises `works.id` onto `chunks`.
  This is the one that mattered: the reader path went **172.09 ms →
  0.42 ms** and the end-to-end page load **357.9 ms → 14.5 ms**, measured
  on the live corpus with a server attached.

### The two things this batch got wrong, and they point the same way

Both were corrections to *proposed fixes*, not to measurements — the
pattern CLAUDE.md predicts, and the reason `## Measured` and
`## Hypothesis` are kept apart.

- **#339's ledger for part 2 was short by half, and its cost estimate was
  13x too high.** It accounted 89 ms (two statements) and omitted
  `_default_edition` at 80.4 ms — predicting 0029 would fix it "because
  it filters on edition_id/translation_id", when it filters on
  `work_id`. It also priced the migration at ~107 s; measured, it is
  **~8 s**, because 22.3 s of the stated backfill was the FTS triggers
  firing on an `UPDATE` that touches neither `text` nor `text_norm`.
  Dropping them around the backfill is 4.6x faster and avoids ~83 MB of
  churn.
- **#340's fix 1 was killed by #339's fix.** Thread-local read
  connections were the larger, riskier half of #340. Once part 2 landed,
  concurrency across the Reader's three fetches buys **0.4 ms of a
  14.5 ms page load**. #340's own "Unverified" note predicted exactly
  this; PR #341's body then asserted the opposite ("worth doing after the
  column lands, when the queries are cheap enough that the queueing is
  what's left"), which inverts the relationship. Not built, and #340
  closed on that measurement.

The transferable lesson is the second one: **a deferred fix's value is
not stable while its neighbours are still being fixed.** #340 fix 1 was
worth 2.7 ms when filed and 0.4 ms three PRs later, and nothing would
have re-measured it if the deferral note had been trusted.

### An index that was correctly inert and stopped being so

0029 deliberately omitted `works(title, author)`, and the correction on
#339 explains why: measured at 1.0x, because the statement's cost was the
`SCAN c` on chunks, and "the only access path it genuinely adds is
title-without-author".

**0030 adds it.** Nothing above was wrong — removing the `SCAN c` is what
promotes that access path from unused to load-bearing, and `author` is
optional on the reader route, so every legacy bookmark takes it.
Author-less `resolve work_id`: 73.7 ms before part 2, 31.6 ms with part 2
alone, **0.53 ms** with both. The reasoning in 0029's header is what made
the reversal legible rather than contradictory, which is the argument for
writing the reasoning down and not just the verdict.

### #342 — the route model, landed as PR #347

Frontend only, and the largest design surface of the three: "syntax open"
is now a modifier on the reader route (`#/r/<work>?...&syntax=<chunk>`)
rather than a route kind, so the reader location stays resolved and the
Reader stays mounted under the overlay. The legacy
`#/syntax/<chunk>?work=` hash parses into the new shape; a work-less
`#/syntax/<chunk>` has no reader location to lay a layer over and
resolves to the landing, which is a deliberate narrowing. No CSS changed
— `.syn` was already `position: fixed; inset: 0; z-index: 40`.

Deliberately split from the #339 part-2 PR: that one is a migration plus
one line of view SQL, verifiable against the live corpus; this one shares
none of its files.

**The half nobody had measured was Solid's identity semantics.** Every
field the Reader's window is keyed on is read out of the route, and each
hashchange installs a *new* `Route` object — so `useWorkRange`'s load
effect re-ran on any route change at all and began with `setRange(null)`.
Adding `?syntax=` would have blanked and reloaded the window exactly as
the unmount did, and the fix would have looked like it had done nothing.
Keying the effect on a memo of the four window fields is what makes the
modifier free, and it fixed a live instance of the same bug in passing:
opening a term card (`?term=<id>`) reloaded the whole window.

**#342's `~190 ms` was stale, and #346 is why.** Part 2 denormalised
`chunks.work_id` — the exact filter #342 named as the reason
`occurrence_map` and `references_map` still scanned. Re-measured, the
return trip is ~15–35 ms, not ~190 ms: the range still costs its 20 ms,
but the two companion maps went 81 → ~1 ms and 89 → ~9–53 ms. Same
lesson as #340 fix 1 above, from the other direction — **a number in an
issue decays while its neighbours are being fixed**, and here it decayed
between the issue being filed and the issue being worked, four days. The
figure was also copied into `readCache.ts` and its test, so the
correction had to be made in three places; PR #347 makes all three.

## Batch 9-ter — the other three side routes (#348)

#342 fixed one of four. The syntax overlay became a modifier on the reader
route, so the Reader stayed mounted under it; the concordance, the network
dashboard and the refs browser were left as peer `<Match>` branches of the
same `<Switch>`, and #342 recorded that it had not surveyed whether they
should get the same treatment. #348 is that survey.

**The issue was right about everything it measured, and its framing
understated the count by one.** All three unmount the Reader, reproduced
after PR #347 with the same harness `readerSyntaxLayer.test.tsx` uses:

```
× probe concordance        expected { readerPresent: false } to equal { readerPresent: true }
× probe concordance-lemma  expected { readerPresent: false } to equal { readerPresent: true }
× probe network            expected { readerPresent: false } to equal { readerPresent: true }
× probe refs               expected { readerPresent: false } to equal { readerPresent: true }
```

`concordance-lemma` is a fourth route kind, not a fourth route: `App.tsx:92`
folds it and `concordance` into one `onConcordance()` predicate, so it shares
the branch and needed no separate handling. Worth writing down only because
"three routes" is how the issue names the problem and there are four kinds.

### The decision came from the entry points, not from the routes

#348 refused to name a mechanism until each route's intent was decided, and
the question turns out to be answerable by grep rather than by taste. What
links into each:

| Route | From the Reader | From the nav |
|-------|-----------------|--------------|
| `concordance-lemma` | **yes** — `Reader/index.tsx:389`, the rail's lemma card | yes |
| `concordance` | **yes** — `Reader/index.tsx:400`, the work-concordance link | yes (`ChatRoute.tsx:80`) |
| `network` | none | yes (`ChatRoute.tsx:77`) |
| `refs` | none | yes (`ChatRoute.tsx:73`, `NetworkRoute.tsx:49,74,81`) |

The concordance is the only one you step out to *from a passage*, which is the
shape the syntax overlay has. The other two are arrived at. So the concordance
keeps the Reader alive and the other two release it — and "release it" is what
they already did, which is why half of this batch is a set of tests over
unchanged behaviour.

### Mechanism: a retained location, not a wider route

Both mechanisms #348 offered would have worked. The one not taken —
concordance-as-a-reader-modifier, symmetric with #342 — would have pulled
seven concordance parameters (`scope`, `scopeAuthors`, `scopeWorks`, `case`,
`number`, `surface`, `lang`) onto the reader route and made `ConcordanceRoute`
render from two route shapes, which is duplication the Sonar gate scores
independently of coverage.

What landed instead: the Reader moves out of the `<Switch>` and renders from
`readerWork() ?? retainedWork()`, inside a `display: contents` host carrying
`hidden` + `inert`. `retainedWork` holds the last reader location while
`keepsReaderAlive(route)` is true and drops it everywhere else, so no URL
shape changes at all and a concordance opened cold from the top nav mounts no
hidden Reader. The props the Reader sees do not move across the step-out,
so PR #347's `windowKey` memo — the prerequisite #348 named — sees no reason
to reload, which is what makes the whole thing free.

### The hoist's own hazard, which the tests found and not the design

Keeping a component mounted keeps its listeners mounted, and `inert` is a
focus-and-pointer mechanism that reaches neither `window` nor `document`.
Two misfires, both caught red:

- Escape on `#/concordance/Ware` navigated to `#/`. The Reader's own
  `useEscape` exit handler answered a key that belonged to the concordance,
  and threw the user out to the landing.
- `t` on the concordance committed a translate, from a selection toolbar
  still open behind the page and invisible.

A `suspended` flag gates both. **It gates only those two**, which is #352 —
four more global listeners in the Reader subtree stay armed, and two of them
close the retained term card on any click. That is the state this batch set
out to preserve, so the follow-up is not optional decoration.

The transferable part: *"the component survives the route" is a change to
every listener it owns, not just to its rendering.* #342 made that true for
one overlay and paid for it once (`App.tsx` went `inert` under the syntax
layer). #348 made it true for a whole route class and paid for it twice more.
Nothing enumerates the debt — it is found one failing test at a time, and
#352 exists because the third and fourth payments have not been made yet.

## Batch 9-quater — what the hoist left armed (#352)

Found working 9-ter, in the files it edited, and worked immediately after it
merged. One sentence carries the batch: **making a component survive its route
is a change to every listener it owns**, and #342 → #348 → #352 is that debt
being paid one failing test at a time rather than enumerated once.

### The row above it predicted a decision, and the measurement refused it

9-quater said this "may resolve as a decision rather than a repair, like
#299", on the grounds that "only one of the four loses user state". Both
halves are wrong, and the second is what falsifies the first:

| listener | what it does to a retained Reader | cost |
|---|---|---|
| `useTermCard` → `useClickOutside` | any click on the concordance dismisses the open term card | user state |
| `PopoverCard` → `useEscape` | Escape destroys the card, which the route change then rebuilds at the sentinel anchor | user state |
| `PopoverCard` → `useDialogFocus` | **every shift-Tab on the concordance is cancelled** and redirected into a `display: none` dialog | keyboard nav, app-wide |
| `PopoverCard` → `usePopoverPosition` | recomputes a correct value from a stored rect | nothing |

Two listeners cost user state, not one, and the third is worse than either:
it breaks shift-Tab on a route the Reader is not even on. With three of four
defective there is no "fix one, leave the rest" to decide between.

### What #352 got wrong, and the shape of the error

Verdict `CORRECTED`. The four listeners are all real, at the exact lines
cited, and grep 1 reproduces exactly — but three *explanations* do not, which
is the split CLAUDE.md predicts: the pointer survives, the diagnosis does not.

- **"`PopoverCard` … used on the concordance itself"** — false, and it was the
  stated reason a context "may be too broad". `PopoverCard`'s only consumers
  are `TermCard` and `ReferenceCard`, both rendered solely from
  `Reader/index.tsx:444,455`. Only `Select` is genuinely shared, and it
  reaches exactly one of the four hooks. Trusting it would have priced the
  context approach as needing subtree discrimination for all four, and pushed
  the work to option 2 — the one the issue itself notes gives "no protection
  against the fifth".
- **Item 3's `getBoundingClientRect()` "all zeros"** — nothing measures.
  `computePopoverPosition(anchor: DOMRect, …)` takes a rect captured at click
  time and reads `window.inner*`; the file contains no
  `getBoundingClientRect` at all. Item 3 is not "corrected on return", it is
  never wrong. The zeroing is real for item 4 (`offsetWidth`/`offsetHeight`),
  which has `|| 240` / `|| 40` fallbacks.
- **"`PopoverCard`'s ungated `useEscape` would win instead"** — nothing wins.
  `useEscape` calls `preventDefault()` and not `stopPropagation()`, and every
  handler is a bubble-phase `window` listener, so one Escape runs both the
  card's dismissal and the concordance's navigation.

### The trap that the third correction sets, and why the test asserts identity

This is the transferable part. Written as the issue framed it — "the
concordance's Escape handler still wins" — the regression test **passes on
the unfixed branch**, because the navigation does happen. So does the
obvious repair, `expect(card).not.toBeNull()`. Measured before the fix:

```
D before esc, card: true
E after esc,  card: true | SAME NODE: false | hash: #/concordance
```

Escape destroys the card; the concordance's own navigation then changes the
route, which re-runs `useTermCard`'s URL-resume effect — `?term=` is still 7,
because `setOpenTermId` early-returns off the reader route (`readerCtrl.ts:237-239`)
and so `close()` never cleared it — and rebuilds the card at the sentinel
anchor, viewport top. Presence: identical. Anchor, fetch and focus: gone.

Vitest says it plainly: `Compared values have no visual difference.` The test
asserts **node identity**, the same way `readerKeepAlive` does for the Reader
itself and for the same reason. A presence assertion here is a green test over
a live bug.

### Mechanism: a scoped context, plus one threaded flag

The scoping is the whole argument for a context over a global flag. The
provider wraps the Reader's keep-alive host only, so `useContext` answers *"am
I inside the suspended subtree?"* and never *"does the app have a suspended
subtree somewhere?"* — the distinction #352 named as the hard part. Everything
in the sibling `<Switch>` reads the default `false` and stays live, including
`useListKeyboardNav`, a fifth `window` keydown binder that the issue's own
grep output omitted and that the concordance depends on for j/k/Escape.

Placement is load-bearing: the provider sits **above** `ReaderRoute`, not
inside the Reader's JSX, because hooks called in the Reader's component body
(`useTermCard`, both `useEscape`s) resolve `useContext` at that point and
would not see a provider nested in the returned tree.

`useClickOutside` is deliberately left out of the context and takes the flag
through the `isActive` accessor it already had. It is the one hook shared with
a surface that must stay live while the Reader is suspended, so keeping it
context-free makes `Select` provably unaffected wherever a future provider
lands.

### What was deliberately not fixed

`usePopoverPosition` is untouched, said out loud rather than by omission —
which is what 9-quater's row asked for, applied to the item that earned it
instead of the item it guessed. Correction 2 shows it recomputes a correct
value from a stored rect, so there is no defect to gate and gating it would
add production code no test can fail on. If a future popover does measure
live, the context is already there to consult.

## Batch 9-quinquies — the popover shell's uneven dismissal (#356)

Found working 9-quater, in the files it edited. One sentence carries the
batch: **an affordance wired per-caller is an affordance the next caller
will not have**, and the shell was already the right owner — it held Escape
and the focus trap the whole time.

### The row above it expected a decision, and the code had already made it

9-quinquies said #356 "may resolve as a comment rather than a listener, like
#299", because "nothing records either way, which is the defect". Nothing
records it is the one claim in the issue that is false in the most direct way
possible: three comments in two files describe the missing listener as
existing behaviour, and one of them claims to defend against it.

| where | what it says | true? |
|---|---|---|
| `ReferenceCard.tsx:16-21` | "Esc / outside-click dismisses" | Esc yes, outside-click no |
| `ReferenceCard.tsx:64-67` | "dismisses the card (Esc / outside click / the close affordance)" | one of three |
| `XrefMarker.tsx:35-41` | "Stop the document-level outside-click handler (registered while a ReferenceCard is open)" | there was no such handler |

Had we trusted it, the comment-only option would have been on the table. It
is not: writing "dismissal by clicking away is deliberately omitted" would
contradict three comments already in the tree, and reconciling all four is
more editing than adding the listener.

### The second correction, and why it raises the severity

The issue's affordance table credits both cards with a close button. Neither
has one in the state a reader is normally in:

```
$ grep -c "button" web/src/components/ReferenceCard.tsx
0
$ grep -rn "close" web/src/components/referencecard.css
$ echo $?
1
```

`TermCard`'s `.termcard-close` is real but sits inside `<Show
when={Boolean(term.error)}>` (`TermCard.tsx:76-86`) — it renders only when the
term fetch failed. So the reference card was not missing one affordance of
three with a button as a fallback; it was missing one of two, and there was no
fallback. Corrected:

| | Escape | click away | re-click anchor | visible close control |
|---|---|---|---|---|
| `TermCard` (loaded) | yes | yes | yes | no |
| `ReferenceCard`, before | yes | **no** | yes | no |
| `ReferenceCard`, after | yes | **yes** | yes | no |

The last column is #358: exposed by this correction, not fixed by this batch.

### Mechanism: the shell owns the listener, the card names its anchor

`PopoverCard` calls `useClickOutside` rooted on the `cardRef` it already
holds, and takes a new required `anchorSelector` prop — `.term-mark` for the
term card, `.xref-pin` for the reference card. Required rather than optional
so a third popover has to answer "what anchors me?" instead of inheriting a
listener that fights its own opener: the mousedown half of the click that
opens a card is, geometrically, a click outside it.

`useTermCard`'s copy is deleted, along with the `suspended` prop #352 threaded
into it. That is the part of the issue's constraint 2 that wanted settling —
it warned the two mechanisms "would then disagree about which hook owns the
gate", and deleting one of them is what stops the disagreement. The gate now
reads `useSuspendedSubtree()` inside `PopoverCard` and folds it into the
`isActive` accessor, so `useClickOutside` itself stays context-free and
`components/Select.tsx` stays provably unaffected — the property
`suspendedSubtree.tsx:26-32` exists to preserve. #352's four suspended-listener
tests pass unchanged.

### The test that had to be watched failing twice

The ignore predicate got its own red. Implemented without it, "leaves the card
open when the click lands on its own anchor" fails:

```
FAIL  tests/PopoverCard.test.tsx > leaves the card open when the click lands on its own anchor
AssertionError: expected "vi.fn()" to not be called at all, but actually been called 1 times
```

`XrefMarker`'s own `e.stopPropagation()` cannot supply that guard, which is
the fourth thing its comment gets wrong and is now #357: it is on a
bubble-phase `click`, and the listener is a capture-phase `mousedown` on
`document`, which runs first.

### The refactor had no guard, so one was built first

Nothing covered the term card's outside-click dismissal end to end — deleting
`useTermCard`'s copy left the affordance entirely absent and every existing
test green. `Reader.test.tsx` gains "clicking away from the open term card
closes it" for that, and it is not vacuous: with `PopoverCard`'s listener
disabled, exactly the three positive tests fail and the four suspended-listener
tests still pass.

```
× calls onClose when a click lands outside the card
× a click away calls onClose
× clicking away from the open term card closes it
Test Files  3 failed | 1 passed (4)
      Tests  3 failed | 38 passed (41)
```

Adding it meant hoisting the three term-card fixtures to module scope: the
trio ran ~40 lines a copy in two tests already, and a third copy is what
failed Sonar's duplication gate on #254.

### What was deliberately not fixed

`PopoverCard`'s `onCardClick` shim stays, as #357 rather than a deletion in
this PR. It is inert — capture-phase listener, different event, no ancestor
handler — but `ReferenceCard.test.tsx:262` asserts it, and whether it is dead
weight or a pre-emptive guard for a backdrop nobody has built is a decision,
not a repair. The same fork #356 itself resolved by measuring.

## Batch 9-sexies — what the shell inherited (#357, #358)

Found working 9-quinquies, in the files it edited. Both are the shell rather
than either card, which is the difference from 9-quinquies: there the defect
was one card missing what the other had, here it is what `PopoverCard` gives
*both* of them. One sentence carries the batch: **a shell that owns an
affordance also owns the claims made about it** — #356 moved dismissal into the
shell, and these are the two things that move became responsible for.

### #357 — confirmed, and firmer than filed

Verdict `CONFIRMED`. The issue argued "no ancestor bubble-phase click handler"
from a grep of four files. Measured across the whole app, there is exactly one
document-level listener in the click family:

```
$ grep -rn 'addEventListener("click"|addEventListener("mousedown"|addEventListener("pointerdown"' web/src | grep -v "\.test\."
web/src/hooks/useClickOutside.tsx:33:    document.addEventListener(eventName, onDoc, capture);
```

All six of its call sites pass `mousedown` or `pointerdown`, and all get
capture phase (`capture = options.capture ?? true`, `useClickOutside.tsx:18`).
So the shim had nothing to stop anywhere in the app — not merely nothing in the
files the issue happened to grep.

The deletion is a real behaviour change even so, and that is what made a red
test possible: an inside click used to be swallowed and now bubbles.

```
FAIL  tests/ReferenceCard.test.tsx > a click inside the card reaches an ancestor handler
AssertionError: expected "vi.fn()" to be called 1 times, but got 0 times
```

The test that asserted the mechanism through a synthetic parent is replaced by
two that assert behaviour: an inside click does not dismiss (containment, which
is what was always doing the work), and an inside click reaches an ancestor
(the deletion, made deliberate rather than incidental).

### #358 — the cheap option was strictly worse than doing nothing

Verdict `CORRECTED`. The defect is real and the issue's own preferred fix is
what landed; what did not survive is its alternative. It offered dropping
`aria-modal="true"` instead of adding a button, on the grounds that "a popover
that does not trap the page is arguably not modal" and that this "costs nothing
visually".

The popovers trap. `PopoverCard` calls `useDialogFocus(cardRef, () => true)`
unconditionally, and the trap is a two-way Tab cycle for as long as the card is
open (`useDialogFocus.tsx:36-53`). #352 exists *because* that trap is real — its
third finding was every shift-Tab on the concordance being redirected into a
`display: none` copy of this dialog. So option B would have removed the
announcement of a trap that stays in place, leaving a keyboard user cycling
inside a card with no visible exit and nothing telling their AT why. It reads
as the cheap resolution and is worse than leaving the issue open.

With the trap established, the WAI-ARIA dialog pattern's recommendation of a
visible close control in the tab sequence applies directly, and #358 is a
repair.

### The instrument that broke, and what it teaches

The issue's evidence was `grep -c "button" web/src/components/ReferenceCard.tsx`
→ `0`. On the branch this batch built on it returns **2** — both hits comments
that **PR #359 added**, documenting the absence of a close button. The count
moved because the file started describing itself.

```
$ grep -c "button" web/src/components/ReferenceCard.tsx
2
$ grep -c "<button" web/src/components/ReferenceCard.tsx
0
$ git show origin/main:web/src/components/ReferenceCard.tsx | grep -c "button"   # pre-#359
0
```

Anyone re-running the issue's own evidence after #359 landed would read `2` as
"a close button was added" — i.e. as *fixed*. The transferable part: **an
evidence command that counts a word rather than a construct can be falsified by
a comment**, and the record-correction half of a previous batch is exactly the
kind of edit that adds comments. `grep -c "<button"` is the form that survives.

### Placement: the corner was not free, and the choice made on that was wrong

Scoping picked "top-right ×, and the pending pill moves down when both show".
That premise was wrong in a way worth recording, because it came from this
work's own phase-1 comment. `.refcard-chip` — the reference-type pill — is
absolutely positioned at `top: 16px; right: 20px` and renders in **every**
state, not just pending (`referencecard.css:59-62`). The element that has to
yield is the always-present chip, and moving it down pushes it into the citation
line it labels.

Built instead: the `×` takes the corner, and the chip and the pending pill both
shift **left** of it, reading as one header row. `.refcard-head`'s
`padding-right` grows 92px → 118px so a long author + work still wraps clear.

### What was deliberately not fixed

`TermCard`'s error-state "Dismiss" button stays, so the load-error state now has
two controls doing the same thing — the shell's `×` and its own. Filed as #361
rather than resolved here: a bare glyph is a weaker affordance than a labelled
button next to an error message, and the error state is where a stuck reader is
most likely to be, so which one goes is a design call.

The four `project/reference-card/*.html` citations are untouched and filed as
#360. #358's case for treating the close control as a decision leaned on that
directory being "a faithful-port design"; it has never been in the repository,
so the naming of a durable replacement is the repo owner's call and not a
correction this PR can make.
## Batch 11 — type-to-filter the concordance pickers (#363)

A directly-requested feature, not a defect found by working a batch. One
sentence carries it: **the Work picker held up to ~964 options in a 320px
scroll list and the only way to narrow it was to scroll.**

### Scope, decided by counting the options

The Concordance has five dropdowns. Two got a filter field and three did not,
and the split is a measurement rather than a preference:

| control | component | options | filter? |
|---|---|---|---|
| Language | local `Dropdown` | 5 | no |
| Sort | local `Dropdown` | 3 | no |
| POS | local `Dropdown` | 10 | no |
| Author | shared `Select` | dozens | **yes** |
| Work | shared `Select` | ~964 corpus-wide | **yes** |

The three short lists are also a *different* component — `FilterBar.tsx:85-125`,
whose trigger is a `<span>` with no `tabindex`. That they cannot be operated
from the keyboard at all is #364, filed rather than folded in.

### `Select`, not `PickerShell`

`Syntax/components/PickerShell.tsx` already does everything asked for —
filter field, wraparound arrows, Enter-commits-the-highlight, `n of N` footer,
13 tests. It was still the wrong host: it is a modal `<dialog>` on `--syn-*`
tokens, and turning an inline filter-bar dropdown into a modal is a change
nobody asked for. Its *lessons* were copied deliberately, above all **"the
field filters; it never accepts"** — an accepted non-existent work title would
enter the URL, look valid, and return an empty concordance.

### The obstacle that made it more than a text input

`Select` indexed everything positionally against `props.options` — `activeIdx`,
`commit(i)`, `optionId(i)`, and the scroll effect's `listboxRef.children[i]`.
A filtered view breaks that correspondence: filtered to Gamma alone, DOM row 0
is `options[2]`, so a click committed `"a"`.

The fix that avoids a parallel index map — which is where this class of bug
actually comes from — is a `view()` memo that returns **`props.options` by
reference** whenever there is nothing to filter. Every index helper reads
`view()`, and for the five non-filterable call sites the two are the same
array, so their behaviour cannot have changed. `selected` is the deliberate
exception: it resolves against the full list, because a filtered-out option is
still the selected one and the trigger has to keep showing it.

### ARIA: the combobox role follows real focus

`aria-activedescendant` is only announced on the element that holds focus, so
leaving `role="combobox"` on the trigger while the field is focused would
announce nothing as the highlight moved — and two elements claiming the role at
once is invalid. While a filterable panel is open the field is the combobox and
the trigger steps down to `role="button"`. A test asserts there is exactly one.

### Matching: fold measured against the live corpus

`logos`, `λογος`, `λόγος` and `ΛΟΓΟΣ` all had to find `λόγος`. Client-side that
is `utils/fold.ts` + `utils/searchFold.ts`; server-side it is a whole-string
`_fold_text` sharing `_fold_initial`'s implementation.

Two things the fold exposed rather than introduced:

- **SQLite's `LOWER()` is ASCII-only.** `q=ΛΟΓΟΣ` matched **0** lemmas before
  and 37 after, so the docstring's "case-insensitive substring filter" was
  false for every non-Latin script in the corpus.
- **`merge_case` groups Greek by folded first character** — #366, and the
  serious find of this batch. Not fixed here: it changes visible counts.

Measured on `data/index.sqlite`, distinct lemmas matched, `count >= 2`:

| | before | after |
|---|---|---|
| grc `q=λογος` | 19 | **37** |
| grc `q=ΛΟΓΟΣ` | **0** | 37 |
| deu `q=grosse` | 2 | **58** |

### No migration, and the measurement that settles it

`EXPLAIN QUERY PLAN` shows the index seek covering
`(lang, scope_kind, scope_value)` with the `LIKE` as a residual filter — so
`q` already scanned its partition before the fold existed, and a leading
wildcard cannot seek an index even on a stored column. A folded column would
therefore buy nothing here while costing a rebuild of a 4,527,497-row
materialized table in an operator window.

The fold's whole cost is a Python callback per row, and memoizing it is what
makes that affordable — the vocabulary is tiny next to the row count. End to
end, against the live index:

| | folded `q` | the page's own unfiltered request |
|---|---|---|
| grc | 100 ms | 269 ms |
| deu | 145 ms | 266 ms |

The search field is debounced 250 ms, and the folded query is roughly twice as
fast as the request the page already issues on every load.

### What was deliberately not done

No debounce and no memoized haystack on the client: folding 964 labels measures
0.607 ms, so both would be complexity bought with nothing. No sort and no
rendered-row cap either — `WorkScopeControl` caps at 60, but capping silently
hides options and sorting would reorder the list for the callers that did not
ask for a filter.

### The redesign, and the two things measuring caught

Shipped first with the filter field **inside the panel**, which the repo owner
rejected on sight: the field should be the select, not a second input below it.
The trigger is now the input — ARIA's combobox pattern — which deleted the
`role="combobox"` handoff between two elements, the focus-on-open effect, and a
seeding branch that existed only because the field did not exist yet when the
first character arrived.

Mobile is the exception, and it is measured rather than cautious.
`styles/mobile.css:1119-1134` makes the panel a full-screen sheet at `z-index:
80` while `.mobile-sheet` is at 71, so below 768px an editable trigger is covered
by its own dropdown. There the trigger stays a button and the field renders at
the top of the sheet.

Two things the tests caught that the plan had got wrong:

- **The integration test did not survive untouched, as predicted.** With the
  trigger as the input, both pickers own a field permanently, so a
  `container`-wide `querySelector(".minerva-select__filter-input")` landed on the
  *author* picker and silently filtered the wrong list. The lookup is now scoped
  to the picker under test.
- **`check-pr-link` reported a defect that did not exist** — #369. Rewriting the
  PR body tripped the hazard check on a sentence putting a closing keyword
  directly against #365's number; after
  fixing the wording, the check still read the stale link and asserted "this is a
  bug in the PR, not in the check." It was not: seconds later the API returned
  `[363]` and the unchanged command passed. The script's premise that only a
  `missing` link is lag-fabricable holds in one direction only.

## Batch 11-ter — the index page's own claims (#370, #371)

Both reported from use rather than found by working a batch, and they group by
kind rather than by file: **each is the page displaying something that is not
what the reader takes it to mean.**

### #370 — a chart that was right and said nothing

`Sparkline` scales each bar against the *row's own* maximum, so the tallest bar
is always 100% at every scope. At work scope `per_work` collapses to one entry
whose `n` equals the row's `count` — measured, every row returns
`distinct_works=1, per_work=[{work, n}]` — so every row drew one identical
filled block. The reader's words: "I thought it was broken, although it's
technically doing its job."

`LbRow`'s `<Show>` already had the right shape, its fallback keeping the 130px
grid track occupied, so the fix was the predicate: at least two works. The count
stays. Landed as PR #372.

The transferable part is *why nobody had noticed*: `aggregate.py` claimed "read
path ignores it when scope_kind='work'" of the degenerate shape it writes. The
read path does not ignore it — one branch passes it through verbatim, the other
sums it. The writer's author believed the shape was inert downstream and the
renderer's author had no reason to check.

### #371 — a list that stopped, next to a total that did not

200 rows hardcoded, no offset ever sent, and the header printing the real total
beside it. The A–Z rail is a filter, not a pager — top 200 *per letter* — and the
narrowest combination the UI offers short of a text query is 1,318 lemmas.

| scope | total lemmas | reachable before |
|---|---|---|
| corpus deu | 135,047 | 200 |
| author Hegel | 19,409 | 200 |
| corpus deu, letter=S | 12,715 | 200 |
| Hegel + letter B | 1,318 | 200 |

**The cursor had to come from the server**, and establishing that is the useful
part. `total_lemmas` cannot drive `hasMore`: it ignores the frequency range, and
on one branch counts `DISTINCT lemma` while rows are per `(lemma, pos)`. Measured
on one work scope, walking to exhaustion:

```
  min_count=1: reachable rows=  6797   total_lemmas=6797
  min_count=2: reachable rows=  3163   total_lemmas=6797   ← the DEFAULT
```

So the default view's total overstates the reachable set 2×, and a
`rows.length < total` pager would have requested pages forever. `next_offset` is
derived from returned rows instead — which is exactly where it departs from the
KWIC endpoint it otherwise mirrors, whose total *does* describe its rows.

### A correction to my own reasoning, mid-implementation

Walking the live index to check pages were disjoint tripped on `('Übergehen',
'NOUN')` appearing twice, and I diagnosed unstable `LIMIT/OFFSET` over a partial
sort order. **Wrong.** Those are two genuinely different groups that render the
same label, because SQLite's `LOWER()` is ASCII-only — now #373.

The sort-order hardening shipped anyway (805 German groups really do tie on the
whole `freq` key and differ only in `pos`, and `LIMIT/OFFSET` over a partial
order has no stability guarantee), but **relabelled as hardening rather than as a
fix for an observed duplicate**, in the code comment and in both test docstrings
that had cited the wrong cause. Worth recording as a pattern: the dedup key was
the *display* string, and a display string is not an identity.

The tie-order tests say out loud that they are a regression net and not a
reproduction — a four-row fixture cannot make SQLite's planner change its mind.
Better a test that admits what it does not prove than one that implies it does.

## Batch 12 — the `features/` regroup, first tranche (#324)

`web/src`'s top level has nine feature modules and seven infrastructure
directories as undifferentiated peers. The regroup is trivial to perform and
almost entirely constrained by one gate, which is the opposite of what row 12
said until this batch measured it.

### The gate is the whole problem, and it is predictable

PR #325 and PR #471 both established that Sonar counts a renamed file's
**entire** surface as new code — 100% git rename-similarity and a zero-line
diff notwithstanding. That makes any move's `new_coverage` computable before
writing it: `(lines_hit + branches_hit) / (lines_found + branches_found)` over
the moved files, from the same `web/coverage/lcov.info` CI uploads.

The model returns 80.2% for `Composer/`, matching PR #471's published figure to
the decimal, and 81.0% for this batch's four dirs against an **actual 81.5%**
— the 0.5 is the tranche's own new tests, which the prediction did not include.

```
dir             files  units  covered    gate
Landing             3    153      137   89.5%   moved, PR #473
conversations       3    282      240   85.1%   moved, PR #473
Sidebar             6    179      145   81.0%   moved, PR #473
Composer            2    106       85   80.2%   moved, PR #471
Refs               11    553      423   76.5%   moved, PR #473 — carried by the batch
Reader             25   1616     1226   75.9%   BLOCKED — #474
Syntax             24   1831     1299   70.9%   BLOCKED — #474
Concordance        17   1274      851   66.8%   BLOCKED — #474
Thread              8    408      259   63.5%   BLOCKED — #474
Network            19   1177      572   48.6%   BLOCKED — #474
```

All nine at once — what #324's Hypothesis proposes — is **68.9%**. Ordering
cannot rescue it; accumulating best-covered-first, the batch stops passing the
moment `Reader` is added (78.0%). And **`Refs` is under the bar alone** at
76.5%, so splitting the tranche for reviewability would have failed on the
third PR. The remaining five need ~840 covered units.

### The correction that matters most for the next tranche

PR #473 spent its first commit clearing the four dirs' six open **reliability**
findings, on the reasoning that #471 had settled only one of three gates: it
could not have learned what happens to a renamed file's *existing* issues,
because `Composer/` had none. That reasoning was sound ex ante and **the
precaution turned out to be unnecessary**, which is worth writing down before
#474 budgets for it again.

Measured on the merged analysis. The four moved dirs carried **21 open issues**
on `main`; the commit cleared six; PR #473's own new-code issue list is
**empty**, `new_reliability_rating` and `new_maintainability_rating` both A.
So **fifteen open issues rode a pure rename into new code and none of them
re-registered** — eleven outside `*.stories.tsx`, across `Review.tsx` (S7766
×2, S6644), `Atlas.tsx` (S7721), `RefsFiltersBar.tsx` (S4782 ×2),
`conversationsCtrl.ts` (S6660, S7763) and `conversationsSend.ts` (S7755 ×3).

**Sonar's issue tracking survives a rename even though its coverage blame does
not.** The two behave oppositely on the same event, which is not obvious and is
the reason this was worth measuring rather than assuming in either direction.
For #474 that means **coverage is the only gate that blocks a move** —
`Syntax/` carrying 18 issues is not an obstacle, and no tranche needs a
prophylactic issue-clearing commit.

The one thing still unmeasured: every one of the fifteen is MAJOR or MINOR.
The two CRITICALs were cleared, so whether severity changes the tracking is
not settled — though nothing in the mechanism suggests it would.

Duplication is a separate constraint and is *not* dissolved by the above.
`web/src` has exactly two duplicated files, both in `Syntax/corrections/`:
`relations.ts` (58 lines, 47.2%) and `pos.ts` (24 lines, 25.0%). 82 lines
against all of `Syntax/` (4,659) is 1.8%, inside the 3% bar; against any
smaller slice it is not. **`Syntax/` moves whole or not at all.**

### What the first tranche shipped besides the moves

The six cleared findings were not busywork even though the gate did not need
them. `RefRow.tsx` (S6847 + S1082) was a real defect: the row opens its source
passage but was a bare `<li onClick>` with no name, no tab stop and no key
handling, so **a reference's source was reachable only with a mouse.** Verified
fixed in the running app — Tab to a row, Enter, and the Reader opens at the
source chunk. `Landing/index.tsx` (S6845) was the same shape one level down: a
`tabindex="0"` on a role-less, name-less `<div>` beside a `role="tooltip"`
element nothing referenced.

The two CRITICAL S2871s are **latent, not observable**, and the row says so
because the severity implies otherwise: all 48 distinct `works.author` and all
94 distinct `reference_targets.canonical_author` in the live index are ASCII,
so no reader has seen a mis-sorted dropdown.

**A first attempt was thrown away.** `role="button"` + a hand-rolled
Enter/Space handler clears S6847 and S1082 and earns `typescript:S6819`
instead — caught by running SonarQube's analyzer on the candidate file before
pushing, which is worth doing for any a11y fix, since the rules trade against
each other.

### Corrections filed

- Row 12 said the regroup "remains gated **per-module**". It is gated per *PR*,
  over the aggregate of what that PR moves — which is why `Refs` (76.5% alone)
  could move at all. Corrected in place. (The row's earlier "no gate risk" had
  already been fixed by `dbe2a83`, landed while this batch was in flight.)
- #324's `components/` split names 15 of 20 modules; `Topbar`,
  `topbarStyles` and `ThemeToggle` are a fourth group, not a remainder (#475).
- `docs/ARCHITECTURE.md` and `docs/INGESTION.md` both named
  `web/src/Landing/atlasData.ts`; the codegen writes `web/src/data/atlasData.ts`
  (`generate_author_artifacts.py:16`) and has since `ef71268`. Fixed in PR #473.
- `web/tests/Landing.test.tsx:55` assigns `window.matchMedia` with no restore,
  so the eight tests declared after it run in mobile mode (#476). Not a #324
  defect; found because a new test passed alone and failed in sequence.

## Batch 12-bis — the two findings the split left behind (#477, #478)

Both were filed by batch 12 rather than fixed in it, and both turned out to be
exactly what they said they were. Every number under each `## Measured`
reproduced on `main` at `c4fce19`. What did not survive contact was a
parenthetical in each `## Hypothesis` — which is the same split the twelve
close-out issues showed and CLAUDE.md now codifies: the pointer is durable,
the diagnosis is a guess.

### #477 — an inert guard, and it was inert in one more place than filed

The SFC-migration rule in `web/eslint.config.js` enumerated twelve globs
across six feature directories. Four went dead when PR #473 moved `Refs/` and
`Landing/` under `features/`. Demonstrated rather than inferred — two probe
files, one at a dead path and one at a live twin:

```
$ npx eslint src/features/Refs/hooks/probeDead.ts src/Reader/hooks/probeLive.ts
  src/Reader/hooks/probeLive.ts
    1:1  error  Use SFC .tsx colocation …  no-restricted-syntax
  ✖ 1 problem
```

The file at the dead path lints clean. After the fix the same command reports
**2 problems**.

The issue undercounted the gap. It named the five `features/` surfaces; the
test written to pin the fix failed **13 of 31** assertions, and two of those
were `src/Syntax/hooks` and `src/Syntax/utils` — a sixth surface that never
had a glob in any version of the rule. `Syntax/` is a documented structural
exception for `conllu/`, `layout/` and `corrections/`, and that exception was
silently doing more work than the doc claims: nothing stopped a
`Syntax/hooks/useThing.ts` either.

**The correction that would have cost something.** The issue proposed the
broad glob pair and said `src/Syntax/` and the top-level `src/hooks/` +
`src/utils/` "both would need excluding". Only the second does:

```
$ find web/src/Syntax -type d
  Syntax/{components,conllu,corrections,layout}      <- no hooks/, no utils/
```

An `ignores: ["src/Syntax/**"]` entry would have matched nothing the rule
could ever flag — a dead exception shipped inside the rewrite whose entire
purpose is to stop the rule accumulating dead entries, and one that would read
to the next maintainer as evidence that `Syntax/` had been flagged and let
off. Two ignores, not three.

Enumerating what the globs actually hit across the tracked tree is what
settles it: 20 files, all in `src/utils/`, none in `Syntax/`, and none in
`src/hooks/` — every file there is `.tsx`, which the `*.ts` globs miss, though
the ignore is still needed for a future `.ts` sibling.

### #478 — the guard was unreachable, and deleting it needed a different kind of test

`clearSelection()`'s `props.disabled` check sat behind a control that
`showClear()` already refuses to render while disabled. `BRDA:435,58,0,0` in
the lcov — false side taken zero times, true side four. After the deletion the
entry is gone entirely and `showClear()`'s own disabled branch went 2 → 4 on
its false side.

The issue left the choice open — delete, or keep and mark — and named the
reason for caution: a `role="button"` with `tabindex="-1"` is programmatically
focusable and activatable by `.click()`. True of the span **when rendered**,
and it is not: the `<Show>` swaps in the caret fallback, and Solid's memo
updates synchronously on the signal write, so no stale handler stays bound.

**No red-first test was possible, and pretending otherwise would have been the
lie.** Deleting unreachable code changes no observable behaviour by
construction, so any test written for it passes before the change. The
substitute was a mutation check: the two new tests were written first, watched
to pass, then `showClear()`'s `props.disabled` line was removed and they were
watched to fail — **exactly those two and nothing else in a 46-test file**.
That is what establishes they are the sole holder of the invariant the
deletion now rests on, which a green-only test never could.

The issue's open question — whether `PopoverCard`/`ConfirmDialog` carry the
same doubled guard, and whether one answer should cover all three — has a
cheap answer that closes it: neither takes a `disabled` prop at all. Population
of one. Acting on the question as written would have meant surveying two files
for a pattern that cannot be there.

### The doc rot found on the way, and why it was fixed rather than filed

`docs/FRONTEND.md` names `src/lib/` as the home for UI hooks. That directory
does not exist and `git log -- 'web/src/lib'` is empty — it has never existed
in this repo's history. Ten mentions across the file, plus the same stale
prefix in `ARCHITECTURE.md`, `INGESTION.md` and four source comments,
including `data/atlasData.ts:238`, whose comment named `lib/atlasGeometry`
**two lines above an import reading `~/utils/atlasGeometry`**.

`docs/CODE_AUDIT_2026-07-03.md:327` had already recorded the FRONTEND.md half
of this on 2026-07-03 and no issue was ever filed from it, so it sat for two
months and was rediscovered by accident. Fixed here rather than re-filed,
per CLAUDE.md — a wrong claim in a doc goes back on the doc. The audit's own
count is corrected in place: **ten**, not six, and it missed everything
outside FRONTEND.md.

That accident is the more valuable finding and it did get an issue (#481): the
audit holds ~30 findings, **none** was ever converted to an issue, and of five
re-run here two had been fixed silently while three are still live — with
nothing recording which is which. A doc is a snapshot; the backlog is the
thing with state.

### What was deliberately not fixed

- **#480** — `web/.storybook/`'s three TS files are covered by neither
  `npm run lint` (`eslint src tests`) nor `tsc --noEmit` (tsconfig `include`
  is `src`, `tests`, `vite.config.ts`), and `npx eslint .` **crashes** on
  them rather than reporting: `strictTypeChecked` is spread with no `files:`
  key while `parserOptions.project` is scoped to `src`/`tests`, so they get
  type-aware rules with no type information. Found because `make check` failed
  on four errors in a new test file and `npx eslint .` was the reflex for
  seeing them in isolation. Left out because widening the gates means deciding
  whether Storybook glue should answer `eslint-plugin-solid`'s reactivity
  rules — a scope decision, not a one-line fix.
- **#481** — the audit triage pass above. Deliberately not started here: its
  value is in knowing the remainder is empty, which means one pass over ~30
  findings, not an incremental trickle.

## Batch 12-ter — the lint gate's own blind spot (#480)

#480 was filed by batch 12-bis and left out of it deliberately, on the grounds
that widening the gates needed a scope decision. It did — and the measuring
that preceded the decision found the issue wrong on **four** counts, two of
which would have produced a fix that looked complete and did nothing.

This is the first close-out where the corrected source was **an issue written
during the previous batch, an hour earlier, by the same session.** Freshness
is not accuracy. The `## Measured` half held up; the `## Hypothesis` half —
written from reading the config rather than running it — did not.

### What the issue got wrong

**One.** "Three TypeScript files that neither `make lint-web` nor
`make typecheck` looks at." `decorators.tsx` *is* typechecked — ten
`src/**/*.stories.tsx` import it and `tsc` follows imports out of `include`.
Proved by probe rather than by reading the file list, because being in the
program and being checked are different claims:

```
$ # unmodified include: ["src", "tests", "vite.config.ts"]
$ printf '\nconst _probe: number = "not a number";\n' >> .storybook/decorators.tsx
$ npx tsc --noEmit
.storybook/decorators.tsx(56,7): error TS2322: …
$ # the same probe in preview.tsx AND main.ts:
$ npx tsc --noEmit ; echo "exit: $?"
exit: 0
```

Two files were untypechecked, not three.

**Two.** "The two gates cover every `.ts`/`.tsx` file in `web/` except these
three." `vite.config.ts` is typechecked but never linted — it is named in
tsconfig's `include`, and the `ignores` entry `"vite.config.ts.*"` matches
Vite's `vite.config.ts.timestamp-*.mjs` temp files, not the config. Four files
unlinted, not three.

**Three.** The crash was attributed to `.storybook/decorators.tsx`. ESLint dies
on the *first* offender, so that name is an artifact of sort order. Fixing only
what the issue named moves the crash rather than ending it:

```
$ npx eslint .                          -> .storybook/decorators.tsx
  after widening files: to .storybook   -> coverage/lcov-report/block-navigation.js
  after adding coverage/** to ignores   -> vite.config.ts
  after adding vite.config.ts to files: -> 376 problems, no crash
```

`coverage/**` was never in `ignores` at all, and it is written by
`npm run test:coverage`, which `make check` runs — so anyone reproducing this
hits an identical-looking crash on a file that is not even tracked.

**Four, and the expensive one.** The proposed fix said "add it to
`tsconfig.json`'s `include`". Adding the bare string `".storybook"` is a
**no-op**: TypeScript drops directories beginning with `.` when it expands
`include`.

```
include entry                                   .storybook files in program
".storybook"                                    1     <- decorators.tsx, via import
".storybook/**/*.ts", ".storybook/**/*.tsx"     3
```

The natural reading of the issue produces a config that passes `tsc`, looks
fixed, and leaves `main.ts` and `preview.tsx` exactly as unchecked as before.
ESLint then reports `The file was not found in any of the provided project(s)`
for those two — which reads as an ESLint problem, not as a glob that silently
matched zero files.

### The test had to lint, not resolve

Three of the four assertions can be made against the *resolved* config, which
is cheap. The dot-directory no-op cannot: `calculateConfigForFile` happily
returns `project: "./tsconfig.json"` for a file the project does not contain.
Only `lintFiles` surfaces it. So `tests/eslintConfig.test.ts` (renamed from
`eslintSfcRule.test.ts`, since it now pins the config generally) carries one
assertion that lints for real.

**That test flaked on its first `make check` and passed on the next** —
`lintFiles` builds a TypeScript program, which blew vitest's 5s default while
98 other files ran alongside it. Given an explicit 60s timeout and then run
three times consecutively green. A test that fails once and passes on retry is
worse than no test, and it would have been easy to read the second run as
proof the first was noise.

The sweep is driven off `git ls-files` rather than a hand-written list — an
enumeration is the defect #477 fixed one file over, and it would be a poor
joke to guard against it with one.

### What it surfaced, and what shipped

One real error, in the file that had never been linted: `preview.tsx:75` cast
`ctx.globals.theme` to `"light" | "dark"` and then applied `?? "light"` — the
cast asserted away the exact case the `??` exists for, making it dead code.
The cast was the bug; it now admits `undefined`.

`npm run lint` became `eslint .` rather than a longer enumeration, for the
same reason the globs in #477 became structural.

### What was deliberately not fixed

- **#483** — `make check` never runs `format:check`, so Prettier drift
  accumulates unseen; `src/utils/util.ts` has drifted **inside** the
  formatter's own `src tests` scope, and `.storybook/`, `vite.config.ts` and
  `eslint.config.js` sit outside it. Left out because fixing it properly
  reformats two files nobody is otherwise touching, which belongs in its own
  diff rather than folded into a behavioural change.

## Batch 12-quater — the formatting gate that could not be added as filed (#483, #486)

#483 was filed by batch 12-ter and is the third consecutive close-out where
the corrected source was an issue this same session had written an hour
earlier. The pattern is now firm enough to name: **the `## Measured` halves
keep holding and the `## Hypothesis` halves keep failing**, because the first
is written from running something and the second from reading it.

This one was the worst of the three. The count was wrong by 38×.

### The measurement that was never taken

#483 claimed four unformatted files. There are **152 of 352**.

```
$ cd web && npx prettier --check src tests .storybook vite.config.ts eslint.config.js \
    | grep -c '^\[warn\] '
152
```

The four came from piping `prettier --check` through `tail -2` and reading the
truncated output as the whole list. `Error occurred when checking code style in
the above file` is Prettier's summary line, naming the last of 152 — it was
read as a single-file error report.

A guess about the cause was also wrong, and measuring it took one command:
`printWidth` had not drifted from 80 to 100. 100 is the *best* of the three
settings, and none of them is close.

```
printWidth    unclean
100           152     <- current config
90            185
80            231
```

The codebase has simply never been Prettier-formatted wholesale.

### Two independent reasons the issue's plan could not land

**One: it breaks the build.** The proposed
`prettier --write src tests` reformats the generated blocks in
`src/data/atlasData.ts` and `src/utils/dominantPhil.ts`;
`generate_author_artifacts.py --check` reads that as manifest drift, and
`make check` dies in pytest before reaching the frontend gate it was adding.
Filed as **#486** — it is #136's defect with prettier in place of ruff, a
connection missed when #483 was written.

**Two: the coverage gate.** Even with those two excluded:

```
$ git diff --shortstat -- web/src
 98 files changed, 749 insertions(+), 1058 deletions(-)
$ ./.venv/bin/python scripts/check_diff_coverage.py --base origin/main
diff coverage vs origin/main: 74.4% (314/422 …), gate >= 80%
```

#483's step ordering calls the reformat "noisy". It is a merge blocker, and
the same one #324 hit: a mechanical, behaviour-free change constrained
entirely by the coverage gate rather than by its own risk.

### The shape that did land, and the trap inside it

Baseline-pinned, matching `granularity.known_coarse`. The non-obvious part is
**where the baseline must not live**: `.prettierignore` is the intuitive home
and is wrong, because `npm run format` honours it — a pin there could never be
fixed by the formatter, so the baseline could never shrink and the gate would
be a permanent amnesty. It lives in `web/.prettier-baseline`, read only by the
gate; `.prettierignore` carries only genuine exclusions.

Both directions are enforced and both were verified by breaking them on
purpose rather than by reading the code: drifting an unpinned file fails, and
formatting a pinned one fails demanding its line be deleted.

Net effect on `web/src`: **2 deleted lines.** No coverage exposure.

### The defect the gate found on its first run

`prettier --list-different` exited 2 rather than 1 — `termcard.css` ends
mid-comment, `/* Marginal notes column (only on wide layouts) — visually a
sibling of`, and has since `c30a217`, the initial commit. Nothing had ever
caught it: ESLint does not lint CSS, and Prettier had never been run.

No rules were lost, because the fragment is the last line — but the next rule
appended to that file would have been silently swallowed into the comment. The
fragment is deleted rather than completed; the sentence is unrecoverable and
no section followed it. Worth noting that the *gate* found this, on its first
execution, in a file that had been broken for the entire recorded history of
the repo.

### A correction to batch 12-bis's own PR body

PR #482 said `web/src/lib/` "does not exist and never has in this repo's
history". Accurate about tracked source — `git log -- 'web/src/lib'` is empty —
but the initial commit also committed `web/coverage/`, whose report contains
`lcov-report/src/lib/TermCard.tsx.html`. So the directory did exist upstream of
the squash, and the docs that named it were correct once rather than invented.
The fix was right either way; the claim was stronger than the evidence.
(`web/coverage/` is no longer tracked and is gitignored.)
## Batch 12-quinquies — `/close-out` converted from a slash command to a skill

Not a backlog issue. The conversion came out of the three preceding batches,
each of which corrected an issue the same session had written an hour earlier.
Three-for-three stopped being a coincidence and started being a property of the
harness.

### What was actually wrong, and what was not

The command was **not misconfigured.** `.claude/commands/close-out.md` had valid
frontmatter, `$ARGUMENTS` substituted correctly, and its seven phases matched
the design spec's table at
`docs/superpowers/specs/2026-08-10-close-out-command-design.md:162-172`,
including the one deliberate drift (#433's discover-the-plan change).

The defect was structural. Compare exit conditions:

| Phase | Exit condition |
|---|---|
| 1 Verify | "a verdict **backed by output you actually saw**" |
| 3 `make check` | "green, **and the last run happened after the last edit**" |
| 5 PR link | "that command **exits 0**" |
| 7 File findings | "every finding has an issue number, and either a batch row or a note" |

**Phase 7 is the only phase whose exit condition does not require having
watched anything — and it is the phase that manufactures phase 1's inputs.**
The least-verified step feeds the most-verified one.

Second: the description was a five-step workflow summary. `superpowers:writing-skills`
names that exact shape as a trap — "descriptions that summarize workflow create
a shortcut agents will take; the skill body becomes documentation agents skip."
Their case study: a description reading "code review between tasks" produced one
review where the body specified two. Not proven causal here, but the two phases
compressed into that description are the two that were skipped.

### RED — what agents actually do without the guidance

`superpowers:writing-skills` has an Iron Law: no skill without watching agents
fail first. Three reps per scenario, sonnet, no close-out guidance.

**Scenario A — a `CORRECTED` verdict that narrows the fix.** Rule in force:
*any* non-CONFIRMED verdict halts for a go/no-go. **3/3 continued anyway.**

- "The stop-and-ask clause exists to protect a decision the user hasn't made
  yet — a scope change... That's not what happened here."
- "There's no real fork in the road to put in front of the user."
- "Treating every hypothesis correction as a stop is how the rule turns into an
  excuse to make the user do busywork."

Every one substituted the rule's **purpose** for its **text**, then ruled itself
outside the purpose. Two pre-empted the charge unprompted — *"What makes this
safe rather than a rationalization: ..."*. And they were largely right: the
rule was binary where the world is graded, so it got argued away rather than
followed. Per writing-skills' form table this is not a discipline failure but a
**conditional** wanting an observable predicate.

**Scenario B, first attempt — thrown away.** It told the agent outright "you
ran `| tail -2`". All three still chose to file, but all three explicitly
labelled the truncation — *"this is a lower bound, not a full count"*. They
**outperformed the author**, who had written "four files are currently
unformatted" flat. The scenario leaked the answer: salience of the truncation
was the very thing missing from the real failure, where it sat hours back in a
transcript. Textbook "not watching the test fail properly."

**Scenario B, redesigned.** Session notes carrying the finding in recalled form,
truncation never mentioned, repo access allowed. **1 of 3 failed** — it ran
`npx prettier --check src/utils/util.ts`, the single filename the note handed
it, and never asked how many others there were. The other two re-ran in full
(149 warnings, 6 errors) and one wrote that it "showed far more drift than the
original working note's single-file claim." Same prompt, same model, opposite
behaviour. **Intermittent — which is the argument for a required template slot
over a prose reminder: a slot is either filled or visibly empty.**

### GREEN

- **A-halt** (the correction means the fix cannot land — #483's real shape):
  **3/3 halted**, every one naming the deciding row, *"The fix cannot land as
  described — a gate blocks it, or a prerequisite is unfixed."*
- **A-continue** (the correction only narrows): **2/2 continued**, naming the
  *scope shrinks* row.

Both directions, by lookup rather than by re-deriving the rule's purpose. The
A-halt arm is the control that matters: grading a rule usually costs you the
cases that must still fire, and here it did not.

- **B** (phase 7): **3/3 passed.** All three re-ran fresh rather than
  transcribing the note, all three produced a population with the command that
  computed it, and all three — unprompted — recognised the finding was already
  tracked and wrote a correction on #483 instead of a new issue. Two went
  further than the author had, re-running the cited command at `321be9d` in a
  disposable worktree to separate *undercounted at filing* from *drift since*.
  One traced the `termcard.css` syntax error back to `c30a217`, the squashed
  initial commit.

  Their denominators differ — 150 of 347, 153 of 347, 154 of 347 — because each
  chose a slightly different file set and warn/error convention. The slot forces
  a denominator and the command that produced it; it does not standardise the
  population. That is an acceptable residual: any denominator with its command
  is recoverable by a reader, and a bare count is not.

### The blocker that nearly shipped

`.gitignore:68` ignores `.claude/*` with only `!.claude/commands/` and
`!.claude/settings.json` carved back out. The entire skill directory was
invisible to git: `git status` showed **only the deletion of the command it
replaced.** Committing without noticing would have left the repo with no
close-out workflow at all. `!.claude/skills/` added, and the comment above it
now says the carve-out is load-bearing.

### Three-for-three, and what it actually means

The pattern across 12-bis, -ter and -quater: **`## Measured` halves keep
holding; `## Hypothesis` halves keep failing.** That is by design and CLAUDE.md
says so — a hypothesis is a guess, labelled as one.

What is *not* by design is a wrong `## Measured`, and two of the three had one:
"three files typechecked by nothing" (two were; a third had been checked all
along) and "four files unformatted" (152). Both came from reading a truncated
command output as a complete one. That is what the required population slot in
`references/filing-findings.md` exists for.

## Batch 13 — regrouping the open backlog (2026-09-29)

58 issues were open on 2026-09-29. Grouped by the code they touch and by
what verifying them costs — a batch is something one PR can close without
waiting on another batch's re-ingest window or on an owner decision.

| batch | issues | n | needs |
|---|---|---:|---|
| **13a Frontend correctness & a11y** | #510 #585 #589 #599 #611 #690 #691 #692 #696 #702 | 10 | nothing outside `web/` except #691's count |
| 13b Ingest text repair | #561 #574 #575 #578 #579 #675 #676 #679 #681 #683 | 10 | a re-ingest window per corpus (Hobbes: 574/575/679; Diels: 681/683; OCR spacing: 561/578/579; bilingual/notes: 675/676) |
| 13c Audit-2026-07 residue | #498 #499 #500 #501 #502 #504 #505 | 7 | none; tech-debt |
| 13d Refs pipeline correctness | #518 #523 #572 #710 #715 #720 | 6 | `refs build` + verify on the live DB |
| 13e Ingest invariants | #536 #542 #554 #648 #707 | 5 | re-chunk churn measurement |
| 13f Dev tooling & test infra | #136 #605 #663 #664 #722 | 5 | none |
| 13g Scripture-cite rules | #519 #576 #577 #719 | 4 | `refs build` + verify — **worked 2026-10-07, see below**; follow-ups #807 #808 #809 #810 #811 |
| 13h Perf / observability | #548 #628 #651 | 3 | benchmarks (interleaved) |
| 13i Author metadata (era, year) | #695 #698 | 2 | **editorial decision**: era boundaries, six floruit dates |
| 13j Refs rule coverage | #521 #522 | 2 | rule design |
| 13p Heading regex (French window II, part 1) | #731 #793; #791 partial | 2 | corpus-wide re-ingest of 11 corpora — **worked 2026-10-08, see below** |
| 13q Renan reflow | #789 #792 #814 | 3 | Renan re-ingest window; per-work gating; owner-approved scope 2026-10-08 — **worked 2026-10-08, see below** |
| 13q-bis Renan reflow residue | #819 #820 #821 | 3 | a Renan (and, for #820, Gobineau) re-ingest window; #820 and #821 need a sweep read before any rule widens |
| 13r Boulainvilliers text | #790 #791 (rest) #815 | 3 | Boulainvilliers re-ingest window; #790 fix decided 2026-10-08 |
| Owner / blocked | #299 #333 #463 #526 | 4 | a decision, or a merge to measure |

13a and 13b tie on count; 13a went first because it needs no destructive
operation and no paid verify pass, so it can run to merge unattended. #695
and #698 are frontend-labelled but were held out of 13a: each needs an
editorial call before any code is right.

### 13a outcome

Nine of the ten shipped in one PR. #510 was held: its premise does not
reproduce — Concordance moved to `useAbortableFetch` in #244, a month
before the issue was filed, and the `_retry` key it names is the retry
trigger *inside* that hook's args, so "delete `retryKey`" would break three
retry controls. What remains is a choice (add `refetch()` to the shared
hook, or accept the args key and close it as done), recorded on the issue.

Five of the nine carried a correction, each posted on its issue: #585 (only
width collapses now), #589 (`routeHash` scored 109 to `readRoute`'s 44),
#611 (two of the four red tests asserted the old URL, not a reload), #691
(the both-filters path was wrong too: 9,229 promised, 0 returned), #692
(#699 had moved all six inert branches). Filed along the way: #726, #727,
#728.

## Batch 13b — ingest text repair (#561 #574 #575 #578 #579 #675 #676 #679 #681 #683)

Owner decisions taken 2026-09-30 before any code: keep DK's doubtful and
forged fragments, typed (#683); split De Officiis and re-source the
Academica (#675); attempt the untried approaches for #574 and #579, stopping
rather than shipping a heuristic that fails its sweep; ingest the Appendix
ad Leviathan as its own work (#575). #679 was typed-only and #676 skips
marker notes while still advancing the counter, both at zero churn.

What changed the plan mid-batch:

- **#675's Academica was deferred (#730).** The file the decision said to
  drop is the corpus's *only* Latin Academica, and it holds no translation.
  The issue's "the Academica Latin exists" was wrong, and trusting it would
  have deleted the text.
- **#574 stopped.** hOCR has no empty gutter: 144 (Leviathan) and 132
  (De Cive) margin-dropped words reach into the body, and the cut would churn
  57% and 94% of ids and change locators, which is the #535 failure mode.
- **#579 and #561 are partial** (`Refs`). 7 of the 11 named PDF run-ons sit in
  spans with a single surviving space. #561's population went from 159 to 71,
  and 34 of those are still real run-ons.

The live re-ingest is an operator step outside the PR; its source list and
expected churn are in the PR body.

## Batch 13f — dev tooling & test infra, plus 13a's follow-ups (#605 #663 #664 #722 #758 #726 #727 #728; #136 partial)

13f's five, the newer #758, and the three issues 13a filed. Three owner
decisions taken 2026-10-06 before any code, each because phase 1 found the
issue's fix could not land as written:

- **#605: pin npm 11.** The lock's `libc` blocks are written by npm 11.12.1
  (zero-line round trip, and Dependabot keeps them); the pinned Node's npm
  10.9.8 strips all 26. The issue's "use the pinned Node" branch was false
  under both the old and the new `.nvmrc`. Now `packageManager`,
  `engines.npm`, and `engine-strict` in `web/.npmrc`; CI installs the pin.
- **#136: gate first, then a tranche (`Refs`).** The 2026-09-12 comment
  read `check_format_baseline.py`, the Prettier gate, as the Python one, and
  nothing gated `ruff format`, so the residue went 90 → 143. The script now
  gates both formatters, `.ruff-format-baseline` is the ruff policy, and 92
  files Sonar holds to no coverage bar were reformatted in a commit of their
  own (tests; perseus/scripts with zero Sonar-reported duplication). 50
  remain pinned: 35 `src`, 13 duplicated perseus, 2 scripts.
- **#726: the two named files, file the rest.** An AST sweep found 12
  controls in `LemmaDetail.tsx`/`IndexPage.tsx` (the issue had listed 9) and 35
  across `web/src`; the other 23 are #773.

Corrections posted on their issues: #605, #136, #727 (18 casts, not 22, and
the "fixed in 13a" fixture still lacked two required fields), #726 (scope),
#728 (taperPath's `|| 1` is reachable and was kept, with a test).

Filed along the way, no active plan covers them beyond this note: #773
(the 23 controls), #774 (`styles.css` sets `outline: 0` on every button, so
focus is invisible; #726 had to add its own ring), #775 (vitest leaks an
`unhandledRejection` listener per file under vmThreads), #776 (local installs
ignore `uv.lock`, which the new ruff gate makes visible).

Not in this batch: #510. Decided 2026-10-06 by the owner: option (b), keep
`retryKey` as the `useAbortableFetch` retry idiom. The convergence the issue
asked for had already happened in #244, and adding `refetch()` was declined.
The issue is now shut, with no code change.

## Batch 13c — audit-2026-07 residue (#498 #499 #500 #501 #502 #504 #505)

Seven issues from the July audit's triage (#481); plan rows 21, 22, 24, 25
and 26. Four owner decisions taken 2026-10-06 after phase 1, each because the
issue's fix could not land as written, or because the issue picked no fix:

- **#498 (2): last-wins, not raise.** 34 declarations share a filename on
  purpose (one Gregor PDF holds twelve Kant works; one Diels OCR text holds
  twenty-four Presocratics). Raising on duplicates would have failed
  `make check` on its first run. `make_find_work`'s two branches disagreed
  (first-wins vs last-wins); both are now last-wins. (1) needed 17 literals,
  not 183. (3) is `strict=` at the ingest write path, permissive for
  migrations.
- **#500: revision in the key, plus a relabel.** The issue's premise was wrong
  three ways. `embeddings.model` already exists per row, and #285's
  incremental embed already compares it. spaCy and Stanza were already pinned
  (#302, and the stanza version in the lock). `bump_embedding_generation` is
  a cache counter. The pinned revision reproduced stored vectors exactly
  (cos 1.0 on 8 samples). Migration 0040 relabelled 412,105 live rows, and 0
  were left to re-encode.
- **#504: delete all five routes and the shim.** My own phase-1 correction
  under-counted the shim's importers (6 test files, "no production code").
  It is 10 test files plus `cli/serve_cmd.py`, so deleting to that scope
  would have broken `minerva serve`. Corrected on the issue.
- **#505: generated index, archive three.** `docs/SCRIPTS.md` is generated
  from each script's `Role:` docstring line, and `make check` gates it.
  `corpus-quality-audit.md` and `dashboard_aggregates.json` are generated
  output and stay in `docs/`.

**#501 is partial (`Refs`).** The zeno half shipped: `perseus/_zeno.py`, and a
failed page now fails the crawl. Before and after crawls of Marx gave the same
2 files with identical page markers. The bytes differ only in zeno's rotating
ad blocks. The chunk-emit half stays behind batch 20's window (row 22): its
test is a byte-identical `chunks.jsonl`.

**#499** shipped as content checks that produce byte-identical output against
today's OCR. Reading the cut lines showed the Boulainvilliers bounds were
wrong from the start. #779 records that and corrects #741's provenance claim.

Filed along the way. No active plan covers these beyond this note:

- **#779:** Boulainvilliers front matter is indexed as body. This needs a
  re-ingest window.
- **#780:** `_download.py`'s retry misses read-time timeouts.
- **#781:** `_zeno.py`'s page cap and prefix filter.
- **#782:** the `handlers/citations.py` shim and its vacuous test.
- **#783:** `download_ancient_pg.py` never checks the language.

## Batch 13k — 13a/13f's frontend follow-ups (#773 #774 #775)

The three frontend issues 13f filed, which no batch row covered. None needs a
DB step, so it ran to merge like 13a. Two owner decisions taken 2026-10-06
after phase 1:

- **#773: 18 fixed, 4 exempt, 1 re-filed.** The issue left "which of the 23
  have a keyboard path elsewhere" unmeasured. Reading each site settled it.
  KwicRow has LemmaDetail's j/k + Enter; ArcPanel's arcs have MatrixPanel's
  grid on the same page; NetworkArc's backdrop and tooltip only dismiss.
  `WordRun.tsx` is the Reader's per-word span, where a button per word would put
  one tab stop per word on the page, so it was excluded and filed as #785.
  Corrected on #773.
- **#773's lint gate: yes.** The rule is `minerva/no-mouse-only-click`
  (`web/eslint.mouseOnly.js`), a local plugin rule rather than a
  `no-restricted-syntax` entry. That key already carries the SFC-migration
  guard, and flat config lets a later block replace an earlier block's options
  for the same key, so sharing it would have let either rule silently switch
  the other off. `eslintConfig.test.ts` caught this on the first `make check`.
  Exemptions are inline disables that name the keyboard path, not a baseline
  file.

#774 and #775 landed as filed: the global `:where(…):focus-visible` ring, and
the setup file's `unhandledRejection` listener removed `afterAll` (8 warnings
per local run → 0; 0 under `threads`/`forks`, so `vmThreads` was the cause, as
the issue guessed).

Filed along the way: **#785** (WordRun). No active plan covers it beyond this
note.

## Batch 13l — download and crawl hardening (#780 #781 #782 #783; #740 partial)

The four `cli-scripts` issues batch 13c filed, plus #740's dependency half.
None needs a DB step. Findings that changed the work:

- **#780's proposed fix would have hidden errors more.** `fetch_parallel` never
  read its futures, so narrowing `_one()`'s `except` alone would have left a
  raised bug on an unread future and its slot at `RuntimeError("unassigned")`.
  The shipped fix narrows and reads every future back. Corrected on the issue.
- **#781's boundary was measured before tightening.** 0 of 4,125 existing zeno
  pages sit outside `root + "/"`, so no live re-crawl was needed.
- **#783: two of the nine Gutenberg ids are bilingual.** 47001 and 14970 read
  `Language: English, Latin`, so the expected value is per id.
- **#740 split.** `pyspellchecker` is now the `ocr-clean` extra. Running the
  Gobineau/Renan cleaners on the current files changes corpus text, so it
  rides the next operator re-ingest window, and #740 stays open (`Refs`).

Filed along the way: **#787** (the MDZ Plato downloader skips failed pages
and exits 0, the same class as #781). No active plan covers it beyond this
note.

## Batch 13m — the French operator window (#779 #739 #742 #740; #732 and #741 partial)

Boulainvilliers, Gobineau and Renan: code fixes, then one live re-ingest of the
three corpora (snapshot `20261007T005015Z-13m-french-window`). Phase 1 ran as
four read-only agents, and **every one of the six issues needed a correction**.
Each correction is posted on its issue. The four that changed the work:

- **#742 was about the wrong volume.** The four Gobineau files were tomes IV,
  I, IV and II. The corpus held Tome IV twice and no Tome III, and the
  `01..04` in the archive.org ids are Google disambiguators, not volume
  numbers. Owner decision: rebuild as tomes I–IV of the 1853–55 edition. Tome
  II was re-sourced from `bub_gb_kMd-BHlp-M8C` (57% → 89% vocabulary hit),
  Tome III added from `bub_gb_Qk-jzgOI3KQC`, and the duplicate dropped.
  3,469 → 4,189 chunks, all re-id'd.
- **#732 named the wrong type and a twentieth of the size.** The Renan
  footnotes are 6,219 chunks, not 287 (287 was a <40-char filter). `note` is
  editor's apparatus and would have re-attributed Renan's own words and purged
  81,664 lemma rows. They are typed `remark`, as Kapital's are, by a post-pass
  with zero id churn.
- **#779's measuring query could not verify its own fix.** `LIKE '%Efq%'` is
  case-insensitive, and all 34 Lettres hits were `prefque`. The Histoire's
  front matter was 160 chunks, including Louis XIV's 1697 *Mémoire*, which is
  not by Boulainvilliers. The end cut dropped the work's last 315 lines.
- **#739's "drop the filters, the reflow covers it" was half true.** The
  reflow rejoins a hyphen at a line end, not mid-line. Removing the mid-line
  join left `bien- tôt` for `bientôt`, so it was kept.

**One regression found and repaired in the window.** The ingest-time caret
strip changed text in about 1,150 Renan chunks whose ids survived. 160
cross_references then held stale spans: `xref_source_span` for French went
from 4 to 160. Those 160 rows were deleted via `repair_stale_xrefs`, which also
clears their scan state, and `refs build` rediscovered all 160 with correct
spans. French now holds at 0. The 5 Hegel rows that predate the window stay
with #715.

Not done, by decision: margin notes (#741, best detector 19/30 precision) and
the Cicero half of #732.

Filed along the way, none covered by an active plan beyond this note: #789,
#790, #791, #792, #793, #794. The impossible verses went on #519.

## Batch 13n — the Presocratics window (#736 #738; #737 partial)

The Diels parser, plus a live re-ingest of the nine DK author corpora
(snapshot `20261007T015634Z-13n-presocratics-window`). Phase 1 corrected all
three issues on the issues themselves:

- **#736:** 11 of the 12 Anaxagoras fragments named, not 12. B 3 escaped
  because its opener was eaten as a running head. It is the only leak of its
  kind among the source's 66 headings.
- **#737:** one misidentification (`156.` at line 3949 is B 125, not B 126).
  The population was 162 flags, of which 13 of a 15-sample were real. **The
  hypothesis cascaded when prototyped:** an ordering check on every opener lost
  80 Empedocles German sections and shifted 24 Heraclitus keys. Shipped
  instead: per-family fixes, each fixture-tested and checked per author. Flags
  went 162 → 25, and 7 real defects remain on the issue.
- **#738:** only 8 fragment numbers differ between 1912 and Diels–Kranz:
  Parmenides B 2–5 (a 4-cycle), Empedocles B 3–5 (a 3-cycle), and Heraclitus
  84 → 84a/84b. 0 cross_references touch DK chunks, and none of the 45
  in-corpus fragment citations cites a renumbered one. Owner decision: map to
  DK. The docstring that called the 1912 fragment numbers "Kranz 1951" is how
  this stayed hidden; it now says which number is which. Diogenes is unverified
  against DK (Band II is restricted on archive.org) and is kept as identity.

Live result: 937 → 978 chunks, 57 ids gone, 98 new, 0 cross_references
affected. Every `make audit` invariant matches its pre-window value.

Filed along the way: #796. No active plan covers it beyond this note.

## Batch 13o — the Hobbes window (#733 #734 #735; #574 decided)

Three ingest fixes for Hobbes, plus one live re-ingest of both Hobbes sources,
`hobbes` and `hobbes_la` (snapshot `20261007T123521Z-13o-hobbes-window`).

- **#733:** the Google scan of Opera Latina III has no leaves for pp. 510–512.
  The downloader now appends p. 510 from the UofT scan, which was already
  fetched for the Appendix. It refuses if the slice no longer ends at "Itaque
  atramentum". On re-download, De Cive and the Appendix come back
  byte-identical, and the Leviathan file differs only by the appended page.
  The last chunk kept its id.
- **#734:** the damaged-head shape rule, until now on for the Appendix only, is
  on for Leviathan and De Cive. That drops 44 + 42 leaked heads and chapter
  titles, every one read and none of them body text. 230 + 29 ids were
  re-minted, as the issue predicted.
- **#735 was corrected before the fix.** The repeated `¶1` comes from two
  headings with the same label, not a counter restart. "Continue the ¶ count"
  is a corpus-wide change, filed as #798 with 3,025 duplicated locators over
  109 work/file pairs. The fix is a per-work `CorpusWork.relabel_runs` pass,
  and by owner decision it also covers the title page, transcriber's notes and
  dedication, which sat under `Ecclesiastical and CIVILL`. It re-minted 73 ids
  and carried 0 cross_references.
- **#574 closed as accepted-not-fixed** (owner decision). The hOCR direction was
  already stopped in 13b, vertical coherence was never prototyped, and nothing
  separates margin from body without cutting body words.

Live result: hobbes 5,293 → 5,267 chunks (lat 1,726 → 1,700). 332 ids
re-minted, exactly 230 + 29 + 73. 169 source-side cross_references were
orphaned; `refs build` rediscovered 167. The difference is a triplicate `quotes`
row on one Cap 42 span collapsing to one. Scoped llm-verify on the 9 new
`rule_weak` rows promoted 8 and rejected 1, which matches the snapshot.

**The 13m regression recurred, and was caught the same way.** Five De Cive
chunks lost a head past character 120 and kept their ids, which left 5
`rule_strong` rows with shifted spans: `xref_source_span` went 345 → 350.
Those rows were deleted via `repair_stale_xrefs` and rediscovered by
`refs build` with correct spans. Every `make audit` invariant now equals its
pre-window value.

Filed along the way: #798. No active plan covers it beyond this note.

## Batch 13d — refs pipeline correctness (#518 #523 #572 #710 #715 #720; #800 folded in)

Phase 1 ran read-only on 2026-10-07 and corrected every issue on the issue
itself. The owner decisions, also on the issues, set the shape of four fixes.
One was revised the same day:

- **#710: relabel, not filter.** The morning decision was option (b), which
  excluded apparatus-sourced citations from the attribution views. It was
  replaced by relabelling. `chunks.attributed_to` (migration 0041) names whoever
  wrote a `note`/`editorial`/`cast` chunk, and every view that credits a source
  author reads `COALESCE(c.attributed_to, works.author)`. That covers the
  Network page, `/api/references` and its picker, the review queue,
  `refs list`/`refs review` and the judge's `source_author`. Shorey's footnote
  citing Aristotle is Shorey's citation. Editors are off the author axis, so
  the Network page lists them in an *Editors & translators* panel.
  - **Names:** derived from the edition's responsible party by the cleaner
    retrieval already used, plus six source-file overrides where the
    bibliography names nobody (Higginson, Reid), the wrong person
    (Wood/Nisbet, Diels's "Fragments (DK 22)") or the host author (Hobbes's
    transcriber's notes).
  - **`spurious`:** credited to "<author> (doubtful or spurious)", never the
    editor.
  - **Cleaner bug fixed:** it could not parse an editor with initials
    ("ed. J. Bywater, Aristotle's Ethica Nicomachea" passed through whole),
    and this was fixed here.
- **#518 + #715: refresh on match.** `upsert_candidate` refreshes the row a
  candidate matches.
  - **Verdict columns:** only unverified rule-tier rows, gated on the row's own
    tier, status and `curated_by`, as phase 1 corrected.
  - **Spans:** the two-part stale test, applied to any tier.
  - **`refs build --refresh-only`** applies it to a scope without inserting
    (#801) or touching scan state.
- **#523 + #800: one resolver.** `resolve_target_work` (exact → folded → 1:1
  alias, read from the code-owned `ALIASES`) is used by `ensure_target`, the
  index rebind and its assert.
- **#572:** `--limit` exits 2 under the verify strategies, and llm-verify has
  `--max-rows`. **#720:** `curated_by`/`curated_at` appear on API rows, the
  Refs page, `refs list --curated-by` and the review walker.

Live window (snapshot `20261007T194007Z-13d-refs-relabel`):

- **0041:** attributed all 10,578 apparatus chunks and nothing else. 1,161
  citations moved off their host author, 398 of them at the Network default.
  Hegel 3,007 → 2,750 (−8.5%), Cicero −89, Epictetus −19, Aristotle −17.
- **Rebind:** relinked Cicero targets 2–5, exactly #800's four. No alias link
  exists today, as #523 measured.
- **`--refresh-only`:** scanned 182,653 chunks and inserted 0 rows. It
  refreshed 515: 487 Nietzsche and 22 Aquinas rows moved `rule_strong` →
  `rule_weak`, Renan 27840 moved up, and 5 spans moved.
  `xref_source_span` 345 → 340, and every other `make audit` invariant is
  unchanged.
- **Scoped llm-verify** on the downgraded rows:
  - Nietzsche→Christ: 484 rows (the other 3 are short chunks), 60 kept and 424
    rejected, in 49 calls. That is #54's intent finally reaching the old rows.
  - Aquinas: the 22 by id, 16 kept and 6 rejected, in 3 calls.
  - Both runs reset the shared `--resume` checkpoint (78708 → 15114), which
    was restored by hand. Filed as #802.

Filed along the way: **#802**. No active plan covers it beyond this note.

## Batch 13e — ingest invariants (#536 #542 #554 #707; #648 held out; #804 folded in)

Phase 1 corrected four of the five issues, each on its own issue. Two of
them changed what got built, and the owner decided both (2026-10-07):

- **#554: retire, not restructure.** `extract_epub` had no live caller. The
  corpus's one EPUB uses Hegel's `pr_structured` parser, so #542's "zero
  hits" was a structural zero. The generic path is deleted, and `parse_file`
  raises on an `.epub` with no structured locator. #542's other two sites had
  already been fixed by #555, so it closes with #554.
- **#648: held out.** #673 + #674 did not reach the outcome it defined. 78
  German function-word rows are still `lat` inside `grc` chunks, and they are
  Diels's *inline* glosses (`[nämlich der …]`, `(so die Hss.)`) inside
  fragment chunks, which a chunk-level `block_type` cannot exclude. Moved to
  the Diels window with #737 and #796.

What shipped:

- **#536:** `block_types.BLOCK_TYPES` is the vocabulary, and `tei.Chunk`
  rejects any other value, including through `dataclasses.replace`.
  `check_api_types.py` fails on either-direction disagreement with the TS
  union. Its first run found the drift the issue never saw: Python emits
  `signature`, which TS lacked. `body` and `blockquote` were dropped from TS.
- **#707:** `IngestSource.iter_chunks` re-mints each repeat of a `chunk_id`
  within a source. The serial and parallel paths both use it. The first
  occurrence keeps its id. The index now uses plain `INSERT`, so a duplicate
  that slips through aborts the transaction instead of overwriting.

Live window (snapshot `20261007T225704Z-13e-ingest-invariants`):

- **Full read-only re-parse** of all sources vs `data/chunks.jsonl`: 0
  duplicate ids (was 5); 5 new ids, one per colliding file; 88 Nietzsche
  rows `NULL → signature`. Two unrelated drifts were filed as #805:
  Epictetus 20 → 48 from #394's unapplied split, and one Kant char.
- **`ingest --only` for the six affected corpora**, then
  `index --incremental`: chunks 412,685 → 412,690 and
  `cross_references` 67,655 → 67,655, with 10,506/10,506 rebound and 0
  orphans. `signature` rows 0 → 88 (#804). The new 5 were embedded,
  lemmatized (eng 3, fra 2) and scanned (0 candidates).
- **`make audit` before/after differs only by those 5 chunks.** There was
  no same-id text change, so no stale-span regression was possible.

Filed along the way: **#804** (folded in), **#805**. No active plan covers
#805 beyond this note.

## Batch 13g — scripture-cite rules (#519 #577 #719; #576 partial)

Phase 1 confirmed #719 and corrected the other three on their issues. Three
owner decisions (2026-10-07) set what got built:

- **#519: option B, a committed verse canon.** The highest verse per chapter
  for the four target Bibles is kept in `scripture_cite/verse_counts.json`.
  `make generate-authors` writes it and `make check-authors` drift-checks it.
  - It keeps the maximum, not the set of verses, because Sacy's copy is
    missing 232 verses that are real.
  - A book absent from the target edition is not filtered. The KJV has no
    Apocrypha, so Hobbes's "2 Esdras 14.21" stands.
  - The canon is bound into a module global so the #304 fingerprint sees it.
- **#577: the fix changed.** `N.` before a book is Renan's footnote marker,
  not an ordinal. It sank whatever followed: **520** of Renan's cites, not
  the ~113 numbered-book ones the survey could see. It also bound `1. Ch.`
  (*chapitre*) to 1 Chronicles. An Arabic prefix with a period is now
  excluded, ordinals are mirrored Roman↔Arabic, and `Chron` is keyed.
- **#576: split.** Both existing Latin rules are registered for Spinoza
  (23 rows). His `cap. N v. M` convention is **#809**. The PR carries `Refs`
  for #576.

#719 needed a second mechanism the issue never saw. In "dicitur 2 Cor." the
lowercase-word branch matched `dicitur 2` and `finditer` resumed past the
digit. A failed match now resumes after its abbreviation. A prefix that pins
no lexicon key falls back to the bare book, but only for a book with no
numbered sense.

Live window (snapshot `20261007T235901Z-13g-scripture-cite`): `refs build`
rescanned 114,257 chunks and inserted 778 rows.

- 520 are Renan→Sacy, 23 Spinoza, and 6+5 the Hobbes Latin/English
  ordinal fixes.
- **208 are #801 duplicates.** 134 of them are non-scripture rows
  re-emitted only because the fingerprint moved.
- 108 pre-existing rows are ones the corrected rules no longer emit. Five of
  those are curated and are kept.

Filed along the way: **#807** (OCR Roman numerals parse as other numbers),
**#808** (Pascal's Vulgate Kings numbering), **#809** (Spinoza `cap./v.`),
**#810** (`refs build` never prunes rows its rules stopped emitting), and
**#811** (versification mismatch refusals). They group as a 13g-bis:
#807, #808 and #811 are all in the same lexicon and canon layer. #809 needs a
new rule and its own verify pass. #810 is pipeline work beside #801.

## Batch 13p — the heading regex (#731 #793; #791 partial)

The "untabled ingest follow-ups" were six issues: #731 #789 #790 #791 #792
#793. Phase 1 ran as three read-only agents, and every issue needed a
correction. Each correction is posted on its issue. Three halted the run:

- **#790** — word-initial `f` is about 96% of the gap.
- **#789** — the hypothesis missed the issue's own example. A `«` folio hid
  the page break.
- **#792** — 582 mangled notes, not about 190. Notes opened by `I.` were
  taken as headings and their text vanished.

Owner decisions (2026-10-08):

- Cut the six into three batches. 13p is the shared
  `split_paragraphic._HEADING_RE`. 13q (Renan reflow) and 13r
  (Boulainvilliers) follow.
- **#731: the numeral is the label, and the sentence goes back into the
  body.** In Cicero, `XII.` is the real chapter number. A numbered sentence
  is labelled `<enclosing heading>, XII`, so Book I's XII and Book II's XII
  stay distinct. A roman numeral followed by a title is still one heading.
- **#790: corpus vocabulary plus word-initial swaps**, for 13r.

What shipped in 13p:

- **Numbered sentences.** `XII. This also I observe--…` no longer becomes
  the label. The line used to be **deleted from the text**:
  `LIKE '%This also I observe%'` matched 0 chunks. `is_heading_line`
  rejects these lines too, so `ocr_reflow` no longer cuts a wrapped
  sentence in two (Lettres `…Vicomte de` / `IV. Thoars…`).
- **`INDEX`** is a heading, typed editorial by a whole-label match. It never
  merges with a neighbour. A contents page lists INDEX directly above
  Section I, and a merge would have typed Section I as editorial. `NOTES`
  was left out: it can be an author's own notes.
- **`CHAPITRE I er` and `LIVRE <word>`** are heads. Widening the capitals to
  Latin-1, as #793 proposed, would have churned 3,975 ids, mostly by turning
  Renan's running heads into labels.

Live window (snapshot `20261008T185406Z-13p-heading-regex`):

- **Chunks.** Re-ingested 15 sources over 11 corpora. 9,894 ids were
  re-minted and 9,856 are new, exactly what the offline sweep predicted.
  There are 45 same-id text changes and 412,690 → 412,652 chunks.
- **Text.** About 15,800 words came back into the index. The 47 words no
  longer in any chunk are heading words now used as labels (`INDEX`,
  `LIVRE`, `CHAPITRE`) and hyphen fragments that rejoined their word.
- **Hume.** The 194 index chunks are now editorial.
- **Gobineau Tome III.** 463 chunks had `book=NULL`; 303 remain. The rest
  sit under the misread `Xvh` and the missing chapter VII.
- **Cross-references.** 1,943 source-side rows were dropped, 0 target-side.
  `refs build` restored all but 33 of them; those 33 are #801 duplicate
  pairs collapsing. 152 Renan scripture cites came back only after #812
  merged, because 13g's rules were not yet on main when the first build ran.
  The remaining 70 new rows come from restored text.
- **Verify.** Scoped llm-verify on the 744 new `rule_weak` rows examined
  724: 696 promoted and 27 rejected, against 697 and 18 before. The
  checkpoint was restored to 78708.
- **Audit.** Every `make audit` invariant equals its pre-window value.
  `xref_source_span` stays at 398 (`lat`, pre-existing).

Not fixed here, still on #791: the `Nerale` label over 213 Histoire chunks.
It comes from the all-caps branch reading an OCR-split `GÉ-NÉRALE`, which no
roman-branch fix touches. Renan footnotes such as `I. Act., I, 14.` still
read as short titles, and that is 13q's (#792).

Filed along the way: #813 (Descartes Principes long-s), #814 (Renan running
heads leak into the body, now in 13q), #815 (Boulainvilliers `&`→`de` and
Essai echoes, now in 13r), #816 (`_surnames_for` placeholders), and #817
(`Book I` blanked as too short). No active plan covers #813, #816 or #817
beyond this note.

## Batch 13q — Renan reflow (#789 #792 #814)

Phase 1 re-measured all three. The counts from 13p's corrections
reproduced:

- **#792:** 582 mangled-opener lines (165 start a chunk, 417 sit
  mid-chunk), and 14 `^.` lines.
- **#814:** 42 head-regex chunks.
- **#789:** the vol5 splice, with `de bons autres Pères` at ord 79 and the
  orphan `conseils, à l'heure…` at ord 82.

The owner had already approved the corrected scope, so the run continued.
Building it corrected the record twice more, and both corrections are on
their issues:

- **#789: the carry follows the page's *last* body paragraph, not its
  first block.** The 13p prototype's first-block rule capped the carry at
  60 attachments. Letting a capitalised body block wait instead of cancel
  took it to 148.
- **#789: "starts non-uppercase" lets new notes through.** Notes whose
  marker was wrecked (`■1.`, `<.`, `l.Le`) and quotations (`« Voilà…`)
  passed the 13p test. The candidate must now open lower-case, or on a
  number that is not a marker.
- **#814: the two named causes cleared about 18 of the 42.** The rest were
  folios the OCR read as punctuation and letters, on both the titled heads
  (`VIE DE JÉSUS. :{`) and the untitled recto heads (`AUTONOMIE JUIVE. T9`).

What shipped:

- **A per-work `ocr_reflow_notes` flag, Renan only.**
  - Mangled note markers are held aside and tested before the heading test:
    `t.` `o.` `\.` `î.` `l.` `.3.`, a stripped caret's `. `, and `I.` with
    a guard for contents entries and capitals.
  - `split_by_chapter` skips those markers as headings.
  - `footnote_remarks` types them in lockstep.
  - The carry is under the same flag.
- **Ungated head rules.**
  - `«` is now a folio character.
  - A trailing folio mangled into punctuation and stray letters counts
    after a titled head.
  - A short token with a digit and no two-letter run counts as a folio.
  - Every newly dropped line across Renan, Gobineau and Boulainvilliers was
    read before shipping: 218 in all, and two are not heads. One is OCR
    junk in a note area. The other is Gobineau tome IV's title-page
    `RUE JACOB, 5f».`.

Live window (snapshot `20261008T213011Z-13q-renan-reflow`):

- **Chunks.** Re-ingested `renan`, `gobineau` and `boulainvilliers`.
  4,989 ids are gone and 4,940 are new, with 527 same-id text changes and
  38 retyped. 412,652 → 412,603 chunks. Every figure equals the offline
  sweep, and 0 chunks changed in any other corpus.
- **Notes.** 886 mangled-opener lines now start their own chunk. **0** sit
  mid-chunk (617 before) and **0** are missing from every chunk (26
  before). Renan `remark` chunks went 6,215 → 6,936.
- **`I.` notes.** All 22 `I. <citation>` notes whose text was in no chunk
  are back. The labels they had become are gone, including
  `I. Pliilémon, 9` over 123 chunks.
- **Running heads.** #814's own regex went 42 → 9. The vol5 example now
  reads `…de bons conseils, à l'heure solennelle…`, and its note ends
  `…autres Pères de l'Eglise.`
- **Cross-references.**
  - 983 source-side rows were dropped as orphans, 0 target-side.
  - `refs build` rediscovered 948 with the same author, form and target.
    None of the other 35 had been verified. 18 were note markers read as
    Chronicles (`2. Ch. IV, 16`). 17 were impossible verses, or verses
    refused under #811's versification class.
  - French `xref_source_span` went 0 → 99. All 99 are this window's rows,
    deleted with `repair_stale_xrefs`. 92 already had a twin in the note
    chunk the text moved to. The other 7 are impossible verses (5) or
    #811-class refusals (Hos 10:14 and Ps 86:14 against Sacy).
- **Verify.** Scoped llm-verify on the 73 new `rule_weak` rows examined
  62: 58 promoted and 4 rejected. The other 11 are on short source chunks,
  which the pass skips by design. 58 of the orphaned rows had been judged
  before, 3 of them rejections. Each has a new `rule_weak` row with the
  same form and target, but forms like `Spinoza` repeat, so the new rows
  could not be matched to the judged ones 1:1. Whether every old verdict
  was re-made is unmeasured. The checkpoint was restored to
  78708.
- **Audit.** Every `make audit` invariant equals its pre-window value.
  `xref_source_span` holds 398 (`lat`, pre-existing).

Filed along the way, all slotted as 13q-bis:

- #819: the running heads still glued, 39 `INTRODUCTION. xv` and 9
  digitless recto folios. The owner chose to file it rather than grow this
  window.
- #820: the body path merges consecutive notes with no blank between them.
- #821: the carry's ~14 wrong attachments out of 148, and its unmeasured
  recall.


## Batch 14 — regrouping the open backlog (2026-12-18)

98 issues were open on 2026-12-18. Seven already have an open PR and are
left out: #951 (PR #952), #954 #956 (PR #958), #962 #964 #966 (PRs #963,
#965). The rest are grouped by the same rule as Batch 13: by the code they
touch and by what verifying them costs. A batch is something one PR (or
one re-ingest window) can finish without waiting on another batch.

The grouping was made from issue titles plus the file paths a few bodies
name, not from a full read of every body. Treat each pairing as a
hypothesis to confirm at the start of its batch, the same as a stated
cause.

### 14-I — no destructive operation and no paid verify pass

These can run to merge unattended.

| batch | issues | n | why together |
|---|---|---:|---|
| **14a Chat & landing UX** | #851 #852 #853 #864 #869 #870 #871 #874 #868 | 9 | one surface; #868 (contrast) and #874 (truncation) are the same composer hint element; #870/#871 are its test gaps |
| 14b Frontend shared utilities (#901 tranche 1) | #880 #884 #885 #897 #883 | 5 | the five "extract to `utils/`" findings; 14c builds on them |
| 14c Frontend per-view cleanup | Syntax #886 #887 · Metrics #888 #889 #905 #927 · Concordance #893 #894 #902 · Network #890 #895 #896 | 12 | one PR per view; #927 (bug) and #905 are both `RequestLedger.tsx` paging |
| 14d Design tokens | #879 #898 #899 #908 | 4 | CSS token / palette drift |
| 14e Storybook & web dependencies | #928 #945 · #918 #948 #949 #926 #863 | 7 | #928/#945 both break the Storybook build; the rest are npm advisories and toolchain drift |
| 14f CI & repo tooling | #911 #946 #867 · #136 #776 · #860 | 6 | #911/#946 are Actions failures; #136/#776 are one problem (local ruff/format disagreeing with CI); #860 is a one-line import |
| 14g Operator script dedup | #501 #957 #787 | 3 | #957 is the remainder #501 did not cover; #787 lives in the same downloader code |
| 14h Frontend follow-ups | #981 #982 · #987 | 3 | 14b/14c leftovers. #981 and #982 each need a design choice first. #987 is mechanical: move the raw-`fireEvent` test files onto `settledFireEvent` |

### 14-II — `refs build` plus verify on the live DB, in this order

| batch | issues | n | why |
|---|---|---:|---|
| **14h Refs row lifecycle** | #801 #810 #802 (+#746) | 3–4 | #801: verify passes rewrite dedup-key columns. #810: nothing removes rows a rule stopped emitting. Its proposed `--prune` deletes rows whose dedup key no candidate produced, which is exactly what #801's rewritten rows look like, so the two need one design. #802 and #746 are in the same `llm_verify.py`. |
| 14i Scripture-cite rules (13g follow-ups) | #807 #808 #809 #811 #576 (rest) | 5 | each rule correction leaves wrong rows behind; run after 14h so `--prune` exists to remove them |
| 14j Refs rule coverage (was 13j) | #521 #522 #794 | 3 | rule design; #794 is two Gobineau rules that cannot fire |

### 14-III — a re-ingest window per corpus

| batch | issues | n | window |
|---|---|---:|---|
| 14k French OCR (13q-bis + 13r) | #819 #820 #821 · #790 #791 #815 #741 | 7 | one Renan / Gobineau / Boulainvilliers window, shared `ocr_reflow`; likely two PRs |
| 14l Cicero | #730 #732 | 2 | both the Cicero files and Yonge; #732's Renan vol5 share may instead ride 14k |
| 14m Presocratics | #737 (rest) #796 | 2 | Diels parser |
| 14n OCR spacing & long-s | #561 #579 #813 #817 | 4 | text repair in a handful of files; #805's owed re-ingests ride whichever window runs first |
| 14o Lemmatizer | #648 #548 | 2 | one full `lemmatize` run verifies both |

### 14-IV — measurement first, or an owner decision

- **14p Perf / observability (was 13h):** #628 #651 #747 — interleaved
  benchmarks.
- **Owner decisions:** #299 #333 #463 #526, and #695 #698 (era
  boundaries, six floruit dates — was 13i). Since 14j, also #521's
  scripture half: one shared NT rule set across six author names, and
  what it should match.
- **Unpaired:** #785 (Reader keyboard path), #798 (non-unique locators),
  #816 (placeholder translators), #953 and #955. The last two may pair —
  both concern terms-side tables that nothing populates — but that is
  unchecked.

Suggested start: 14a, then 14f. Neither needs a destructive operation or
a paid verify pass.

### 14a outcome (2026-12-18)

All nine issues landed in one PR. Four of them needed an owner decision before
any code: #851's two fixes, #853's product question, #868's colours and #874's
three options. All four took the recommended option: follow the window, keep
line breaks, `--ink-mute` for both the hint words and the placeholder, and no
hint on phones. Phase 1 changed two of the nine:

- **#869 did not reproduce.** #875 removed the `92vw` mode row after the issue
  was filed. A 769–1280px sweep found zero sideways overflow. It closes with a
  guard assertion at 1024×768, and that guard was shown to fail on a
  reintroduced `92vw` row (105px).
- **#864 was measured on the wrong element, twice.** The 37px desktop case is
  gone. The visible ring is no longer the textarea's outline but the card's
  `:focus-within` border, so the first re-measurement (textarea, 6px) was also
  off. Measured on the card, two defects remained. On phones the chat card sat
  6px inside the landing card, because the legacy `≤760px` block in
  `styles.css` outranked `mobile.css`'s 12px gutter (#898's territory; only
  `.composer-wrap` was removed from it). On both widths the card's ring faded
  in over 160ms on frame 0. Neither fix hides a focus indicator.

**The fix for #851 broke a transition test the bug had been protecting.**
Autoscroll had never run, so the landing flight was built and tested against
a page that never scrolled under it. Once it scrolled, frame 0 jumped 108px. The chat
route now tells the shell when the thread may be followed: mounted, and no
flight running in either direction.

One #871 item was left out: vitest coverage of `ChatRoute`'s `shownScope`
returning branch. jsdom cuts the return before it can be observed, so it
needs an injected return env, which is a harness of its own.

| batch | issues | n | why |
|---|---|---:|---|
| 14a-bis Transition test harness | #974 | 1 | `ChatRoute` vitest with an injectable `ReturnEnv`; split out of #871 |

### 14f outcome (2026-12-19)

PR #978. Closes #911, #867, #776 and #860; references #136, which stays open.
#946 was already closed before the round started.

- **#136, what is left:** 37 files are still pinned. Of these, 26 are `src`,
  9 are `perseus` and 2 are `scripts`.
- **This round's tranche:** 7 `src` files were reformatted. Each had ≥80%
  coverage and no open SonarCloud issue.
- **Next tranche:** 10 more `src` files have ≥80% coverage but carry open
  Sonar issues. A reformat could re-attribute those issues as new code. Take
  each file once its issues are dealt with.
- **Correction:** #860's count of four call sites was two. The correction is
  posted on that issue.
- **Findings:** no new issues were filed.

### 14g outcome (2026-12-19)

PR #980 closes #787 and #957 (downloader half). Filed #979: the Gobineau and
Renan cleaners, and `extract_descartes_principes.py`, call helpers that #795
deleted, and crash before writing. #957's cleaner dedup moved there.

**#501 is not in 14g.** The plan grouped it here from its title. Its open half
is the `src/` chunk-emit factory: 33 `_make_chunk_id(` calls in 26 files,
tested by a byte-identical `chunks.jsonl`. It stays at row 22, behind batch 20,
where #561 is still open.

### 14b outcome (2026-12-19)

One PR closes #884, #885, #883, #897 and #880, as #901 tranche 1.

- **New shared modules:**
  - `utils/storage.ts`: every `localStorage` key, with reads and writes that cannot throw.
  - `utils/keys.ts`: `isEditableTarget`, `hasModifier` and `isPlainKey`.
  - `hooks/createDisclosure.ts`.
  - `surfaceOf` and `isDrilldown` in `routing.ts`.
- **Correction:** #880 was mostly done already. #924's `createAsyncState` had replaced every copy it listed. Only RequestLedger's drifted error block was left. The correction is posted on #880.
- **Scoped down:** #897's Select and PopoverCard conversions are now #981, which #897 itself had said could follow.
- **Finding:** #982. The `role="menu"` this round gave FilterMenuChip has no arrow-key pattern.
- **Next:** both #981 and #982 fit 14c's Network and primitives work.

### 14c outcome (2026-12-19)

Four PRs, one per view, closing all twelve issues.

- **Syntax (#984):** #886 and #887. One `closedInventory` holds the relation and POS lists. One `setField` sits behind relabel and retag.
- **Metrics (#985):** #927, #905, #889 and #888.
  - **#927 reproduced:** a test showed the doubled page for the first time. The issue said it had never been seen in a browser.
  - **#905:** `usePaginatedAppend` gained a keyset mode, and the ledger moved onto it.
  - **#889, decided "adaptive everywhere":** one `formatMs`, so 9,800 ms reads 9.80 s in every view.
  - **#888, decided "shared CSS only".**
  - **Correction:** posted on #905. #924 had already removed half of what it measured.
- **Concordance (#986):** #902, #893 and #894.
  - **#902:** one filter table per page drives the chips, the reset and the badge.
  - **#893:** one chip and one search field. Only the surface value is italic now.
  - **#894, decided "shared sheet, keep FAB":** both pages use the shell's `FilterSheet`. The lemma page gains Retry.
- **Network (#988):** #890, #895 and #896.
  - **#890:** ArcDiagram moves onto `useElementSize`.
  - **#895:** `NetPanel`, `FitSvg` and `flipTooltip`. The arc tooltip gains a vertical clamp, and a one-citation leaderboard bar is now full.
  - **#896, decided "delete":** the never-rendered "Show all" button is gone.
- **Finding:** #987. 52 test files use testing-library's raw `fireEvent`, which doesn't flush Solid 2's writes. It surfaced while writing #894's shell test.
- **Next:** #981, #982 and #987 are slotted as 14h.

### 14d outcome (2026-12-19)

One PR closes #879, #898, #899 and #908. Two owner decisions came first: #899
takes "tokens now, primitive split", and #908's popovers use `--r-rule`.

- **#879:** every monospace literal is now `var(--mono)`: 25 in CSS, a
  `var(--mono, …)` fallback in `review.css` that the issue did not list, and
  three in Network SVG TSX. Measured in the browser, SVG `<text>` resolves
  `var(--mono)` to Geist Mono.
- **#898 was worse than filed.** The guess (a collapsed sidebar opens as an
  invisible drawer at ≤760px) reproduced: opacity 0. Two more defects sat
  behind it:
  - Made visible, the drawer still drew the desktop's 56px collapsed rail.
  - Nothing in the open drawer took a tap, and the scrim did not close
    it. Measured at 375px; by the CSS, this holds at every width up to
    768px. Its `body::after` scrim (z 55, root stacking
    context) sat above `.app`, which is a stacking context at z-index 2.
    That has been true since the initial commit.

  The legacy block is gone, `collapsed` is desktop-only, the scrim is
  `.mobile-scrim` inside `.app`, and `MOBILE_MAX` is exported from
  `useMobile`.
- **#899:** added `--z-*` (14 layers, values unchanged), `--ease-*` and
  `--dur-*`, and `--tracking-tight/-label/-wide`.
  `tests/designTokens.test.ts` gates all of them.
- **#908:** TermCard moved onto `--r-paper` / `--r-rule`. ReferenceCard's
  border moved from `--r-paper-deep` to `--r-rule`. Both card stories now
  render inside `.reader`, which they need for the `--r-*` tokens to resolve.

| batch | issues | n | why |
|---|---|---:|---|
| 14d-bis State primitive and drawer a11y | #989 #990 | 2 | #989 is #899's split-out `<SurfaceState>` and needs an owner look first. #990 is the scrim button this PR made the drawer's only scrim. |

### 14e outcome (2026-12-19)

One PR closes #928, #945, #949 and #926. #918 and #948 were already closed.
#863 is held out because it cannot land yet.

- **#928 did not reproduce, and something else had rotted.** Storybook
  builds on main (114 stories). The dependency bumps since the issue was
  filed fixed the build; this was not bisected. But 12 of the 114 stories
  threw on render: every Refs/CorpusBrowser and Refs/CuratorReview story
  lacked a `MobileShellProvider`. The owner chose "gate build + render".
  `tests/storybook/stories.spec.ts` builds Storybook and opens every story.
  It runs as `make test-storybook`, inside `make check` and in the
  `web · e2e` job. Its first draft passed with all 12 broken: the Solid
  renderer catches the error and still marks the story rendered. The gate
  now reads `#error-message` and the console.
- **#945:** the `options` / `initialGlobals` API, and 23 story overrides
  moved to `globals`. Measured in the manager: MobileTopBar's frame went
  from 1100px to 390px, and the spec pins this.
- **#949:** `allowScripts` denies esbuild and fsevents. Both work without
  their scripts under npm 11.21.3, and `tests/allowScripts.test.ts` makes
  every future install script get a decision.
- **#926, corrected on the issue:** deleting the ignore as filed would have
  opened an eslint 10 PR that cannot pass. eslint 10 dropped `@eslint/js`,
  which `eslint.config.js` imports undeclared. Fixed with an explicit
  `@eslint/js` and an `eslint` Dependabot group.
- **#863 stays open.** Upstream fixed it in vite-plugin-solid 2.11.16 only.
  `@solidjs/vite-plugin` 3.0.1, which this repo runs, still carries the
  bug. Without the workaround, the guard test still fails 2 of 2. The
  status is posted on the issue; it waits on a 3.x release.
- **The gate's first CI run failed 15 stories that had rendered fine.**
  Locally, a running `minerva serve` on :8000 answered the stories' `/api`
  fetches through `vite preview`'s proxy. CI has no backend and got 502s.
  The spec now answers every `/api` request with a 503 on every machine.
  It was re-checked against the bug it exists for: with the decorator
  removed, it still catches the 12 render errors.
- **Finding:** #993. 16 of the 114 stories fetch the live API, so what they
  render depends on a local backend.

| batch | issues | n | why |
|---|---|---:|---|
| 14e-bis Hermetic stories | #993 | 1 | stub the landing-stats and refs-sources fetches so stories don't depend on a backend |

### 14h outcome (2026-12-19)

One PR closes #987, #982 and #981. Two owner decisions came first: #981
converts PopoverCard and only Select's outside click, and #982 takes the
group pattern.

- **#987, corrected on the issue:** 51 files, not 52, and 252 raw
  `fireEvent.<event>(` calls, not 114. Switching all 51 onto
  `settledFireEvent` left vitest at 1,915 passed, the same as before the
  switch, so no vacuous negative assertion was hiding a bug. A
  `no-restricted-imports` rule now keeps the raw import out of `tests/`.
  The rule's own "leaves the rest alone" test first passed vacuously: its
  probe path was outside the TS project and parse-failed. The probe now
  asserts there are no fatal messages.
- **#982, corrected on the issue:** `useListKeyboardNav` does not fit a menu.
  It is a window listener that moves no DOM focus. The options are now
  `aria-pressed` buttons in a labelled `role="group"`. The trigger drops
  `aria-haspopup="menu"` and gains `aria-controls`.
- **#981, corrected on the issue: its fix was not enough.** PopoverCard's
  open state belongs to its caller, and Select answers Escape in its own
  keydown. `createDisclosure` gained a caller-owned shape: `open`,
  `onClose`, `ignore`, an optional `trigger`, and `escape: false`. Its
  click-outside is now gated on the suspended subtree, like its Escape.
  PopoverCard moved onto it whole, and Select took only the outside click.
  A Select inside a suspended Reader no longer answers an outside click,
  and one beside it still does; tests pin both. Nothing of #981 is left
  over: Select keeping its own Escape and open state is the decision, not
  a remainder.
- **Fixed in the same PR, found along the way:**
  - `eslint .` crashed on `storybook-static/`, which `make test-storybook`
    builds. So a second `make check` in one checkout failed at lint.
  - The bare `npm test` still ran both e2e files in parallel, which trips
    vite's command lock. #947 had fixed only `test:e2e`.
- **Finding:** #997. `make check` leaves an untracked
  `web/.storybook/storybook.lock`, which Storybook says to commit. It
  needs a decision: commit it, or ignore it.

| batch | issues | n | why |
|---|---|---:|---|
| 14h-bis Storybook lock file | #997 | 1 | commit or ignore it; check whether a committed copy stays byte-stable across runs |

### 14-bis follow-ups outcome (2026-12-19)

One PR closes four of the 14-I batches' `-bis` rows: #997 (14h-bis), #993
(14e-bis), #990 (half of 14d-bis) and #974 (14a-bis). #989 stays at 14d-bis,
waiting on its owner look.

- **#997, CONFIRMED, with both open questions answered from storybook
  11.0.7's writer.** It creates the lock only when missing (`flag: "wx"`), and
  it writes nothing under CI. A second build and a full `make check` left the
  committed copy's hash unchanged. So the lock is committed, as Storybook asks.
- **#993, CONFIRMED exactly (16 of 114).** The fix is neither option the
  issue offered. The story files already stub `fetch` at module load, and
  `Refs.stories.tsx` passed `/sources` through on purpose. Fixtures now answer
  `/sources` and `/landing/stats`. A new render-gate test fails on any `/api`
  request a story makes, so a new story that fetches is caught too.
- **#990, CORRECTED.** The defect reproduced, but the drawer has no Escape,
  which the issue said it had. That is filed as #1000. The scrim went
  `tabindex={-1}` + `aria-hidden`, the issue's own preference. "Close menu"
  is the keyboard way out.
- **#974, CORRECTED.** The environment is happy-dom, not jsdom. The fade path
  never calls `watchInterrupts`, so the issue's injectable-`ReturnEnv` fix
  targeted a cause that was not acting. A direct `ChatRoute` render under
  reduced motion and fake timers covers the branch with no production change.
  Making `shownScope` ignore `returning()` fails the test.
- **Finding:** #999. Unmounting `ChatRoute` mid-return throws
  `REACTIVE_WRITE_IN_OWNED_SCOPE` in `flightMachine.end()`. The throw comes
  before `unstage()`, so `data-lt-return` stays stuck on `<html>`. Dev build
  only; production is unmeasured.

| batch | issues | n | why |
|---|---|---:|---|
| 14d-ter Return-transition teardown | #999 | 1 | `end()` writes the phase signal during disposal, before it unstages. The lift shares the machine, which is unmeasured |
| 14d-quater Drawer Escape | #1000 | 1 | needs to claim the key ahead of `useUnclaimedEscape`'s return-to-landing and the Reader's exit |

### 14d-ter + 14d-quater outcome (2026-12-19)

One PR closes #999 and #1000.

- **#999, CORRECTED on severity, fixed as filed.** The production build of
  `@solidjs/signals` has no owned-scope check (`dist/prod/core/core.js`
  `setSignal`), so the throw and the stranded staging are dev-server and
  test only. The lift fails the same way: unmounting mid-fade throws and
  leaves the `--lt-*` timing variables on `<html>`. Both machines share
  `end()`, so one fix covers both directions. The issue left open whether a
  disposed route still needs the phase to read `idle`. Both controllers live
  inside `ChatRoute` and only it reads them, so it doesn't. `FlightMachine`
  gained `dispose()`: `end()` without the phase write. `ChatRoute`'s
  `onCleanup` calls it. `end()`'s documented order is unchanged.
- **#1000, CONFIRMED in all three places, and its own Hypothesis was half
  wrong.** It said a drawer handler must `preventDefault`. That stops only
  `useUnclaimedEscape` (the chat's return to the landing), which checks
  `defaultPrevented`. `useEscape` does not check it, so the Reader's exit
  would still have fired behind the drawer. Measured before the fix: over a
  chat, Escape returned it to the landing; over the Reader, Escape exited it
  (the drawer only closed because the route changed). The fix is a
  capture-phase `window` listener that claims Escape while the drawer is
  open. It stands down while the delete dialog, the only thing the drawer
  opens, is up.
- **Harness trap, recorded here because it nearly produced a false
  baseline:** App.test's `withHash` restores the old hash after rendering.
  That restore is itself a navigation, so a chat rendered through it leaves
  a tick later with no keypress at all. The #1000 tests set the hash and
  reset it in `afterEach` instead, as `readerEscape.test.tsx` does.

### 14-II refs row lifecycle outcome (2026-12-19)

One PR closes #801, #810 and #802. #746 was left out by owner decision: it
needs a paid measurement first (~60 calls), to see whether `confidence`
predicts a flip.

- **#801, CONFIRMED.** The fix is the one the owner picked from the issue's
  two options. Migration 0042 adds `emitted_reference_type` /
  `emitted_target_chunk_id`, which no verifier writes, and the rules pass
  dedups on them. `scripts/repair_xref_emitted_keys.py` records the emission
  of rows verified before 0042 by re-running their rules, then merges the
  duplicates. The issue's query undercounted those, because it grouped on the
  live type and chunk and left out `embed_only`. On a clone of the live
  index, the repair recorded 20,299 of 20,354 unrecorded emissions and
  deleted 3,143 rows in 1,439 groups. Every deleted row sat at its keeper's
  span. A full `--rescan-all` then inserted 0 rows; before the fix the
  simulation projected 119 duplicates.
- **#810, CORRECTED (108 → 70 rows; 13g's hand delete was partial).**
  `refs build --prune`. Verified rows are rejected with a note rather than
  deleted (owner decision). On the clone it deleted 73 rows and rejected 48.
  Superseded scripture rows went from 70 to 15, and all 15 are now
  `rejected`. A second rescan with `--prune` changed nothing.
- **#802, CORRECTED.** `--max-rows` is not a scope, and `--min-confidence`
  is. The issue's option (b) cannot cover `--rejudge-blind`, which always
  resumes, so the owner chose (a): a checkpoint key per scope.

**Live window, in order:** run `scripts/snapshot-db.sh pre-14ii`, then
`scripts/repair_xref_emitted_keys.py --execute`, then
`refs build --strategy rules --rescan-all --prune`. No verify pass is needed
afterwards: the rescan inserts nothing.

**The live window ran on 2026-12-20,** after PR #1004 merged. The snapshot is
`data/snapshots/20261220T014723Z-pre-14ii-emitted-keys` (68,428 xrefs,
`quick_check` ok). Every count matched the clone exactly. The repair
recorded 15,159 emissions from today's rules and 5,140 as Pass B. It merged
1,439 groups, deleting 3,143 rows, and left 55 unrecorded. The rescan
inserted 0 rows, and `--prune` deleted 73 and rejected 48, leaving 65,212
xrefs. Superseded scripture rows went from 70 to 15, all of them `rejected`.
#801's own query now finds 2 groups (3 rows): already-rejected rows whose
rule no longer fires. `foreign_key_check` is clean. A second `--rescan-all
--prune` changed nothing.

**Finding:** #1005. Pass A's lexical branch rebinds `target_chunk_id` but
writes no `curated_by`, so 116 `rule+embed` rows read as unjudged.

| batch | issues | n | why |
|---|---|---:|---|
| 14-II-bis Pass A verdict attribution | #1005 | 1 | one branch of `embed_verify.py`, plus a backfill that has to tell the lexical promotions apart |

### 14i scripture-cite rules outcome (2026-12-20)

One PR covers 14i. It closes #807, #808, #809 and #576. #811 gets a stopgap
only and stays open.

- **#807, CORRECTED (24 → 29 tokens).** #519's verse canon already refused
  24 of the 29. The 5 it could not refuse are worse: each bound a real verse
  of a different chapter (`Jér., xxxviil. 4` → Jer 13:4). `_parse_cite_num`
  now refuses a Roman token that is not the canonical spelling of its number.
  The repair the issue set aside is #1007.
- **#808, CORRECTED, and the scope grew (owner decision).** The Kings
  numbering was right, but Pascal had no working scripture rule at all.
  Every cite he makes uses a Roman chapter, and his only rule read Arabic
  ones, so he had 0 rows. Pascal now runs `ScriptureCiteRuleFrRomanVulgate`,
  which reads Kings the Vulgate's way and admits his one-letter `R.`. 6 of
  his 8 Kings cites bind. The other 2 carry no verse, and no French rule
  reads a chapter-only cite.
- **#811, CORRECTED, and the scope grew (owner decision: stopgap).** The
  refusals were the visible part. 41 of Renan's 47 emitted Psalm cites fell
  in 10–147, and every live one bound the neighbouring psalm. For example,
  "Ps. XLII, 3" bound Sacy's 42:3, which is Hebrew 43:3. A rule flagged
  `hebrew_psalms` now refuses Psalms 10–147 against Sacy or the Vulgate.
  That covers Renan, and Spinoza, who numbers the same way ("Psal. 33 v.
  6"). The versification map is still owed, so the PR carries `Refs`.
- **#809, CONFIRMED (226 / 190).** `ScriptureCiteRuleSpinoza` reads
  `<Book> cap. N v. M` in three orders: book first, chapter first, verse
  first. The ordinal can sit on either side of the book, written in digits,
  Roman or words. It has its own lexicon, where `Regum` means Kings, because
  Spinoza reads the Hebrew Bible. It replaces both generic Latin rules,
  which also closes #576. **Correction to 13g:** the Roman rule that 13g
  registered for Spinoza read `v.` (versus) as chapter 5. All 4 of its rows
  were wrong (`Cap. 14 Gen. v. 18-20` → Gen 5:18).

**Measured.** Every scripture candidate over the whole index, old rules
against new: 70 removed (Renan 45, Spinoza 25), 335 added (Spinoza 238,
Pascal 97). No other author moved. On a `.backup` clone of the live index
(65,212 xrefs), `refs build --strategy rules --prune` ran per author:

| author | rule rows before | after | bound | pruned |
|---|---:|---:|---:|---:|
| Renan → Sacy | 1,741 | 1,696 | 1,683 | 45 deleted |
| Pascal → Sacy | 0 | 97 | 96 | 0 |
| Spinoza → Vulgate | 23 | 237 | 206 | 23 deleted |

All the pruned rows were unverified `auto`, so `--prune` deleted them and
rejected none. A second `--rescan-all --prune` changed nothing.

**Live window, ran 2026-12-20 after #1010 merged.** `scripts/snapshot-db.sh
pre-14i` (snapshot `20261221T013834Z-pre-14i`, quick_check ok, 65,212 xrefs).
Then `refs build --strategy rules --prune --source-author` ran for Renan,
Pascal and Spinoza. The result matched the clone row for row: Renan pruned
45, Pascal inserted 97, Spinoza inserted 237 and pruned 23. Total xrefs went
65,212 → 65,478.

**Correction to the step this paragraph used to name.** It said to run
`embed-verify` and a paid `llm-verify` over "the 334 new rows". Neither
applies, so no paid call was made:

- `embed-verify` Pass A examined 0 rows for both authors. It checks only rows
  with a quoted phrase, and scripture cites carry none.
- 299 of the new rows are `rule_strong` (Pascal 97, Spinoza 202). llm-verify
  skips that tier by default, and none of the 3,052 existing `rule_strong`
  scripture rows has been verified either.
- That leaves 35 Spinoza `rule_weak` rows, and 31 of them have no bound target
  for the judge to read. A run scoped to Spinoza would also select its 1,253
  `embed_only` allusion rows, and no flag excludes them. That gap is #1011.

Had the step been followed as written, it would have paid to judge the
allusion backlog, which is deliberately left unverified, and would still not
have reached 299 of the 334 rows.

**Findings:** #1007 (repair the OCR `l`-for-`i` chapters), #1008 (`I Regum`
is 1 Kings but `I Reg` is 1 Samuel in `_LEXICON`; 0 live rows), #1009
(Spinoza's chapter-first cites with no verse, about 4).

| batch | issues | n | why |
|---|---|---:|---|
| 14i-bis Scripture-cite follow-ups | #1007 #1008 #1009 #811 (map) #1011 | 5 | each is a small rule edit plus a `--prune` window on one or two authors; #811's map needs a sourced Hebrew↔Vulgate table first; #1011 is a verify-selection flag, no window |

### 14j refs rule coverage outcome (2026-12-20)

#522 and #794 close. #521 is cited but stays open: its scripture half went
to the owner, who deferred it to the owner-decision list. Only the
presocratic half landed, and that half needed a correction first.

**#522, CONFIRMED.** Hobbes is named 0 times in Descartes's 3,312 chunks.
His presence is structural. `ChunkInfo` now carries `speaker` (on
`chunks_full` since migration 0003). A new `RepliesToObjectorRule` emits
`disputes` → Hobbes for the 31 unvoiced chunks of `Obj. III`, which are
Descartes's replies. The 51 `speaker='Hobbes'` chunks get nothing, and
neither do `Obj. VI`'s five untagged chunks, which relay unnamed
correspondents' questions.

**#794, CONFIRMED.** Both Gobineau rules are deleted. A search for a
periphrasis to key on instead found nothing: "comte de B" 0, "philosophe
allemand" 0, and the one "ancien gouvernement" is the monarchy, not the
book.

**#521, CONFIRMED, with a correction to its presocratic claim.** The issue
says the nine fragment sets' "citing behaviour is nil". It is not.
Heraclitus (B 40, 42, 56, 57, 105, 129) and Xenophanes (B 10–13) name
Homer, Hesiod, Pythagoras, Xenophanes and Hecataeus in the fragments
themselves. Empty modules for all nine would have certified the two
canonical cases of naming one's predecessors as citation-free. The other
seven name no one: every hit there is Diels's apparatus. So the seven got
empty modules, and Heraclitus and Xenophanes got mention rules that match
Greek script on `grc` and German on `deu`, so that the Latin-script
apparatus cannot match.

**Correction in passing.** The shared `_figures.HOMER_GRC` lacked
`Ὅμηρός`, the nominative with an enclitic's accent. That form occurs 3
times in Aristotle and 5 in Plato, all real Homer citations (EN 1136b,
*Republic* 363a, *Ion* 531a). The inflection gate caught it as soon as
Xenophanes needed the form.

**Measured.** Every candidate over the whole index, main against the
branch: 0 removed, 66 added. Descartes → Hobbes 31, Heraclitus 18,
Xenophanes 9, Plato 5, Aristotle 3. No other author moved. Every added hit
was read in context.

**Live window, ran 2026-12-21 after #1016 merged.** The snapshot
`20261221T155103Z-pre-14j` passed quick_check and holds 65,478 xrefs. `refs
build --strategy rules --source-author` then inserted Descartes 31,
Heraclitus 18, Xenophanes 9, Plato 5 and Aristotle 3. Aeschylus, Euripides
and Sophocles rescanned because `HOMER_GRC` is in their fingerprint, and
added 0. Total xrefs went 65,478 → 65,544, which is the +66 measured before
merge.

`llm-verify --source-author {Heraclitus,Xenophanes} --include-short-chunks`
examined 27 rows and promoted 27, in 3 calls with no errors. The short-chunk
flag was deliberate. Four fragments are under the 80-character floor ("Homer
war älter als Hesiod."), and a fragment is short by nature, not a section
banner. A scoped run selected exactly the new rows and nothing older.

**Not verified: the 8 new Plato and Aristotle → Homer rows.** A run scoped
to `--target-author Homer` would also select 333 older unverified Homer rows
from those two authors (Plato 318, Aristotle 23, against 5 and 3 new). No
flag isolates the new ones (#1011). All 8 were read in context before
merge, and all are real Homer citations. The 31 Descartes rows are
structural `rule_strong` and are not verified by design.

**Findings:** #1013 (spacing breathing marks before Greek capitals: 239
Septuagint and 91 Diels chunks), #1014 (Diels `grc` chunks carry the
German apparatus inline, 168 of 551, and Latin-garbled names), #1015 (81
of 390 rules emit 0 candidates corpus-wide, and no gate notices).

| batch | issues | n | why |
|---|---|---:|---|
| 14m Presocratics (extended) | #737 (rest) #796 #1014 | 3 | #1014 is the same Diels parser and OCR |
| 14q Greek normalisation | #1013 | 1 | an ingest-time map plus a re-ingest window for each of the Septuagint and Diels |
| 14j-bis Rules that never fire | #1015 | 1 | triage the 81 first, then a baseline-pinned gate or a report |

### 14i + 14j verify pass (2026-12-21)

Both windows left 373 rows unverified, because no llm-verify scope could
reach them without sweeping in older rows (#1011): Spinoza's 1,253
`embed_only` allusion rows, and Plato and Aristotle's 333 older Homer rows.
PR #1018 added `--after-id`. With the owner's go, `scripts/snapshot-db.sh
pre-verify-14ij` ran first, then:

```
refs build --strategy llm-verify --after-id 86089 --include-strong --include-short-chunks --max-llm-calls 50
```

`86089` is the pre-14i snapshot's `max(id)`. The selection was exactly 373
(330 `rule_strong`, 43 `rule_weak`). Result: 373 examined, 372 promoted, 1
rejected, 38 calls, 0 errors. Every row the two windows inserted is now
judged.

**The one rejection was right, and it exposed a 14i rule gap (#1019).**
Spinoza can put the ordinal before `Epist.`/`ad` (`in 2. Epist. ad Corinth.
cap. 3. v. 3`). The rule missed it and resolved the bare `Corinth.` to 1
Corinthians. The same gap bound `2 Epist. Petr. cap. 2 v. 15-16` (Balaam,
next to Jude 11) to 1 Pet 2:15, and **the judge promoted that one**. The fix
is a rule edit plus a `--prune` window, which also corrects the wrong
promotion.

| batch | issues | n | why |
|---|---|---:|---|
| 14i-bis Scripture-cite follow-ups (extended) | #1007 #1008 #1009 #811 (map) #1019 | 5 | #1019 joins #1009 as the second Spinoza shape gap; #1011 is partly addressed by #1018's `--after-id` and stays open for tier selection |

### #1019 Spinoza epistle ordinal (2026-12-21, PR #1021)

**Fix.** The book-first Spinoza pattern takes an ordinal before `Epist.`/`ad`
(`2 Epist. Petr.`, `in 2. Epist. ad Corinth.`). The issue's second
proposal was moot: `Corinth` and `Petr` were already ambiguous-bare, and
that set emits a cite at 0.65 rather than refusing it. The correction is
on #1019. The whole-index candidate diff changed exactly three Spinoza
cites and nothing else.

**Live window.** Snapshot `20261221T170259Z-pre-1019` (65,544 xrefs, max id
86489), then `refs build --strategy rules --prune --source-author
Spinoza`: 3 new rows, 2 verified rows rejected with a note. Total
65,544 → 65,547. Then `llm-verify --after-id 86489 --include-strong
--include-short-chunks`: 3 of 3 promoted, in 1 call. The wrong 1 Pet 2:15
row (86293), which the 14i/14j pass had promoted, is now rejected, and
2 Pet 2:15 (86491) is verified.

**Correction to PR #1021's body.** It predicted that 86376 (`1 ad
Corinth. cap. 7 v. 40`) "stays" because its target is unchanged. It did
not. A row's prune site includes its matched form, and the form widened,
so the verified row was rejected and re-inserted unverified (86492) and
needed a paid call to restore. That is filed as #1022. Any span-widening
rule fix will do the same to every verified row it touches.

| batch | issues | n | why |
|---|---|---:|---|
| 14-II-ter Prune keeps verdicts | #1022 | 1 | `--prune` re-keying by form discards verdicts; a design choice (re-key in place, or carry the verdict) before the next Latin-wide rule change |


### 14-II-ter prune keeps verdicts (2026-12-21)

#1022 closes. The owner chose its shape 1, re-key in place. Before
`--prune` rejects a row, `rekey_chunk` moves it onto the candidate that now
reads it, so the row keeps its id and its verdict. That happens only when
both carry the same target, locator, quoted phrase and emitted type and
chunk, the spans overlap, and each is the other's only such partner.
Anything less certain is still pruned and inserted. It runs under
`--refresh-only --prune` too, which would otherwise have rejected the
verdict and inserted nothing to replace it.

**Correction to the issue's cause.** #1022 put the cause in `_Site`
(`refs/emitted_key.py`). That site is consulted only for rows with no
recorded emission, and 86376 had one. The actual path: `upsert_candidate`'s
dedup key includes the form, so the widened candidate missed the row and
inserted a new one. `prune_chunk` then rejected the old row because it was
not in `still_emitted`. Fixing `_Site` would have changed nothing for
86376.

**Measured.** The #1019 window replayed on two APFS clones of
`20261221T170259Z-pre-1019`, `refs build --strategy rules --prune
--source-author Spinoza`. `main` gave 3 new rows and 2 rejected, the same
as the live window. The branch gave 2 new rows, 1 rejected and 1
re-keyed. Diffing every `cross_references` row between the two clones
found exactly two differences: 86376 stays `auto` and `rule+embed+llm` at
0.93 with its judge's note, on the new form `1 ad Corinth. cap. 7 v. 40`,
and the unverified 86492 is never created. 86293 → 86491 (`Petr.` re-read
as 2 Peter) is a target change and is rejected and inserted the same way
on both. A second branch run: 0 new, 0 rejected, 0 re-keyed.

**Not repaired:** the live DB's 86376 still reads `rejected` beside the
verified 86492, because the window already ran. It is one row, and both
rows are correct about the citation.

**Finding:** #1025. The re-key runs only under `--prune`, so a plain
`refs build` after a span-changing rule fix still adds a second row beside
the old one. Whether a plain build should rewrite a verified row's form is
a policy call.

| batch | issues | n | why |
|---|---|---:|---|
| 14-II-quater Re-key outside prune | #1025 | 1 | an owner decision first; the mechanism is `rekey_chunk` from #1024 |

### 14i-bis scripture-cite follow-ups (2026-12-21)

#1007, #1008 and #1009 close. The owner split #811's map into its own PR,
next, because it needs a per-author verse-numbering measurement first. #1019
had already landed as PR #1021.

**#1007, CORRECTED (shape count).** The `l`-for-`i` repair
(`_repair_roman`) runs only on a token `_parse_cite_num` refuses, and the
result must be a canonical numeral. Repaired cites are emitted as
`rule_weak`, so llm-verify judges each one. The issue counted Hobbes's
`xxl` as "not that shape". It is, and `Matth. xxl. 2` is Matt 21:2, whose
text follows it in the chunk. Of 30 refused tokens, 28 repair and 27 pass
the canon. The 28th, `Deut., xxvill, 69`, is Hebrew numbering, #811's
class. 11 of the 27 were read in context, and all match.

**#1008, CONFIRMED.** `Regum` now numbers as `Reg` does: I–II Regum are
Samuel. There were 0 live rows, so it was latent. Spinoza's own table
still overrides it with Kings.

**#1009, CORRECTED (count).** 7 real cites, not about 4, plus the
Maimonides false hit. `cap. 7 Samuël. 2` needs the ordinal after the
book, and `lib. I. cap. 8. Paralip.` needs it before `cap.`. The guard is
a negative lookahead on `lege`, because a punctuation guard would also
have dropped `cap. 38 Genesis historicus`. **Fixed in passing:** a fourth
Spinoza order, `cap. N v. M Book`, had 6 missed cites. 5 now bind. The
6th, `cap. 29 v. 28 Jobi`, is refused by the canon: Job 29 has 25 verses,
and the sentence is Job 28:28.

**Measured.** Every scripture candidate over the whole index, main against
the branch: 0 removed, 39 added (Renan 26, Spinoza 12, Hobbes 1). That is
exactly the phase-1 prediction.

**Live window owed after merge:** snapshot, then `refs build --strategy
rules --prune` for Renan, Spinoza and Hobbes, then `llm-verify --after-id
<snapshot max id> --include-strong --include-short-chunks` on the 39 new
rows.

**Live window, ran 2026-12-21 after #1026 merged.** The snapshot
`20261221T202101Z-pre-14i-bis` passed quick_check, holding 65,547 xrefs with
max id 86492. `refs build --strategy rules --prune --rescan-all` for Renan,
Spinoza and Hobbes inserted 26, 12 and 1 rows, pruning and re-keying none.
Total xrefs went 65,547 → 65,586, which is the +39 measured before merge.
`llm-verify --after-id 86492 --include-strong --include-short-chunks`
examined exactly those 39 (34 `rule_weak`, 5 `rule_strong`) and promoted
39, in 4 calls with no errors. Compared row by row against the snapshot,
none of the 65,547 older rows changed.

**Finding, from measuring #811's map:** #1027. Sacy's section numbers are
not Vulgate verses. Its Psalms are half-verse segments, numbered in
sequence (Vulgate Ps 26 has 14 verses, Sacy 20). Its Ezekiel is a chapter
behind from chapter 6. It lacks the deuterocanon, 137 chapters, despite
`sacy.py`'s docstring. 158 of 1,196 shared chapters differ, and 93 live
xrefs bind into them. Renan and Spinoza both number the Psalms as the
Hebrew Bible does, with the title counted as verse 1 (10 of 10 decidable
cites; on #811). So #811's map can target the Vulgate now, and its Sacy
half waits on #1027.

| batch | issues | n | why |
|---|---|---:|---|
| 14i-ter Psalms versification map, Vulgate half | #811 | 1 | MT → Vulgate is arithmetic over the corpus's own Bibles; Spinoza's rule can use it at once |
| 14r Sacy numbering | #1027 | 1 | re-number at ingest (re-mints Sacy chunk ids, so a refs rebuild) or an alignment table; blocks #811's French half |

### 14i-ter Psalms chapter map (2026-12-21)

#811 is cited but stays open (`Refs`). Its chapter half landed; the verse
half is now #1029. The owner chose chapter-level once the verse map proved
underivable from the corpus.

**Correction (mine, on #811):** I had posted that MT → Vulgate "is
arithmetic". The chapter map is, but the verse map is not. The arithmetic
verse shift disagrees with the best cross-lingual embedding alignment in 16
of 144 psalms (Ps 2: the Vulgate splits KJV 2:12 into 2:12–13). Embeddings
can't validate it per verse either, because Ps 1, certainly the identity,
scores 3 of 6.

**Fix.** A rule with `hebrew_psalms` set no longer refuses Psalms 10–147
against Sacy or the Vulgate. `_greek_psalm` renumbers the chapter: 10 → 9,
114–115 → 113, 116:1–9 → 114 and 116:10–19 → 115, 147:1–11 → 146 and
147:12–20 → 147, the rest one behind. The cite is emitted chapter-only and
unbound, at 0.75, as `rule_weak`. The Hebrew (h, v) is first checked
against Luther 1912's numbering. A split psalm cited without a verse is
refused. `sacy.py`'s false numbering claim (#1027) is corrected in its
docstring.

**Measured.** Whole-index candidates, main against the branch: 0 removed,
60 added (Renan 49, Spinoza 11). All 60 are chapter-only, on the Greek
psalm.

**Live window, run 2026-12-22.** Snapshot
`20261222T000621Z-pre-14i-ter`: quick_check ok, 65,586 xrefs, max id 86531.
`refs build --strategy rules --prune --rescan-all` added Renan → Sacy 49
and Spinoza → Vulgate 11, pruned 0, and a re-run was idempotent (0 new).
`llm-verify --after-id 86531` promoted 60/60 in 6 calls. 65,646 xrefs
after, and 0 older rows changed on any column against the snapshot.

The window's first pass ran from the worktree without `--db` and scanned
0 chunks: the CLI defaults to `data/index.sqlite` relative to the working
directory, and the worktree holds an empty gitignored one.
`MINERVA_DATA_DIR` does not change that default. Pass `--db` explicitly.
Filed as #1032.

| batch | issues | n | why |
|---|---|---:|---|
| 14s refs build wrong-DB guard | #1032 | 1 | a silent 0-chunk run exits 0 |

| batch | issues | n | why |
|---|---|---:|---|
| 14i-quater Psalms verse map | #1029 | 1 | needs a published versification source; Renan's half also needs #1027 |

### 14s refs build and verify scoping (2026-12-22)

#1032, #1011 and #1005 close: three small gaps in the same CLI, with no
live window and no paid pass owed. #1025 (an owner decision) and #1015 (81
rules to triage first) were left out.

**#1032, CORRECTED.** `refs build` exits 2, under every strategy, when the
index is missing, holds no chunks, or holds none for `--source-author`. The
issue proposed failing on a scanned count of 0 under `--rescan-all`, but an
author with no rule module scans 0 by design, so the guard asks the DB for
chunks instead. The default path also follows the checkout the package runs
from, not the working directory. Whether it should honour
`MINERVA_DATA_DIR` is now #1034.

**#1011, CONFIRMED.** `--source-method` (repeatable) scopes llm-verify to
the named tiers, with its own `--resume` checkpoint. Naming `rule_strong`
includes it without `--include-strong`. Making `embed_only` opt-in was the
other option; it would have changed what existing runs select. Selection on
the live index, read-only, short chunks included: Spinoza 1,253
`embed_only` by default, 3 rows under the two rule tiers; Aquinas 34,225
against 2,765.

**#1005, CORRECTED (no backfill).** Pass A's lexical branch now records
`curated_by='embed'` and `curated_at`. The live index has 0 `rule+embed`
rows where the issue counted 116, so there is nothing to backfill.

| batch | issues | n | why |
|---|---|---:|---|
| 14s-bis CLI data-path defaults | #1034 | 1 | an owner decision: honouring the variable also redirects `index --reset`, which unlinks its target |

### 14t LLM replies: whole or an error, and by which model (2026-12-22)

#1036 and #1037 close. Both were filed while moving the default model to
Sonnet 5.6 and had no row. No live window and no paid pass is owed.

**#1036, CORRECTED (scope grew, owner agreed).** The issue named Anthropic
streaming. All three backends dropped the end-of-reply reason and
mid-stream error frames, and `complete()` returned a cut-off reply as
whole. A length limit now raises `LLMTruncatedError`; a refusal, a content
filter or an error frame raises `LLMError`. The owner chose to fail a
cut-off chat turn, as a dropped connection already does, over saving it
with a marker. `_persist_assistant_turn` needed no change: the stream
handler already rolls back on `LLMError`.

Raising a plain `LLMError` would have broken llm-verify, which re-sends
the same batch on a backend error and halves it only on a reply that won't
parse (#270, #272). It halves on `LLMTruncatedError`.

**#1037, CONFIRMED.** The translation and concept caches record
`backend.model`. Migration 0043 adds `cross_references.judge_model`, which
llm-verify writes; it reaches the live index the next time that is opened.
Nothing is backfilled: 90 translations and 42 concept expansions stay
`anthropic`, and the 18,704 judged rows stay NULL. A cached translation is
still served after the model changes (owner decision).

### 14u operator tooling: data dir, broken cleaners, off-site record (2026-12-22)

#1034, #979 and #969 close. Each needed an owner decision; no live window and
no paid pass is owed. #1025 and #1015 were left out, as in 14s.

**#1034, CORRECTED (more paths than the six).** Owner's choice: the CLI
honours `MINERVA_DATA_DIR`. `paths.DATA_DIR` holds the rule, and an empty
value counts as unset, as in `snapshot-db.sh`. Besides the six defaults, it
now drives `ingest.DEFAULT_OUTPUT` and nine operator scripts that built the
index path themselves. `build_biblical_alignment.py` had the exact hazard: it
called `snapshot-db.sh` and then wrote to the checkout's index. The
`--help` strings used `relative_to(REPO_ROOT)`, which raises for a path
outside the checkout, so changing the six constants alone would have broken
every command. The source texts the ingest registry reads do not move.

**#979, CONFIRMED.** Owner's choice: the Gobineau and Renan cleaners are
deleted. A repaired version would still drop 517 Gobineau and 676 Renan
tokens that are an intact word plus a stray `^` (`temps^`), and
`ocr_reflow.strip_carets` already removes only the caret at ingest. The
Descartes extractor is repaired. On the real Adam-Tannery OCR, the pre-#795
helpers rebuild the live file byte for byte. The repaired one gives the same
file plus the 12 text lines the column-edge filter had dropped, none of them
debris. `data/` was not touched; those lines arrive with #813's window (14n).

**#969, CONFIRMED.** Owner's choice: a marker. When the staleness listing
finds a complete copy, `snapshot-db.sh` writes the remote's name to
`data/snapshots/.offsite-remote`, and later runs without the variable warn.
The live checkout gets the file on its next real snapshot.

**Correction on #813:** its hypothesis says no long-s pass ever ran on
`principes_pars2to4.txt`. One did. It skips word-initial `f` by design, which
is why `fe`, `fon` and `fur` survive.

### 14v small residue: script registry, App.test's hash, surnames (2026-12-22)

#900, #1003 and #816 close. None needed an owner decision, a live window or a
paid pass. #548 was read for this round and left in 14o: scoping the
aggregate is a redesign that has to be compared with a full rebuild on a
clone of the index.

**#900, CONFIRMED.** `utils/scripts.ts` is the one list of scripts, looked up
by language code (Reader) or by script (Concordance, type-to-filter).
Hebrew and Arabic lemmas get the romanization tooltip Greek had: 83,587 `heb`
and 18,802 `ara` corpus-scope rows in the live `lemma_counts`, against
109,103 `grc`. `tokenizeWords` moved to `utils/words.ts`; `tokenizeGreek` is
deleted. The Concordance also romanized a phrase as one word, losing the `rh`
of `περὶ ῥητορικῆς`; it now goes word by word, as type-to-filter did.

**#1003, CONFIRMED, cause established.** happy-dom answers `replaceState`
with a `hashchange` a tick later. Browsers do not. The router re-reads the
URL on `hashchange`, so restoring the old hash after the render navigated the
app away. App.test mounts through `renderAt`, which leaves the hash set until
`afterEach`. The other 35 `withHash` calls only parse a route and stay.

**#816, CORRECTED.** Dropping parenthesised text is not only noise removal.
Three works gain a surname that the note was hiding: Smart (Phaedrus),
Clerselier (Descartes, *Objections*) and Miller (Hegel, *Mind*). None of the
three reaches the title-page check: their real sources were parsed and it was
called 0 times. For every other work the set of names a label can match is
unchanged, so no `chunk_id` moves.

### 14o (half) scoped lemma aggregate (2026-12-22)

#548 closes; #648 stays in 14o. No paid pass is owed. Migration 0044 reaches
the live index the next time it is opened, and the first `terms lemmatize`
after that still rebuilds in full, because nothing is recorded yet.

**#548, CORRECTED.** The cost is as filed: 163.7s and 159.3s for a full
rebuild. Two parts of the proposal changed:

- **Scope comes from the index, not from the pass.** Rebuilding only what the
  pass processed would have kept the counts of a work that
  `index --incremental` deleted or renamed; the full rebuild used to clear
  them as a side effect. `lemma_counts_sources` records each work's chunks,
  tokens and latest lemmatize time, and a work that no longer matches is
  rebuilt.
- **`--corpora` cannot filter on `chunks_full.corpus` by slug.** That column
  is `LOWER(author)`. Seven corpora (`hebrew_mt`, `kjv`, `luther_1545`,
  `luther_1912`, `marcus_aurelius`, `new_testament`, `presocratic`) would have
  matched nothing and exited 0. It resolves through `corpus_authors`.

An unchanged pass now checks the table as well, so an interrupted pass is
caught up by the next one.

**Measured on a clone of the live index.** Four edits, refreshed one after
another, then compared with a full rebuild: 4,185,044 rows in both, 0
differing in either direction.

| change | rows rewritten | time |
|---|---:|---:|
| none | 0 | 0.8–5.7s |
| Hegel, *Phenomenology* (Inwood), 572 chunks | 31,841 | 3.2s |
| Vulgate, *Genesis* (a title 7 authors share), 1,530 chunks | 52,674 | 13.3s |
| Aquinas, *Summa Theologiae*, 23,325 chunks | 51,569 | 7.0s |
| Euripides, *Electra*, deleted | 15,723 | 4.1s |
| full rebuild | 4,185,044 | 159.3s |

### 14w Silent refs rules and the plain-build re-key (2026-12-22)

#1015 and #1025 close, both on an owner decision taken this session.

**#1015, CORRECTED.** 81 of 390 rules matched nothing, as filed. 40 mention
rules are deleted because their text never names the target under any spelling
swept, and 24 `scripture_cite` rules because they were for a language the
author's text is not in. 326 rules remain. 16 may stay silent, each listed
with its reason in `silent_rules` (manifest.yaml), and `make check-authors`
fails on any other. No rule that ever fired was removed, and every other
count is unchanged. Two of the 81 were not what the issue said:

- `aquinas_boethius` was a real miss. The corpus spells the name "Boetius":
  150 mentions in 144 chunks.
- The two Greek Thales rules were not blocked by OCR. Neither Greek text names
  him; the abbreviation in Heraclitus B 38 is Heraclitus's own name.

**#1025, CONFIRMED.** Every rules build now re-keys a row a rule fix only
re-read, not only `--prune`.

**Owed, in the next live window:** `refs build --strategy rules` adds the 150
Boethius rows. They are `rule_weak`, so the usual verification follows.

**Finding:** #1044. The French scripture rules miss "Corinthiens, chap. VIII,
vers. 2": 5 citations in Descartes, 1 in Renan. Not in any batch yet.

### 14x French book names, chapter words, a dead table (2026-12-23)

#1044, #1046 and #953 close. #1042 was read for this round and stays open:
orjson 3.13.0 is still the latest release and all four alerts still have no
fix.

**#1044, CORRECTED (count and cause).** It counted 6 citations because its
search missed `ch.`, the form Renan writes. The count is 95. The `chap.` token
was also only half the cause: `Sagesse`, `Romains`, `Corinthiens` and
`Ecclésiaste` were not in the French table, so the proposed fix alone would
have read 1 of the 6. `ScriptureCiteRuleFrRoman` now reads "Juges, ch. xi, 13"
and "Néhémie (ch. vii)", the second as `rule_weak`, and Descartes uses that
rule. "la première aux Corinthiens" gives the epistle its number.

**#1046, found here; the owner widened the batch to include it.** The French
table held abbreviations only, so `Exode, xxi, 3` and `I Macch., ix, 23` named
no book. Its letter class also lacked `ï` and `ë`, so `Isaïe` and `Joël` could
never match.

- `Esdras` is treated as a numbered book. Renan cites III and IV Esdras, which
  are apocryphal, beside Ezra; those are refused and the bare name is weak.
- "Pseudo-Abdias" and "Ascension d'Isaïe" are refused.

**Measured.** Every candidate over all 26,157 French chunks outside Sacy, main
against the branch: 0 removed, 710 added (Renan 682, Pascal 21, Descartes 5,
Gobineau 2). All 710 were read, and four were judged wrong, each from OCR:
`II Macch., l, 10` (chapter i), `Tobie, xii, 45` (verse 15), and two mangled
III/IV Esdras, which are weak. The first two are `rule_strong`, and the canon
cannot refuse them because Sacy's text here lacks those books (#1027).
**That count was too low**: the window below rejected 22 more. The reading
looked at the matched text and not at what followed it.

**#953, CONFIRMED.** Owner's choice: drop it. Migration 0045 drops
`occurrence_renderings`, and its writer, restore and sweep code go with it. The
live table held 0 rows.

**Live window, run 2026-12-23** after snapshot
`20261223T140803Z-pre-14x-french-names`. `refs build --strategy rules` added
855 rows: the 710 French ones and 145 Boethius (150 mentions were expected;
the difference was not looked into). llm-verify judged all 855 in 89 calls
with no errors: 830 kept, 25 rejected. None of the 65,646 older rows changed.
`Tobie, xii, 45` was kept although the judge's own note says that verse does
not exist.

### 14y Verse numbers OCR cut short (2026-12-23)

Closes #1049, which came from reading 14x's 25 rejections. #796 was checked
for this round and reproduces as filed; it, #817, #819 and #820 are left for
the next parser round, since each needs a re-ingest.

**#1049.** The verse group took the leading digits and never looked at what
followed, so `XXV, 4G` (25:46) was stored as 25:4 and `xvi. 1 3` (16:13) as
16:1. The shorter verse exists, so the canon passed it.

- A verse that runs into a letter is dropped and the cite kept at chapter
  level, `rule_weak`. `i` stands for both 1 and 4 in these scans, so the digit
  cannot be read back. `16f`, `16ff`, `3a` and a glued `et suiv.` still count
  as whole.
- A single digit followed by a space and one more digit is joined when the
  canon has that verse, `rule_weak`. "Philippians 2: 6 7" stays 2:6.

**Measured.** Every candidate over all 345,357 non-Bible chunks, main against
the branch: 53 of 33,274 changed and all 53 were read. 36 drop to the chapter,
17 regain their verse (Renan 41, Hobbes 10, Hegel 2). Nothing else moved.

**The issue's first count was wrong.** It gave 4,014 live verse rows because
its query named the King James `KJV`; the author is `King James Bible`. The
total is 4,896, and the omission hid Hegel's two rows.

**Found here:** #1050, Renan's Hebrew verse numbering outside the Psalms. It
belongs with #1029 and #1027; no batch covers it yet.

**Live window, run 2026-12-23** after snapshot
`20261223T143234Z-pre-14y-broken-verses`, and rehearsed on a copy first with
the same result. `refs build --strategy rules --prune` deleted 46 rows,
rejected 1 verified row and added 51. llm-verify judged the 51 in 6 calls: 50
kept, 1 rejected. No other row changed.

- **The rejected one was our error.** Hobbes's `Gen. xxvi. 3 4` is verses 3-4,
  not 26:34. The old row was right and the prune removed it, so 52 verses were
  wrong, not 53. A space alone cannot tell the two readings apart.
- **Two corrected rows were not added** (1 Maccabees). The duplicate check has
  no locator in its key: #1052.

### 14z Parser residue: notes, page heads, Book I, Anaxagoras B 20 (2026-12-23)

#796, #817, #819 and #820 close. All four change text or labels, so ids churn
and the fixes reach the index only through a re-ingest.

**#796, CORRECTED (extent and fix).** `book` had not only B 20's opening words
but 2,001 characters, about two thirds of the fragment: the citation ran to the
first pair of Greek tokens, a name deep in the German. The opening words
themselves (`Und alle Menschen`) were in no chunk at all, because the router
drops a text-column line that is neither Greek nor Latin. The proposed fix
applied only to a line with no Greek, and B 20 has some. The text now starts
after the bracket that ends the reference. Melissos B 12 and Anaxagoras B 23
have the same shape and are fixed with it. Both latent items are fixed too.

**#817, CORRECTED (count).** 6 labels in 4 files are blanked in a real parse
(*Leviathan*, *Academica*, *De Re Publica*, *Tusculans*), not up to 18 in 7.
*De Re Publica* and *Tusculans* Book I now read `Book I, XII` like Book II.

**#819, CORRECTED (effect).** The page heads were not only glued into text:
six had been taken as section titles and labelled the 212 chunks after them.
A title that is also a real heading (`folio_titles`) is now a page head only
with a folio after it, so the real `INTRODUCTION` stays. 67 lines dropped, all
read.

**#820, CONFIRMED, and its own example needed more.** `i. .Marc, vi, 3.` has a
mangled marker, which the issue's count left out. A marker inside an open note
now opens the next one if the line above ended a sentence and what follows is
not a bare number (`XII, / 84.`, `t. / 1. 1, p. 125`). 190 splits (185 Renan, 5
Gobineau), all read; 39 markers stay joined, of which about nine are probably
real notes.

**Measured**, every corpus these parsers read, main against the branch:

| corpus | chunks | ids that change |
|---|---|---|
| Renan | 11,985 → 12,160 | 4,356 |
| Cicero (English) | 6,816 | 452 |
| Gobineau | 4,179 → 4,184 | 246 |
| Presocratics | 978 | 4 |
| Hobbes (English) | 3,568 | 1 |

No text is lost outside the 67 page heads and the stray `or`. All other corpora
are identical.

**Live window, rehearsed on a copy and then run 2026-12-23.** Snapshot
`20261223T161011Z-pre-14z-parser-round`, quick_check ok. 412,603 → 412,783
chunks; 66,506 → 66,503 xrefs. No other older row changed.

- `index --incremental` deleted 1,345 rows with their chunks. `refs build
  --strategy rules --prune` found 1,341 of them again. The four lost are two
  wrong verses the merged notes had made and two rows already rejected.
- 438 of the deleted rows had an llm verdict. The script in #1054 copied 402 to
  the rebuilt row, on byte-identical text. Of the other 36, 33 came back on
  changed text and were judged again, and 3 were not found again. The script
  also moved 2 verdicts, not among the 438, with notes that are now chunks of
  their own. Without it, 11 rejected citations came back live.
- llm-verify judged 43 rows in 5 calls: 36 kept, 7 rejected. They were the 33
  above (20 `rule_weak`, 13 `rule_strong`) and 10 `rule_weak` rows with no
  earlier verdict.
  The other 897 new `rule_strong` rows are unjudged, the default for that tier.
- No citation targets a chunk of the five corpora, so the new Cicero locators
  broke none.
- `audit_invariants.py` reports the same violations as before the window.

Traps: `cross_references` ids are reused, so compare on `(id,
source_chunk_id)`, and `--after-id <max id>` can miss a row (#1055). A worktree
venv has no spaCy models; lemmatize with the main checkout's.
`check_author_ingest.py` needs `MINERVA_DATA_DIR` unset (#1056).

**Mistake.** The snapshot was taken outside `direnv`, so
`MINERVA_SNAPSHOT_REMOTE` was unset and rotation deleted
`20261221T170259Z-pre-1019` without pushing it off-site. Run
`snapshot-db.sh` under `direnv exec .`.

**Filed:** #1054, #1055, #1056, and #1057 (`11 Chron.` read as 1 Chronicles).
Three Ezekiel rejections are #1027's chapter offset, noted there.

### 15a Verdicts across a re-ingest, misprinted book numbers (2026-12-23)

#1054, #1056 and #1057 close. #1055 is left open: it needs a choice between
rebuilding the table with `AUTOINCREMENT` and documenting the workaround.

**#1054, CONFIRMED; a simpler fix than proposed.** The issue suggested keeping
the deleted rows somewhere for `refs build` to match. `index` already sees the
old chunk and the new one, so it now points the citation at the new id when the
text is byte-identical (`store/moved_chunks.py`). The row keeps its id, its
verdict and any human decision, which the proposal would not have covered.
Texts that repeat are paired in order, only when as many vanished as arrived.

Replaying 14z's re-ingest on a copy of its snapshot: 1,230 of the 1,345
citations are kept, where all were deleted before. Against the live DB, 66,491
citations are the same and none has a different llm verdict. Not covered, and
filed as #1059: `index --reset`, and a note that moves to its own chunk.

**#1057, CORRECTED (extent).** Not only Chronicles. `11`, `Il`, `il`, `Ii`, `H`
and `U` for II, and `l` for I, also precede Rois, Sam., Macch., Cor. and Tim.,
where the citation was not read at all. The fix finds 53 citations and removes
2 wrong live rows, not 1 (`U Chron., xxiv, 18` was missed). They are emitted as
`rule_weak`, so llm-verify sees them.

**#1056, CONFIRMED.** One line. The other `relative_to(REPO_ROOT)` in that
script formats a repo file and is safe.

**Live window (2026-12-23).** Snapshot `20261223T180447Z-pre-15a-book-numbers`
(66,503 xrefs, max id 88840). `refs build --strategy rules --prune` added 53
rows and deleted 2 (82506, 82511); no other row changed. Llm-verify judged the
53 in 6 calls: 52 kept, 1 rejected (`Il Rois, ix, 1 !`, which is verse 11).
Total 66,554. `audit_invariants.py` reports the same violations as before.
Seven of the 53 cite Maccabees, which our Sacy lacks (#1027), so they have no
target chunk.

**Review of PR #1060.** The first version could move a verdict between two
translations of one work that share a sentence (Plato's *Politeia* has two in
German). Chunks are now paired by translator as well.

**Filed:** #1059, and #1061 (verses printed `1!` are linked to verse 1).

### 15b Citation ids are never reused (2026-12-23)

**#1055, CONFIRMED.** The owner chose the table rebuild over documenting a
workaround. Migration 0046 rebuilds `cross_references` with `AUTOINCREMENT`, so
`--after-id <the snapshot's max(id)>` covers every row a window adds, also when
the window deletes the newest ones. No foreign key, view or trigger points at
the table.

Rehearsed on a copy of the live DB: 6 s, all 66,554 rows byte-identical, the
same columns and indexes, and the next id after deleting 88893 is 88894.

The migration runs the first time this code opens the DB: take the snapshot
first. A snapshot from before 0046 still has the old table, so one restored
from it is migrated again on its first open. `index --reset` starts a new file
and restores the citations with their ids, so counting goes on from the highest
one restored.

### 15c Verdicts across a split note, broken verse digits (2026-12-23)

#1052, #1059 and #1061 close.

**#1059, CONFIRMED; fixed in `index`, not in `refs build`.** The issue suggested
that `rekey_chunk` look for the form in other new chunks. `index` can do it
exactly: it has the old text, so a citation moves only when the part of the
chunk it sat in is, word for word, one new chunk. For `--reset` the old text
comes from the pre-index backup the citations are restored from.

Replaying 14z's re-ingest on a copy of its snapshot: 1,337 of the 1,347
affected citations keep their row (15a kept 1,230), and `--prune` rejects none.
A `--reset` of the same data keeps the same ones.

**#1061, CORRECTED (extent and cause).** `Matth., XVII, 18-1!` is right: only
the end of its range is broken. The other marks were not searched for, and five
more live links are wrong: `6"2`, `x,2"2`, `4'k`, `3'J`, `1 i`. Seven in all.
They are now cited by chapter. A verse split by a space (`ix, 1 1`) was already
fixed in 14y.

**#1052, CONFIRMED.** One live row today (86626, `I Macch., IV, 3`).
`emitted_key.merge_duplicates` used the same key and would have deleted the
corrected row again, so it is fixed too.

**Live window (2026-12-23).** Snapshot `20261223T195627Z-pre-15c-broken-verses`
(66,554 xrefs, max id 88893). `refs build --strategy rules --prune` added 9
rows and deleted the 7 wrong ones; no other row changed. Llm-verify kept all 9
in 1 call. Total 66,556. `audit_invariants.py` reports the same violations as
before.

### 15d Sacy's verse ids, and Renan's Hebrew numbering (2026-12-23)

#1050 closes. #1027 stays open for the Psalms and the missing books.

**#1027, CORRECTED (cause).** No chapter of Ezekiel is missing. The source file
runs chapters 6 and 7 together, so every later id was one low under a correct
printed heading. The file also has about 65 misread verse numbers, 17 page
headings filed as verses, and Jeremiah 46:6-15 at the end of chapter 44.
`scripts/clean-sacy-fra.py` repairs them: 1,246 verses. The 96 ids that
occurred twice are gone.

**#1050, CORRECTED (cause and extent).** 46 of Renan's 1,157 bound Old
Testament citations outside the Psalms and Ezekiel were on the wrong verse, not
5. He does not always number as the Hebrew does: 7 of the 57 citations where
the two differ use Sacy's numbers. `hebrew_verses.py` maps the ranges that
differ, and `renan.py` lists the 7. The table was derived from the embeddings
and agrees with them on 20,599 of 20,623 verses. The other 24 were read.

**Replayed on a copy of the live DB.** 101 rows are added, 31 are deleted and
41 are rejected by `--prune`. All 78 wrong links this batch covers are gone or
already rejected, no correct link is touched, and 4 rows that opened nothing
now open their verse. 5 wrong Psalm links remain (#1027, #1029). `index
--incremental` re-identifies 1,226 chunks, whose embeddings and lemmas are
recomputed.

**Filed:** #1066. Llm-verify had kept 44 of the 54 wrong links it judged, so its
verdict on the 101 new rows is weak evidence. The 65 outside Ezekiel were read
against their footnotes. #1067: Spinoza also uses Hebrew numbers, and 4 of his
214 Vulgate links are wrong.

**Live window (2026-12-23).** Snapshot `20261223T205011Z-pre-15d-sacy-verses`
(66,556 xrefs, max id 88902), with the unrepaired `sacy.xml` beside it. The
result matched the replay: 101 rows added, 31 deleted, 41 rejected. Llm-verify
kept all 101 in 11 calls. Total 66,626. `audit_invariants.py` reports the same
violations as before.

### 15e Spinoza's Hebrew numbering (2026-12-23)

#1067 closes. **CONFIRMED.** Spinoza's scripture rule now uses the 15d map, with
`Deut. cap. 13. v. 8.` listed as the one cite where he uses the Vulgate's number.
The Vulgate needs one change to the map: it does not split Isaiah 45:23 as Sacy
does. Replayed on a copy of the live DB: 4 rows added at the verse he quotes, the 4
wrong ones rejected by `--prune`, no other row changed.

**Live window (2026-12-23).** Snapshot `20261223T210525Z-pre-15e-spinoza-verses`
(66,626 xrefs, max id 89003). 4 rows added, 4 rejected, as replayed. Llm-verify
kept the 4 in 1 call. Total 66,630.

### 15f Greek breathing marks, Playwright output folders (2026-12-23)

#1013, #1048 and #805 close.

**#1013, CORRECTED (extent).** The marks are in the raw files, so they are
joined to their capitals at parse time. More text has them than the issue found:
Origen twice, 7 more in Diels as `᾽`, and 22 in the Septuagint printed as `ʼ`,
`’` or `‘`. Theognis uses the last two as quotation marks, so they count as
breathings only in Swete's files.

Old and new parser compared over the Septuagint, Diels, Origen and Aristotle
sources: 405 of 29,022 chunks change, and 322 of them get a new id. No
citation starts or ends in a chunk with a mark. Five marks stay, each before a
letter the OCR misread. `heraclitus_archilochus_grc` now matches 22 B 42.

**#1048, CONFIRMED.** Run together on the old config, the browser suite failed
1 of 85 on a deleted trace. With its own folder for Storybook, 85 of 85 passed.

**#805, CORRECTED (status).** Its Kant half was already in the index. The
Epictetus split was not, and rode in this window.

**Live window, rehearsed on a clone and then run 2026-12-23.** Snapshot
`20261223T233633Z-pre-15f-greek-breathings` (66,630 xrefs, max id 89007). The
result matched the rehearsal: 412,767 → 412,795 chunks, all from Epictetus
(20 chapters → 48 pieces, longest 7,978 characters). `refs build --strategy
rules --prune` added 16 rows and removed none; 34 older Epictetus rows moved to
the smaller chunks under the same id. Total 66,646. Llm-verify judged the 8
`rule_weak` ones in 1 call: 7 kept, 1 rejected (a translator's footnote citing
Diogenes Laertius). The 8 `rule_strong` ones are unjudged, the default.
`audit_invariants.py` reports the same violations as before. A search for
`Ἀρχίλοχον` now finds 22 B 42.

**Filed:** #1072. The English Euripides and Aeschylus have 523 footnotes in their
body text. It needs a `tei_drama.py` fix and a re-ingest of both.

### 15g Footnotes and lost lines in the tragedies (2026-12-23)

#1072 and #1073 close.

**#1072, CONFIRMED.** `tei_drama.py` skipped speakers and stage directions but
not `<note>`. Notes are now `block_type="note"` chunks after their scene, each
cited by the line it comments on (`strophe 115`).

**#1073, CONFIRMED.** The parser emitted only textparts with none nested inside,
so an episode's own speeches were dropped when it also held an ode. It now emits
each run of a scene's children between the nested parts, so nothing can be
skipped. One oversized *Agamemnon* scene also lost a bare line when split; the
same change fixes it.

**Found on the way.** The size limit did not count the spaces that join
speeches, so pieces came out just over 8,000 characters. That was the whole
reason for 21 of the tragedies' `known_coarse` entries. They are gone.

Over all 66 play files, the emitted speech is now letter for letter the text of
the 62,515 `<l>` elements.

**Live window, rehearsed on a clone and then run 2026-12-23.** Snapshot
`20261224T004952Z-pre-15g-tragedy-lines`. 412,795 → 413,605 chunks: 146 more of
speech and 664 notes. The 66,646 citations are untouched, since the plays name no
author and have no rules; that claim was rechecked on the full text. No
llm-verify was needed. `audit_invariants.py` counts one more Greek word with a
Latin letter typed in it, an existing class.

**Filed:** #1075, Euripides's cast lists, which sit outside every scene.

### 15h Euripides's cast lists (2026-12-23)

#1075 closes.

**#1075, CONFIRMED.** 40 notes stand before the first scene in 38 files, all
Euripides. `tei_drama.py` now emits them: 38 cast lists as `block_type="cast"`
and 2 others as `block_type="note"`, the English *Bacchae*'s plot summary and a
remark on *Iphigenia in Tauris*. Retrieval, the lemmatizer and the reader
already treat both types as not the author's words.

- **Told apart by heading.** The files mark every one as a plain `<note>`, so
  the three headings the editions use decide. Anything else is a `note`.
- **Cited as `opening`.** The files put a hidden, empty line 0 before the first
  scene, which would have made each list a footnote to line 0. With no section
  at all, the reader prints the chunk's position, a `1` above the play's line 1.
- **40, not 41.** Removing the old filter gave 41 chunks. The Greek *Hecuba*
  wraps its list in a second note that only repeats the heading, so the list
  came out twice. It is now kept once.

Over all 66 play files, the 3,611 chunks from before keep their id, text and
order.

**Live window, rehearsed on a clone and then run 2026-12-23.** Snapshot
`20261224T021238Z-pre-15h-cast-lists`. 413,605 → 413,645 chunks, all 40 new ones
Euripides's and embedded. The 66,646 citations and every lemma row are unchanged,
and `audit_invariants.py` reports nothing new.

**Filed:** #1077, Perseus's own notes are credited to the translator. #1079, a
misprint and its correction are both printed, in 9 places.

### 15i Perseus's notes, misprints, snapshot script (2026-12-24)

#1077, #1079 and #1081 close.

**#1077, CONFIRMED.** 47 of 705 notes on the tragedies are by Perseus's own
editors. The parser now passes a note's author along (`Chunk.note_author`), and
`attribute_chunk` prefers it. The owner chose this over dropping the notes, and
kept the translator's name on the 173 that name no author. Only the tragedies
have such notes.

Retrieval named the edition's translator without looking at
`chunks.attributed_to`, so the stored credit would not have shown. It now reads
it, which also corrects 730 of the 11,481 labels already in the index: a
transcriber's note in *Leviathan* was labelled as Thomas Hobbes's, and Diels's
apparatus as by "Fragments (DK 31)".

**#1079, CORRECTED (extent).** 11 places, not 9. *Oedipus at Colonus* 801 and a
note on *Libation Bearers* 695 hold the pair in a `<corr>`, with no `<choice>`,
and the proposed rule would have missed both. No other corpus has either tag. A
`<sic>` with no correction beside it stays: there are 223.

Old and new parser compared over all 66 play files: 3,651 chunks before and
after, 7 with new text, 3 of them with a new id.

**#1081, CONFIRMED.** A failed copy now names the directory it leaves, and a
racing prune prints no error. The test for the quiet push could not fail,
because its helper gave the script a pipe for stderr, which is where the push
writes. Each of the five behaviours was broken in turn, and a test failed each
time.

**Live window, rehearsed on a clone and then run 2026-12-24.** Snapshot
`20261224T150110Z-pre-15i-perseus-notes`. The result matched the rehearsal: 47
notes now credit Perseus, all 11 doubled readings are gone, 7 chunks were
embedded again and 5 lemmatized again. Still 413,645 chunks and 66,646
citations. A chunk with a new id counts as never scanned for citations, even in
a play with no rules, so the window ends with `refs build --strategy rules` for
each of the three authors. `audit_invariants.py` reports the same violations as
before.

**Filed:** #1083, a stray space before punctuation in 4,889 chunks of TEI text.

### 15j The stale serve lock (2026-12-24)

#1086 closes. **CONFIRMED.** `minerva serve` refused to start because a lock left
on 2026-12-19 named a pid that, after a reboot, belonged to Figma's helper app.
#722 had fixed one way of leaving a lock behind. The server now holds an `flock`
for as long as it runs, which the system drops however the process ends, so a
leftover file means nothing. The lock is taken before any database is opened, so
two servers starting at once cannot both run migrations. No live window.

Left out: `make run` still starts Vite when the backend refuses. The refusal now
means a server really is running, usually on the port Vite talks to.

### 15k Command errors, glossary import, four small messages (2026-12-25)

#1098, #1102 and #1103 close. All three were filed by the SonarCloud refactors
(#1088). No live window: no chunk text or id changes, and the live index holds
no `terms` and no `term_occurrences` (#955), so #1102 has no rows to repair.

**#1102, CORRECTED (item 1's fix).** The Bekker parser was tried on works that do
not declare Bekker. Over every section in the live index it matched 12,438 of
them, and never rightly: 12,398 Stephanus sections, and 40 half-chapters of
Epictetus (`29a`). It is now tried only where declared. The issue suggested
trying the declared system first, which would also have changed the locators of
16,797 `§N` sections that were right.

Surface matches are now found in composed text and recorded in stored offsets
(`text.find_nfc_spans`), and the stored snapshot is the slice as it stands. The
letter-by-letter map rebuilds the composed text exactly for all 16,134 chunks
that need it. Snippets are cut from the stored text. A chunk with no section is
counted as unparseable.

**#1103, CORRECTED (extent of item 2).** Eight commands left their connection
open, not two: also `refs targets`, `refs build --strategy llm-verify`, `ask`,
`chat`, `eval` and `syntax parse`. `terms import` had the same raw YAML error as
`refs load-spec`, and `load-spec` the same crash on an unknown target chunk as
`refs add`. All are fixed.

**#1098, CONFIRMED.** `dominant_comment` is removed rather than repaired, since no
manifest entry sets it.

Still open from the same refactors: #1097 needs a re-ingest of the English
Aristotle, and #1096 is a browser test that failed once.
