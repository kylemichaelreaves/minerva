"""Phase 4 — LLM verification of auto-detected cross-references.

For each ``curator_status='auto'`` row that survives the rules + embed
passes, this stage sends a structured (source, target) pair to the
configured LLM backend and asks: "Does the source passage reference
the target? If so, what kind of reference?"

The LLM response is JSON-only:

    [{
       "id": <int>,
       "references": true|false,
       "type": "cites" | "quotes" | "paraphrases" | "alludes" |
               "comments_on" | "translates" | "disputes" | "corrects",
       "confidence": 0.0-1.0,
       "notes": "<one short sentence>"
    }, ...]

`references=false`  → ``curator_status='rejected'``,
                      ``source_method='rule+embed+llm'``
`references=true`   → bump confidence to max(prev, llm_conf),
                      adopt the LLM's reference_type, set
                      ``source_method='rule+embed+llm'``,
                      set ``curator_status='auto'`` (curator still
                      promotes to 'approved' via the review walker; a
                      re-judged row arrives 'rejected', #714).

Rows are batched (default 10 per call) to amortize the system-prompt
overhead. The LLM returns one JSON array per call; we match each
verdict back to its source row by ``id``. Out-of-order or missing
verdicts are tolerated — a missing id leaves the row untouched.

A response that won't parse is re-issued as two half-batches rather
than written off, recursively down to single rows. The failure is a
property of the response, not of the rows: the batch that broke the
#265 backfill re-ran clean at a smaller batch size, well inside
``max_tokens``. Whatever still fails at size 1 is reported by row id
so it can be re-run without re-deriving the eligible set. See #270.

Cost guard: ``max_llm_calls`` caps total API calls. Once the budget
is exhausted the verifier stops; remaining rows stay at their prior
state and a subsequent run will pick up where this one left off (the
filter excludes ``source_method LIKE '%llm%'``).
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

from .. import llm as llm_mod
from .constants import NOT_HUMAN_CURATED, SOURCE_AUTHOR

# `output_config.effort` for the judge when --llm-effort is not given.
# Measured on Sonnet 5.5 (#744, 30 batches of 10): the judge spent zero
# thinking tokens at every level, and `low` agreed with `high` on 94.8%
# of verdicts against 94.4% for `high` re-run against itself. `low` costs
# nothing in quality and trims output ~8%; pinning it also stops the
# route from following whatever the API default becomes. The default model
# is now Sonnet 5.6, and the sweep has not been repeated on it.
LLM_VERIFY_DEFAULT_EFFORT = "low"

# Reference-type vocabulary the LLM is allowed to return. Mirrors the
# CHECK constraint on cross_references.reference_type. Anything outside
# this set is coerced to the row's existing type to keep the schema
# happy.
_ALLOWED_TYPES = frozenset(
    {
        "cites",
        "quotes",
        "paraphrases",
        "alludes",
        "comments_on",
        "translates",
        "disputes",
        "corrects",
    }
)


# Progress bar — minimal, dependency-free, tty-aware.
#
# On a tty, prints `\r`-overwritten progress so the bar updates in
# place without scrolling. When stdout is piped or redirected (the
# normal case when running long jobs under `tee` or in a CI/log
# capture), falls back to a newline-per-update layout every N calls
# so the output remains useful but doesn't drown the log.
#
# `flush=True` on every print is what made the difference between
# "log file shows nothing for 40 minutes" and "progress visible in
# real time" — Python block-buffers stdout when not connected to a
# tty, and `tee` propagates whatever line buffering the parent has.


def _format_eta(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


class _ProgressBar:
    """Minimal progress renderer. Emit `update()` per LLM call; the
    bar handles bar-rendering, throughput estimation, and tty
    detection internally."""

    def __init__(self, total: int, *, label: str = "verify") -> None:
        self.total = total
        self.label = label
        self.start = time.time()
        self.n = 0
        # Status counters the caller bumps via `set_stats()`.
        self.n_promoted = 0
        self.n_rejected = 0
        self.n_errors = 0
        # Detect tty once. `sys.stdout.isatty()` returns False when
        # piped to `tee` or a log file — the common long-run case.
        self.is_tty = sys.stdout.isatty()
        # When piped, only re-emit every Nth call to keep log noise
        # bounded. Tty mode re-emits on every update.
        self.piped_every = max(1, total // 50) if total else 1

    def set_stats(self, *, promoted: int, rejected: int, errors: int) -> None:
        self.n_promoted = promoted
        self.n_rejected = rejected
        self.n_errors = errors

    def update(self, n: int = 1) -> None:
        self.n += n
        # Throttle output on piped streams; render every step on tty.
        if not self.is_tty and self.n % self.piped_every != 0 and self.n < self.total:
            return
        self._render()

    def close(self, *, final_note: str | None = None) -> None:
        # Force a final render so the line ends in a complete state
        # (especially important on tty where the `\r` would otherwise
        # leave the cursor mid-line).
        self._render(final=True)
        if final_note:
            print(f"  {final_note}", flush=True)

    def _render(self, *, final: bool = False) -> None:
        frac = (self.n / self.total) if self.total else 0.0
        bar_width = 24
        filled = int(bar_width * frac)
        bar = "█" * filled + "·" * (bar_width - filled)
        elapsed = time.time() - self.start
        rate = self.n / elapsed if elapsed > 0 else 0.0
        eta = (self.total - self.n) / rate if rate > 0 and self.n < self.total else 0.0
        line = (
            f"  {self.label} [{bar}] "
            f"{self.n:>5d}/{self.total} ({frac * 100:5.1f}%)  "
            f"+{self.n_promoted} −{self.n_rejected} err={self.n_errors}  "
            f"{rate * 60:.1f}/min  ETA {_format_eta(eta)}"
        )
        # On tty: overwrite the same line via \r; no newline.
        # On piped: write a complete line with a newline so log files
        # show a stable history.
        if self.is_tty and not final:
            print("\r" + line, end="", flush=True)
        else:
            # For the final render on tty, terminate with a newline so
            # the next print() lands on a fresh line.
            print(line, flush=True)


@dataclass(frozen=True)
class LLMVerifyStats:
    examined: int = 0
    promoted: int = 0
    rejected: int = 0
    unchanged: int = 0
    llm_calls: int = 0
    parse_errors: int = 0
    # Calls the backend refused or dropped — a 503, a rate limit, a
    # timeout. Kept apart from `parse_errors` because the two call for
    # opposite operator responses: a malformed response is worth
    # re-rolling at a smaller batch size, an outage is worth waiting out
    # (#272). One counter could not tell the operator which they hit.
    backend_errors: int = 0
    missing_verdicts: int = 0
    # Rows no call ever produced a verdict for. `parse_errors` counts bad
    # responses, which the split retry can absorb at no cost to the rows;
    # this counts what the retry could not save. A run with
    # parse_errors > 0 and lost_rows == 0 lost nothing.
    lost_rows: int = 0


_SYSTEM_PROMPT = """You verify cross-references between texts in a corpus of \
canonical Western philosophy (Plato, Aristotle, Augustine, Aquinas, Hegel, \
Kant, Descartes, Spinoza, and the canonical out-of-corpus authors they \
cite — Cicero, Plotinus, Vergil, Boethius, Avicenna, Maimonides, Porphyry, \
etc.).

You will receive a JSON array of candidate references. For each one:

- Decide whether the SOURCE passage actually references the TARGET. The
  target may be (a) a specific in-corpus chunk text, (b) a work-level
  reference where the target text isn't available, or (c) an
  out-of-corpus author whose text we don't have.
- When you can't see the target text, judge based on whether the
  source passage genuinely engages the named author/work — name
  mention alone is enough for cites/alludes; quote/paraphrase/comments_on
  require textual evidence of the engagement.
- Pick the most-specific reference_type from this vocabulary:
    cites        — named attribution
    quotes       — literal phrase reuse
    paraphrases  — content reuse without literal wording
    alludes      — recognizable echo without naming
    comments_on  — sustained structural engagement (Aquinas's De anima commentaries)
    translates   — Latin rendering of a Greek source (rare; commentary work)
    disputes     — explicit disagreement
    corrects     — adopting + amending the source's position
- confidence: your judgment, 0.0 to 1.0. Default ~0.85 when you're sure;
  ~0.6 when you'd want a curator to confirm.

Respond with a single JSON array, no prose:

[{"id": <int>, "references": true|false, "type": "<type>", "confidence": <0..1>, "notes": "<one short sentence>"}, ...]

One object per input row. Use the same `id` values you saw in the input. \
Omit a verdict only if the row was malformed."""


def _build_user_message(rows: list[dict[str, Any]]) -> str:
    """Render a batch into the user-message JSON the LLM consumes.
    Keep target_text short (under ~300 chars) — the verifier is a
    binary "real reference?" judgment, not a full reading."""

    payload = []
    for r in rows:
        item: dict[str, Any] = {
            "id": r["id"],
            "source_author": r["source_author"],
            "source_work": r["source_work"],
            "source_section": r["source_section"],
            "source_text": _excerpt(
                r["source_text"], r.get("source_span_start"), r.get("source_span_end"), 400
            ),
            "source_form": r.get("source_form_snapshot"),
            "target_author": r["target_author"],
            "target_work": r["target_work"],
            "target_locator": r["target_locator"],
            "current_reference_type": r["reference_type"],
            "current_method": r["source_method"],
            "current_confidence": r["confidence"],
        }
        if r.get("target_text"):
            item["target_text"] = _truncate(r["target_text"], 300)
            item["target_in_corpus"] = True
        else:
            item["target_in_corpus"] = False
        if r.get("quoted_phrase"):
            item["quoted_phrase"] = r["quoted_phrase"]
        payload.append(item)
    return json.dumps(payload, ensure_ascii=False)


def _truncate(text: str | None, n: int) -> str:
    if text is None:
        return ""
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


def _excerpt(text: str | None, start: int | None, end: int | None, n: int) -> str:
    """About ``n`` chars of ``text`` that contain ``[start:end]``.

    The judge needs the words around the citation. A head-only cut hid
    every cite past char ``n``, and the judge rejected them as "not
    visible in the source excerpt" — 2,561 of the rule-derived rows
    rejected before #713. With no span, or a span the head already
    covers, this is the head. "Covers" is measured on the head as
    trimmed, not on ``n``: the trim backs off to a word boundary, which
    drops a cite ending just under ``n``.
    """
    head = _truncate(text, n)
    if text is None or start is None or end is None or end <= len(head.removesuffix("…")):
        return head
    margin = max(0, (n - (end - start)) // 2)
    lo = max(0, start - margin)
    hi = min(len(text), end + margin)
    # Snap outward-trimmed edges to word boundaries, never into the span.
    if lo > 0:
        space = text.find(" ", lo, start)
        lo = space + 1 if space != -1 else lo
    if hi < len(text):
        space = text.rfind(" ", end, hi)
        hi = space if space != -1 else hi
    return ("…" if lo > 0 else "") + text[lo:hi] + ("…" if hi < len(text) else "")


# Match the LLM's JSON response. We expect a JSON array but a model
# occasionally wraps it in ```json ... ``` fences or prepends prose.
# This regex extracts the outermost JSON array even when wrapped.
_JSON_ARRAY_RE = re.compile(r"\[\s*\{.*\}\s*\]", re.DOTALL)


def _parse_verdicts(raw: str) -> list[dict[str, Any]] | None:
    """Parse the LLM response into a list of verdict dicts. Returns
    None on unrecoverable parse failure; the caller skips the batch.

    Handles the two common deviations from spec: fenced JSON
    (```json ... ```) and prose-prefixed JSON. Anything more
    pathological we just count as a parse_error."""

    text = raw.strip()
    # Strip a leading ```json or ``` fence + the matching close.
    if text.startswith("```"):
        # Drop the opening fence line and the closing fence.
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    # Direct parse first.
    try:
        out = json.loads(text)
        if isinstance(out, list):
            return out
    except json.JSONDecodeError:
        pass

    # Salvage: pull out the outermost [{...}] match.
    m = _JSON_ARRAY_RE.search(text)
    if m:
        try:
            out = json.loads(m.group(0))
            if isinstance(out, list):
                return out
        except json.JSONDecodeError:
            return None
    return None


def _eligible_rows_sql(
    *,
    skip_short_chunks: bool = True,
    skip_strong: bool = True,
    min_confidence: float | None = None,
    source_author: str | None = None,
    source_work: str | None = None,
    target_author: str | None = None,
    after_id: int | None = None,
    source_methods: Collection[str] | None = None,
    resume_from_id: int | None = None,
    rejudge_blind: bool = False,
) -> tuple[str, list[Any]]:
    """Build the SELECT that pulls Phase-4-eligible rows. The default
    matches the user-confirmed scope: skip the boilerplate-tied
    embed_only rows (source chunks under 80 chars) and skip
    rule_strong rows (already 0.92+ from a definitional convention).

    ``source_methods`` keeps only the named detection tiers, and names the
    whole selection: listing ``rule_strong`` admits it whatever
    ``skip_strong`` says.

    ``resume_from_id`` shifts the lower bound on ``xr.id`` for the
    Phase 6b ``--resume`` checkpoint: skip every row already
    processed by a prior interrupted run.

    ``rejudge_blind`` swaps the unjudged-rows filter for the rows the
    judge already rejected that carry a span — the superset
    :func:`_judged_blind` narrows to the ones it rejected without seeing
    the cite (#714).
    """

    if rejudge_blind:
        clauses = [
            "xr.curator_status = 'rejected'",
            "xr.source_method = 'rule+embed+llm'",
            "xr.source_span_start IS NOT NULL",
        ]
    else:
        clauses = [
            "xr.curator_status = 'auto'",
            "xr.source_method NOT LIKE '%llm%'",
        ]
    clauses.append(NOT_HUMAN_CURATED)
    params: list[Any] = []
    if source_methods:
        # The only way to tell the rule tiers from the allusion sweep (#1011):
        # rule_weak sits below embed_only in confidence, so no floor can.
        methods = sorted(set(source_methods))
        clauses.append(f"xr.source_method IN ({', '.join('?' * len(methods))})")
        params.extend(methods)
    elif skip_strong:
        clauses.append("xr.source_method != 'rule_strong'")
    if skip_short_chunks:
        # Filter rows whose SOURCE chunk is too short (the section-banner
        # pattern that produces cosine=1 noise) — there is too little
        # context there to judge a citation from.
        #
        # The floor deliberately does not apply to the target. A short
        # target means the cited passage is short, which for scripture is
        # the norm and says nothing about whether the citation is real:
        # 42.6% of Quran verses and 26% of the Hebrew Bible are under 80
        # chars, and every row the target clause used to exclude was a
        # genuine verse — down to Exod 20:13, "Non occides." (12 chars).
        # See issue #265.
        clauses.append("length(c.text) >= 80")
    if min_confidence is not None:
        clauses.append("xr.confidence >= ?")
        params.append(min_confidence)
    if source_author is not None:
        clauses.append("src_work.author = ?")
        params.append(source_author)
    if source_work is not None:
        clauses.append("src_work.title = ?")
        params.append(source_work)
    if target_author is not None:
        clauses.append("rt.canonical_author = ?")
        params.append(target_author)
    if after_id is not None:
        # An id floor (#1011): the rows a rules window inserted all sit above
        # the snapshot's max id, which no other filter can isolate.
        clauses.append("xr.id > ?")
        params.append(after_id)
    if resume_from_id is not None:
        clauses.append("xr.id > ?")
        params.append(resume_from_id)

    where = " AND ".join(clauses)
    sql = (
        "SELECT xr.id, xr.source_chunk_id, xr.source_form_snapshot, "
        "       xr.source_span_start, xr.source_span_end, "
        "       xr.quoted_phrase, xr.reference_type, xr.confidence, "
        "       xr.source_method, "
        "       c.text AS source_text, "
        "       c.section AS source_section, "
        f"       {SOURCE_AUTHOR} AS source_author, "
        "       src_work.title AS source_work, "
        "       rt.canonical_author AS target_author, "
        "       rt.canonical_work AS target_work, "
        "       xr.target_locator, xr.target_chunk_id, "
        "       tc.text AS target_text "
        "FROM cross_references xr "
        "JOIN reference_targets rt ON rt.id = xr.target_id "
        "JOIN chunks c ON c.chunk_id = xr.source_chunk_id "
        "LEFT JOIN chunks tc ON tc.chunk_id = xr.target_chunk_id "
        "LEFT JOIN editions e ON e.id = c.edition_id "
        "LEFT JOIN translations t ON t.id = c.translation_id "
        "LEFT JOIN works src_work "
        "       ON src_work.id = COALESCE(e.work_id, t.work_id) "
        f"WHERE {where} "
        "ORDER BY xr.id"
    )
    return sql, params


_LLM_VERIFY_CHECKPOINT_KEY = "refs.llm_verify.last_row_id"
# The re-judge keeps its own checkpoint and always resumes from it. A row
# it rejects again is still blind by the old head, so without one every
# re-run would pay for it again; sharing the normal key would make a
# later ``--resume`` skip unjudged rows below it.
_REJUDGE_CHECKPOINT_KEY = "refs.llm_verify.rejudge_blind.last_row_id"

# How much of the chunk the judge saw before #713: the head only.
_PRE_713_EXCERPT_CHARS = 400


def _judged_blind(row: dict[str, Any]) -> bool:
    """True when the pre-#713 head excerpt did not contain the cite."""
    text = row["source_text"] or ""
    cite = text[row["source_span_start"] : row["source_span_end"]]
    return cite not in _truncate(text, _PRE_713_EXCERPT_CHARS)


def _apply_verdicts(
    conn: sqlite3.Connection,
    unit: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    judge_model: str,
) -> tuple[int, int, int]:
    """Write one call's verdicts back to ``cross_references``, naming the
    model that gave them (#1037). Returns
    ``(promoted, rejected, missing)``; every row in ``unit`` counts as
    examined whether or not a verdict named it.

    Verdicts are matched to rows by ``id``, so out-of-order replies are
    fine and an id the model never returned leaves its row untouched."""

    n_promoted = 0
    n_rejected = 0
    n_missing = 0
    verdict_by_id = {v.get("id"): v for v in verdicts if isinstance(v, dict)}

    for row in unit:
        v = verdict_by_id.get(row["id"])
        if v is None:
            n_missing += 1
            continue

        references = bool(v.get("references"))
        llm_type = str(v.get("type", row["reference_type"]))
        if llm_type not in _ALLOWED_TYPES:
            llm_type = row["reference_type"]
        llm_conf = v.get("confidence")
        try:
            llm_conf_f = float(llm_conf) if llm_conf is not None else None
        except (TypeError, ValueError):
            llm_conf_f = None
        if llm_conf_f is not None:
            llm_conf_f = max(0.0, min(1.0, llm_conf_f))
        llm_notes = str(v.get("notes", "")).strip() or None

        # The LLM observation is per-row and genuinely informative
        # (e.g. "Aquinas attributes the gloss on 1 Tim. 2 to Augustine
        # by name"). Curator_note used to be the rule's template
        # string with this observation appended — that produced
        # thousands of duplicate boilerplate prefixes. Now we replace
        # rather than append: the LLM observation IS the row's note.
        # Manual rows (curator-written notes from YAML specs) are
        # filtered out of the verifier upstream so we never overwrite
        # those.
        if not references:
            conn.execute(
                "UPDATE cross_references "
                "SET curator_status = 'rejected', "
                "    source_method = 'rule+embed+llm', "
                "    curator_note = ?, "
                "    curated_by = 'llm', "
                "    curated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), "
                "    judge_model = ? "
                "WHERE id = ?",
                (llm_notes, judge_model, row["id"]),
            )
            n_rejected += 1
            continue

        # Promote: curator_status='auto' (so the curator still signs
        # off via the review walker), but mark provenance + bump
        # confidence + adopt the LLM's type if it differs. The status is
        # written, not left alone, because a re-judged row (#714) arrives
        # 'rejected'.
        new_conf = max(row["confidence"], llm_conf_f or row["confidence"])
        conn.execute(
            "UPDATE cross_references "
            "SET curator_status = 'auto', "
            "    confidence = ?, "
            "    reference_type = ?, "
            "    source_method = 'rule+embed+llm', "
            "    curator_note = ?, "
            "    curated_by = 'llm', "
            "    curated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), "
            "    judge_model = ? "
            "WHERE id = ?",
            (new_conf, llm_type, llm_notes, judge_model, row["id"]),
        )
        n_promoted += 1

    return n_promoted, n_rejected, n_missing


def _ask_judge(
    backend: llm_mod.LLMBackend, unit: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]] | None, str]:
    """One judge call: ``(verdicts, "")``, or ``(None, why)`` for a reply
    that halving the unit might fix. Any other ``LLMError`` propagates."""

    try:
        response = backend.complete(
            [
                llm_mod.Message(role="system", content=_SYSTEM_PROMPT),
                llm_mod.Message(role="user", content=_build_user_message(unit)),
            ],
            temperature=0.1,
        )
    except llm_mod.LLMTruncatedError as exc:
        # The same payload would be cut off again (#1036).
        return None, str(exc)
    verdicts = _parse_verdicts(response)
    if verdicts is None:
        # The whole response, not a prefix: the #270 reply read as
        # well-formed JSON for its first 200 chars and whatever broke the
        # parse was past the cutoff, unrecoverable once the run ended.
        return None, f"could not extract JSON array; response was:\n{response!r}"
    return verdicts, ""


def _hold_back(first_failed_id: int | None, unit: list[dict[str, Any]]) -> int:
    """Lower-bound the resume checkpoint to this unit's first row. Rows
    arrive ordered by ``xr.id``, so ``unit[0]`` is its smallest. A later
    successful batch must not push the checkpoint past a row nothing
    examined — ``--resume`` would then skip it forever."""

    bid = int(unit[0]["id"])
    return bid if first_failed_id is None else min(first_failed_id, bid)


def _row_ids(unit: list[dict[str, Any]]) -> str:
    return ", ".join(str(r["id"]) for r in unit)


def _report_lost(reason: str, unit: list[dict[str, Any]]) -> None:
    """Name the rows a failed call gave up on. Unconditional — not
    gated on ``verbose`` — because without the ids the only way to
    re-run them is to re-derive the eligible set by hand (#270). The
    leading newline keeps the in-place progress bar intact on a tty."""

    print(
        f"\n  [lost] {reason}: {len(unit)} row(s) unexamined — xr ids: {_row_ids(unit)}",
        flush=True,
    )


def _read_checkpoint(conn: sqlite3.Connection, key: str = _LLM_VERIFY_CHECKPOINT_KEY) -> int | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if row is None:
        return None
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return None


def _write_checkpoint(
    conn: sqlite3.Connection, row_id: int, key: str = _LLM_VERIFY_CHECKPOINT_KEY
) -> None:
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, str(row_id)))


# The filters that narrow the eligible set (#802). A run under any of them
# judges a subset, so its last row id says nothing about the rows outside
# it, and it keeps a checkpoint of its own. `--max-rows` is not here: a
# capped run judges a prefix of the same ordered set, and its checkpoint is
# exactly where the unscoped run should resume (#572). The skip_* flags
# only widen the set, so a run without them has passed every
# default-eligible row below its last id.
_NARROWING_FILTERS = (
    "source_author",
    "source_work",
    "target_author",
    "min_confidence",
    "after_id",
    "source_methods",
)


def _checkpoint_key(*, rejudge_blind: bool, **filters: Any) -> str:
    """The meta key a run reads with ``--resume`` and advances. An
    unscoped run uses the base key unchanged; a narrowed run suffixes it
    with its scope, so it neither moves nor follows another scope's."""

    if filters.get("source_methods"):
        # One scope however the tiers were ordered or repeated.
        filters["source_methods"] = ",".join(sorted(set(filters["source_methods"])))
    base = _REJUDGE_CHECKPOINT_KEY if rejudge_blind else _LLM_VERIFY_CHECKPOINT_KEY
    scope = [
        f"{name}={filters[name]}" for name in _NARROWING_FILTERS if filters.get(name) is not None
    ]
    return f"{base}:{'|'.join(scope)}" if scope else base


def _select_rows(
    conn: sqlite3.Connection,
    *,
    resume: bool,
    rejudge_blind: bool,
    verbose: bool,
    **filters: Any,
) -> tuple[list[sqlite3.Row], str]:
    """The rows this run judges, and the checkpoint key it advances.

    ``filters`` are :func:`_eligible_rows_sql`'s scope arguments. A
    re-judge always resumes, from its own key (see
    ``_REJUDGE_CHECKPOINT_KEY``).
    """

    checkpoint_key = _checkpoint_key(rejudge_blind=rejudge_blind, **filters)
    resume_from_id: int | None = None
    if resume or rejudge_blind:
        resume_from_id = _read_checkpoint(conn, checkpoint_key)
        if verbose:
            print(
                "  [resume] starting from xr.id > "
                f"{resume_from_id if resume_from_id is not None else 'none (no checkpoint)'}",
                flush=True,
            )

    sql, params = _eligible_rows_sql(
        **filters, resume_from_id=resume_from_id, rejudge_blind=rejudge_blind
    )
    rows = list(conn.execute(sql, params))
    if rejudge_blind:
        rows = [r for r in rows if _judged_blind(r)]
    return rows, checkpoint_key


def _cap_rows(rows: list[sqlite3.Row], max_rows: int | None, *, verbose: bool) -> list[sqlite3.Row]:
    if max_rows is None or len(rows) <= max_rows:
        return rows
    if verbose:
        print(f"  {len(rows)} eligible, capped to {max_rows} by --max-rows", flush=True)
    return rows[:max_rows]


def _budget_note(max_llm_calls: int, unprocessed: int) -> str:
    return (
        f"[budget] reached --max-llm-calls={max_llm_calls}; "
        f"{unprocessed} rows unprocessed "
        f"(re-run will resume from id > last_seen)"
    )


@dataclass
class _Judging:
    """One run's judge calls: what they may cost, how failures are retried,
    and the running totals."""

    conn: sqlite3.Connection
    backend: llm_mod.LLMBackend
    max_llm_calls: int
    max_backend_retries: int
    backend_retry_backoff: float
    sleep_between_calls: float
    verbose: bool

    examined: int = 0
    promoted: int = 0
    rejected: int = 0
    calls: int = 0
    parse_errors: int = 0
    backend_errors: int = 0
    missing: int = 0
    lost: int = 0
    # Earliest row id in a batch that failed LLM/parse. Checkpoint must
    # never advance to or past this id — otherwise a later successful
    # batch would make --resume skip the failed rows forever.
    first_failed_id: int | None = None

    def judge_batch(self, batch: list[dict[str, Any]], batch_no: int) -> int:
        """Judge ``batch``, retrying as needed. Returns how many of its rows
        were deferred because the budget ran out, 0 when it did not."""

        # Work list for this batch, processed depth-first: a unit whose
        # response won't parse is replaced at the front of the queue by
        # its two halves, so [a,b,c,d] retries as [a,b] then [c,d] and
        # a failing [a,b] retries as [a] then [b] (#270). The int is the
        # count of *backend* retries already spent on that unit, which is
        # a separate budget from the halving above (#272) — halves start
        # a fresh one because they are a different payload.
        pending: list[tuple[list[dict[str, Any]], int]] = [(batch, 0)]
        while pending:
            if self.calls >= self.max_llm_calls:
                # Budget ran out mid-retry. Hold this unit and whatever
                # is queued behind it: the checkpoint guard below keeps
                # them reachable by a `--resume` run, so they are
                # deferred rather than lost.
                for held, _ in pending:
                    self.first_failed_id = _hold_back(self.first_failed_id, held)
                return sum(len(held) for held, _ in pending)
            unit, attempt = pending.pop(0)
            pending[:0] = self._judge_unit(unit, attempt, batch_no)
        return 0

    def _judge_unit(
        self, unit: list[dict[str, Any]], attempt: int, batch_no: int
    ) -> list[tuple[list[dict[str, Any]], int]]:
        """Spend one call on ``unit``. Returns the units to try next."""

        retries: list[tuple[list[dict[str, Any]], int]] = []
        try:
            verdicts, failure = _ask_judge(self.backend, unit)
        except llm_mod.LLMError as exc:
            # A backend error says nothing about the payload, so
            # halving it would not change the outcome — unlike a
            # parse failure, the same unit is re-sent unchanged after
            # a widening pause (#272).
            self.calls += 1
            self.backend_errors += 1
            if attempt < self.max_backend_retries:
                self._pause_before_resend(unit, attempt, batch_no, exc)
                return [(unit, attempt + 1)]
            # Out of retries: give the unit up, exactly as before.
            self._give_up(unit, f"batch {batch_no}: {exc}")
        else:
            self.calls += 1
            if verdicts is None:
                retries = self._split_unparsed(unit, batch_no, failure)
            else:
                self._record(unit, verdicts)
        if self.sleep_between_calls:
            time.sleep(self.sleep_between_calls)
        return retries

    def _pause_before_resend(
        self, unit: list[dict[str, Any]], attempt: int, batch_no: int, exc: llm_mod.LLMError
    ) -> None:
        if self.verbose:
            print(
                f"\n  [backend_error] batch {batch_no} "
                f"({len(unit)} row(s)), attempt {attempt + 1} of "
                f"{self.max_backend_retries + 1}: {exc}",
                flush=True,
            )
        if self.backend_retry_backoff:
            time.sleep(self.backend_retry_backoff * (2**attempt))

    def _split_unparsed(
        self, unit: list[dict[str, Any]], batch_no: int, failure: str
    ) -> list[tuple[list[dict[str, Any]], int]]:
        """The two halves of a unit whose reply won't parse; none for a
        single row, which is given up on."""

        self.parse_errors += 1
        if self.verbose:
            print(
                f"\n  [parse_error] batch {batch_no} ({len(unit)} row(s)): {failure}",
                flush=True,
            )
        if len(unit) > 1:
            mid = len(unit) // 2
            return [(unit[:mid], 0), (unit[mid:], 0)]
        self._give_up(unit, f"batch {batch_no}: unparseable response")
        return []

    def _give_up(self, unit: list[dict[str, Any]], reason: str) -> None:
        self.lost += len(unit)
        self.first_failed_id = _hold_back(self.first_failed_id, unit)
        _report_lost(reason, unit)

    def _record(self, unit: list[dict[str, Any]], verdicts: list[dict[str, Any]]) -> None:
        promoted, rejected, missing = _apply_verdicts(self.conn, unit, verdicts, self.backend.model)
        self.examined += len(unit)
        self.promoted += promoted
        self.rejected += rejected
        self.missing += missing

    def persist(self, batch: list[dict[str, Any]], checkpoint_key: str) -> None:
        # Persist this batch's verdicts. The commit is unconditional:
        # how durable the verdicts are and how far `--resume` may skip
        # are separate questions, and tying them together meant one
        # failed batch left every *later* batch uncommitted — the CLI
        # never commits after the run, so the tail was rolled back at
        # process exit.
        #
        # Only the checkpoint is held back. It records the last row id
        # a follow-up `--resume` may skip past, so it must never reach
        # a row an earlier failure left unexamined.
        if self.first_failed_id is None or batch[-1]["id"] < self.first_failed_id:
            _write_checkpoint(self.conn, batch[-1]["id"], checkpoint_key)
        self.conn.commit()


def verify_rows_with_llm(
    conn: sqlite3.Connection,
    backend: llm_mod.LLMBackend,
    *,
    batch_size: int = 10,
    max_llm_calls: int = 100,
    skip_short_chunks: bool = True,
    skip_strong: bool = True,
    min_confidence: float | None = None,
    source_author: str | None = None,
    source_work: str | None = None,
    target_author: str | None = None,
    after_id: int | None = None,
    source_methods: Collection[str] | None = None,
    verbose: bool = False,
    sleep_between_calls: float = 0.0,
    resume: bool = False,
    max_backend_retries: int = 2,
    backend_retry_backoff: float = 2.0,
    rejudge_blind: bool = False,
    max_rows: int | None = None,
) -> LLMVerifyStats:
    """Drive the Phase 4 verifier. Batches eligible rows, calls the
    backend per batch, parses verdicts, updates the database. Returns
    summary stats.

    ``max_llm_calls`` is the cost guard — once reached, the function
    stops and remaining rows stay at their prior state. Re-running
    the verifier picks up where this one left off (the filter
    excludes already-LLM-verified rows).

    A batch whose response won't parse is re-issued as two halves,
    recursively down to single rows, so one malformed response costs at
    most one row instead of the whole batch (#270). A reply cut off at
    the length limit is handled the same way (#1036). Retries draw on the
    same ``max_llm_calls`` budget, so a pathological batch of N can cost
    up to 2N-1 calls before the budget stops it; every unit given up on
    is printed with its row ids.

    A backend error is the other failure and is handled the opposite way
    (#272): a 503 says nothing about the payload, so halving it would not
    help and the unit is re-sent **unchanged** up to
    ``max_backend_retries`` times, pausing ``backend_retry_backoff``
    seconds and doubling each attempt. Retries are ordinary API calls and
    are billed against ``max_llm_calls`` like any other. Past the bound
    the unit is given up on, exactly as before.

    ``resume=True`` (Phase 6b) reads ``meta.refs.llm_verify.last_row_id``
    and skips rows ``<=`` that id, so a budget-exhausted run can
    pick up the tail efficiently instead of re-issuing the
    already-llm-verified-filtered SQL over the whole table. The
    checkpoint is updated after every batch so an interrupted run
    only re-does at most one batch's worth of rows. A run narrowed by a
    scope filter reads and advances its own key instead (#802; see
    :func:`_checkpoint_key`), so it can neither move nor follow the
    corpus-wide position.

    ``rejudge_blind=True`` (#714) re-judges the rows rejected before #713
    without their cite in the excerpt, instead of the unjudged rows. It
    always resumes, from its own checkpoint, so a finished re-judge is a
    no-op rather than a second bill.

    ``after_id`` limits the run to rows with ``id`` above it (#1011): the
    rows one rules window inserted, taken from the pre-window snapshot's
    ``max(id)``. It is a scope, so it keeps its own checkpoint.

    ``source_methods`` limits the run to the named detection tiers (#1011),
    overriding ``skip_strong``. It is a scope too.

    ``max_rows`` caps the rows examined (#572), whichever of it and
    ``max_llm_calls × batch_size`` binds first. It is applied after the
    blind-rejudge filter, so the cap is spent on rows that will actually
    be judged, and the checkpoint stops at the last capped row, so
    ``--resume`` picks up exactly the rows it left behind.
    """

    rows, checkpoint_key = _select_rows(
        conn,
        resume=resume,
        rejudge_blind=rejudge_blind,
        verbose=verbose,
        skip_short_chunks=skip_short_chunks,
        skip_strong=skip_strong,
        min_confidence=min_confidence,
        source_author=source_author,
        source_work=source_work,
        target_author=target_author,
        after_id=after_id,
        source_methods=source_methods,
    )

    if not rows:
        return LLMVerifyStats()

    rows = _cap_rows(rows, max_rows, verbose=verbose)

    if verbose:
        print(
            f"  eligible rows: {len(rows)} "
            f"(budget: {max_llm_calls} calls × {batch_size} rows = "
            f"{max_llm_calls * batch_size} max rows)",
            flush=True,
        )

    run = _Judging(
        conn=conn,
        backend=backend,
        max_llm_calls=max_llm_calls,
        max_backend_retries=max_backend_retries,
        backend_retry_backoff=backend_retry_backoff,
        sleep_between_calls=sleep_between_calls,
        verbose=verbose,
    )
    # Materialize rows into a list-of-dicts so we can slice into
    # batches without holding the sqlite cursor open across calls.
    row_dicts = [dict(r) for r in rows]

    # Total calls we'll actually run is bounded by both the budget
    # and the available rows. Pre-compute for the progress bar.
    n_batches_total = (len(row_dicts) + batch_size - 1) // batch_size
    n_calls_target = min(max_llm_calls, n_batches_total)
    progress = _ProgressBar(total=n_calls_target, label="llm-verify")

    for batch_start in range(0, len(row_dicts), batch_size):
        if run.calls >= max_llm_calls:
            progress.close(final_note=_budget_note(max_llm_calls, len(row_dicts) - batch_start))
            break

        batch = row_dicts[batch_start : batch_start + batch_size]
        deferred = run.judge_batch(batch, batch_start // batch_size)
        run.persist(batch, checkpoint_key)

        # Tick the progress bar once per batch, however many calls the
        # batch cost — the bar's total is a batch count.
        progress.set_stats(
            promoted=run.promoted,
            rejected=run.rejected,
            errors=run.parse_errors + run.backend_errors,
        )
        progress.update()

        if verbose and run.calls % 50 == 0 and not progress.is_tty:
            # Inline detailed-stats snapshot every 50 calls on piped
            # output. On tty, the bar's per-call render already shows
            # this. Skipped silently otherwise.
            print(
                f"  ... {run.calls}/{max_llm_calls} calls, "
                f"{run.examined} examined, {run.promoted} promoted, "
                f"{run.rejected} rejected",
                flush=True,
            )

        if deferred:
            unprocessed = deferred + len(row_dicts) - batch_start - len(batch)
            progress.close(final_note=_budget_note(max_llm_calls, unprocessed))
            break
    else:
        # The `else` clause on `for` runs when the loop exits without
        # `break` — i.e. we processed every batch within budget. Close
        # the bar with no special note.
        progress.close()

    return LLMVerifyStats(
        examined=run.examined,
        promoted=run.promoted,
        rejected=run.rejected,
        unchanged=run.examined - run.promoted - run.rejected,
        llm_calls=run.calls,
        parse_errors=run.parse_errors,
        backend_errors=run.backend_errors,
        missing_verdicts=run.missing,
        lost_rows=run.lost,
    )


__all__ = [
    "LLMVerifyStats",
    "verify_rows_with_llm",
]
