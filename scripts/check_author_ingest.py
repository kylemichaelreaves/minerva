#!/usr/bin/env python3
"""Verify a corpus author is fully wired for ingest (registry, manifest, rules).

Role: workflow
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections.abc import Iterable
from pathlib import Path

import chunk_granularity
import rule_fires
import work_slug_snapshot
from chunk_count_validation import (
    DEFAULT_DB,
    SNAPSHOT_PATH,
    build_snapshot,
    load_snapshot,
    snapshot_drift,
    validate_chunk_counts,
    validate_snapshot,
    write_snapshot,
)

from minerva import corpus_registry
from minerva.refs.rules.scripture_cite import verse_canon

REPO_ROOT = Path(__file__).resolve().parents[1]
RULES_DIR = REPO_ROOT / "src" / "minerva" / "refs" / "rules"
SPECS_DIR = RULES_DIR / "specs"
MANIFEST_PATH = REPO_ROOT / "data" / "authors" / "manifest.yaml"


def _load_manifest() -> dict:
    import yaml

    return yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))


def _rules_module_for_corpus(corpus_id: str, manifest: dict) -> str:
    for author in manifest.get("authors") or []:
        if author.get("corpus_id") == corpus_id:
            return author.get("rules_module") or corpus_id.replace("-", "_")
    return corpus_id


def _has_rules(corpus_id: str, manifest: dict) -> bool:
    mod = _rules_module_for_corpus(corpus_id, manifest)
    py_path = RULES_DIR / f"{mod}.py"
    yaml_path = SPECS_DIR / f"{mod}.yaml"
    if yaml_path.is_file():
        return True
    if not py_path.is_file():
        return False
    text = py_path.read_text(encoding="utf-8")
    return "RULES" in text or "rules" in text.lower()


def check_corpus(corpus_id: str, manifest: dict, ingest_ids: set[str]) -> list[str]:
    errors: list[str] = []
    corpus_ids = {c["id"] for c in manifest.get("corpora") or []}
    if corpus_id not in corpus_ids:
        errors.append(f"corpus {corpus_id!r} missing from manifest corpora")
    # Registry is the single source of truth for which IngestSources feed
    # a corpus — no hand-maintained corpus→ingest map to drift (issue #70).
    from minerva.ingest.registry import corpus_slugs_for_ingest_ids

    if corpus_id not in corpus_slugs_for_ingest_ids(ingest_ids):
        errors.append(f"corpus {corpus_id!r} has no IngestSource in ingest/registry")
    from minerva import author_ordering, corpus_registry

    if corpus_id not in {e.id for e in corpus_registry.CORPORA}:
        errors.append(f"corpus {corpus_id!r} missing from corpus_registry.CORPORA")
    author_names = [
        a["display_name"] for a in manifest.get("authors") or [] if a.get("corpus_id") == corpus_id
    ]
    if not author_names:
        errors.append(f"no manifest author row with corpus_id={corpus_id!r}")
    for name in author_names:
        if name not in author_ordering.AUTHOR_ORDINAL:
            errors.append(f"author {name!r} missing from AUTHOR_ORDINAL")
    if not _has_rules(corpus_id, manifest):
        mod = _rules_module_for_corpus(corpus_id, manifest)
        errors.append(
            f"no refs rules at rules/{mod}.py or rules/specs/{mod}.yaml "
            f"(scripture_cite may cover biblical corpora — add to SKIP_RULES if intentional)"
        )
    return errors


# Curated allowlist of corpora that intentionally ship NO per-corpus refs
# rules module: biblical hosts covered by scripture_cite, plus text-only
# reference targets (Homer, the Presocratics) that other authors cite but
# which have no outgoing rules of their own. A corpus that later grows a
# rules module must be REMOVED from here — the meta-check in main() flags
# a stale entry so this list can't silently rot (issue #70). It used to
# also list plato/aristotle/descartes/the tragedians, which have since
# grown real rules modules.
SKIP_RULES: frozenset[str] = frozenset(
    {
        "homer",
        "hebrew_mt",
        "septuagint",
        "new_testament",
        "vulgate",
        "luther_1912",
        "luther_1545",
        "kjv",
        "sacy",
        "quran",
        "presocratic",
    }
)


def validate_corpus_authors(conn: sqlite3.Connection) -> list[str]:
    """Every `works.author` must be claimed by exactly one corpus.

    Retrieval filters on `LOWER(works.author)` while every other layer
    speaks in corpus ids. Where the two diverge and nothing declares the
    mapping, the filter silently matches no rows: naming Marcus Aurelius
    or the Torah in chat scoped retrieval to zero chunks and the agent
    abstained, across 126,480 chunks of the corpus (#174).

    Checks both directions, because either one alone lets a corpus go
    dark — an author nobody claims is unreachable, and a declared author
    that does not exist is a typo waiting to do the same.
    """

    claimed: dict[str, list[str]] = {}
    for entry in corpus_registry.CORPORA:
        for author in corpus_registry.corpus_authors(entry.id):
            claimed.setdefault(author, []).append(entry.id)

    errs: list[str] = []
    for author, owners in sorted(claimed.items()):
        if len(owners) > 1:
            errs.append(f"author {author!r} claimed by several corpora: {sorted(owners)}")

    actual = {r[0] for r in conn.execute("SELECT DISTINCT LOWER(author) FROM works")}
    for author in sorted(actual - set(claimed)):
        errs.append(
            f"works.author {author!r} belongs to no corpus — retrieval scoped to "
            f"any corpus id will never match it. Add it to a corpus's `authors:` "
            f"in data/authors/manifest.yaml."
        )
    for author in sorted(set(claimed) - actual):
        owners = ", ".join(claimed[author])
        errs.append(f"corpus {owners} declares author {author!r}, which no work has")
    return errs


def _display_path(path: Path) -> str:
    """Repo-relative where possible, absolute otherwise.

    `Path.relative_to` raises on anything outside the repo, which turns an
    error message into a traceback exactly when something is misconfigured.
    """

    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _granularity_errors(
    conn: sqlite3.Connection | None,
    manifest: dict,
) -> list[str]:
    """Granularity gate (#176), in both environments.

    With a DB the live measurement is authoritative and the committed
    snapshot is additionally checked for staleness — without that, a
    fossilised file would let CI validate a state that no longer exists,
    which is exactly what #157 fixed for the count bands.

    ``conn`` is None in CI, where `data/index.sqlite` is gitignored and
    never built. Then the committed snapshot is all there is; it can
    still catch a new violation, because the operator's `make
    generate-authors` writes the new key into it while the reviewed
    ``known_coarse`` baseline in manifest.yaml stays untouched.
    """

    # Read the module attribute rather than relying on `load_snapshot`'s
    # default argument, which binds the path at definition time and so
    # cannot be redirected.
    snapshot_path = chunk_granularity.SNAPSHOT_PATH
    if not snapshot_path.is_file():
        return [
            f"no granularity snapshot at {_display_path(snapshot_path)} — "
            f"run `make generate-authors`"
        ]
    snapshot = chunk_granularity.load_snapshot(snapshot_path)
    errs = chunk_granularity.validate_snapshot(snapshot, manifest)
    if conn is not None:
        errs += chunk_granularity.snapshot_drift(conn, manifest, snapshot)
    return errs


def _slug_errors(conn: sqlite3.Connection | None) -> list[str]:
    """Work-slug gate (#602). Two different checks on two different machines.

    Locally the index is authoritative, so the committed table is compared
    against it and a newly ingested collision raises out of ``work_slug_table``.
    In CI there is no index, so all that is left is the table's internal
    consistency — which is still the property that matters, because it is what
    pins ``web/src/slug.ts`` to ``minerva.reader.slugs``. ``conn`` is ``None``
    there, mirroring :func:`_granularity_errors`.

    Takes an open connection rather than a path deliberately: ``main`` already
    holds one for exactly this branch, and opening a second from ``--db`` is a
    `pythonsecurity:*` connection-string sink that SonarCloud fails the build
    on (CONTRIBUTING, "Security findings in operator tooling"). Reusing the
    connection removes the sink instead of arguing with it, and is one fewer
    handle on the index besides.
    """

    from minerva.reader.slugs import SlugCollisionError, slug_snapshot_drift, validate_slug_snapshot

    if not work_slug_snapshot.SNAPSHOT_PATH.is_file():
        return [
            f"no work-slug snapshot at "
            f"{work_slug_snapshot.SNAPSHOT_PATH.relative_to(REPO_ROOT)} — run "
            f"`make generate-authors`"
        ]
    snapshot = work_slug_snapshot.load_snapshot()
    errors = validate_slug_snapshot(snapshot)
    if conn is None:
        return errors
    try:
        errors += slug_snapshot_drift(conn, snapshot)
    except SlugCollisionError as exc:
        errors.append(str(exc))
    return errors


def _verse_canon_errors(conn: sqlite3.Connection | None) -> list[str]:
    """Verse-canon gate (#519), shaped like :func:`_slug_errors`.

    The canon is read by the scripture rules at emit time, so unlike the
    other snapshots it is a runtime input, not only a gate fixture. Locally
    it is compared against the index's four Bibles; in CI, where there is
    no index, it only has to load and cover them.
    """

    if not verse_canon.CANON_PATH.is_file():
        return [
            f"no verse canon at {_display_path(verse_canon.CANON_PATH)} — run `make generate-authors`"
        ]
    canon = verse_canon.load_canon()
    missing = sorted(set(verse_canon.TARGET_BIBLES) - set(canon))
    errors = [f"verse canon has no entry for {a!r}" for a in missing]
    if conn is not None:
        errors += verse_canon.canon_drift(conn, canon)
    return errors


def _rule_fires_errors(conn: sqlite3.Connection | None, manifest: dict) -> list[str]:
    """Refs rules that match nothing, against the listed exceptions (#1015).

    ``conn`` is None in CI, where only the committed snapshot can be read."""

    path = rule_fires.SNAPSHOT_PATH
    if not path.is_file():
        return [f"no snapshot at {_display_path(path)} — {rule_fires.REGENERATE}"]
    snapshot = rule_fires.load_snapshot(path)
    authors = {a["display_name"] for a in manifest.get("authors") or []} | set(snapshot)
    errs = rule_fires.validate_snapshot(
        snapshot, manifest, rule_fires.compiled_rules(sorted(authors))
    )
    if conn is not None:
        errs += rule_fires.snapshot_drift(conn, snapshot)
    return errs


def _corpus_errors(corpus_id: str, manifest: dict, ingest_ids: set[str]) -> list[str]:
    """:func:`check_corpus`, with :data:`SKIP_RULES` applied."""

    errs = check_corpus(corpus_id, manifest, ingest_ids)
    if corpus_id not in SKIP_RULES:
        return errs
    # Suppress the "no refs rules" error for intentionally
    # rule-less corpora — but flag the skip entry itself as
    # stale if the corpus has since grown a rules module, so
    # SKIP_RULES stays honest (issue #70).
    if _has_rules(corpus_id, manifest):
        errs.append(
            f"corpus {corpus_id!r} is in SKIP_RULES but now has a rules "
            f"module — remove it from SKIP_RULES"
        )
        return errs
    return [e for e in errs if "refs rules" not in e]


def _report(groups: Iterable[tuple[str, list[str]]]) -> bool:
    """Print each group that has errors; return whether any did."""

    failed = False
    for label, errs in groups:
        if errs:
            failed = True
            print(f"{label}:")
            for e in errs:
                print(f"  - {e}")
    return failed


def _selected_corpora(args: argparse.Namespace, manifest: dict) -> list[str] | None:
    if args.all:
        return [c["id"] for c in manifest["corpora"]]
    if args.corpus:
        return [args.corpus]
    return None


def _write_snapshots(conn: sqlite3.Connection, manifest: dict) -> None:
    write_snapshot(build_snapshot(conn, manifest))
    chunk_granularity.write_snapshot(chunk_granularity.build_snapshot(conn, manifest))
    work_slug_snapshot.write_snapshot(work_slug_snapshot.build_snapshot(conn))
    verse_canon.write_canon(verse_canon.build_canon(conn))
    rule_fires.write_snapshot(rule_fires.build_snapshot(conn))


def _live_count_errors(
    conn: sqlite3.Connection, manifest: dict, corpus_ids: list[str]
) -> list[str]:
    errs = validate_chunk_counts(conn, manifest, corpus_ids=tuple(corpus_ids))
    errs += validate_corpus_authors(conn)
    if SNAPSHOT_PATH.is_file():
        errs += snapshot_drift(conn, manifest, load_snapshot())
    else:
        errs.append(
            f"no counts snapshot at "
            f"{SNAPSHOT_PATH.relative_to(REPO_ROOT)} — run "
            f"`make generate-authors`"
        )
    return errs


def _table_errors(conn: sqlite3.Connection | None, manifest: dict) -> list[tuple[str, list[str]]]:
    """The gates that run even with neither an index nor a counts snapshot."""

    return [
        ("work slugs", _slug_errors(conn)),
        ("verse canon", _verse_canon_errors(conn)),
        ("silent refs rules", _rule_fires_errors(conn, manifest)),
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", help="Check one corpus id")
    parser.add_argument("--all", action="store_true", help="Check every manifest corpus")
    parser.add_argument(
        "--db",
        default=None,
        help=(
            "Optional index.sqlite path for chunk-count range validation "
            f"(default when present: {DEFAULT_DB})"
        ),
    )
    parser.add_argument(
        "--skip-chunk-counts",
        action="store_true",
        help="Waive chunk-count validation entirely (prints that it did)",
    )
    parser.add_argument(
        "--write-chunk-counts",
        action="store_true",
        help=(
            "Regenerate the committed counts snapshot from the DB "
            f"({SNAPSHOT_PATH.name}); requires the index to exist"
        ),
    )
    args = parser.parse_args()
    if not MANIFEST_PATH.is_file():
        print(f"Missing {MANIFEST_PATH}", file=sys.stderr)
        return 1
    manifest = _load_manifest()
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from minerva.ingest.registry import INGEST_SOURCES

    ingest_ids = {s.id for s in INGEST_SOURCES}
    corpus_ids = _selected_corpora(args, manifest)
    if corpus_ids is None:
        parser.print_help()
        return 1

    failed = _report((cid, _corpus_errors(cid, manifest, ingest_ids)) for cid in corpus_ids)
    exit_code = 1 if failed else 0

    db_path = Path(args.db) if args.db else DEFAULT_DB

    if args.write_chunk_counts:
        if not db_path.is_file():
            print(f"cannot write counts: no DB at {db_path}", file=sys.stderr)
            return 1
        with sqlite3.connect(db_path) as conn:
            _write_snapshots(conn, manifest)
        print(f"wrote {SNAPSHOT_PATH.relative_to(REPO_ROOT)}")
        print(f"wrote {chunk_granularity.SNAPSHOT_PATH.relative_to(REPO_ROOT)}")
        print(f"wrote {work_slug_snapshot.SNAPSHOT_PATH.relative_to(REPO_ROOT)}")
        print(f"wrote {verse_canon.CANON_PATH.relative_to(REPO_ROOT)}")
        print(f"wrote {rule_fires.SNAPSHOT_PATH.relative_to(REPO_ROOT)}")
        return exit_code

    if args.skip_chunk_counts:
        # An explicit waiver, so say so — the whole point of #157 is that
        # a silent skip is indistinguishable from a passing check.
        print(
            "chunk counts + granularity: skipped (--skip-chunk-counts)",
            file=sys.stderr,
        )
        return exit_code

    if db_path.is_file():
        # Local: the index is authoritative. Check it against the bands,
        # and check the committed snapshot against it so the file CI
        # relies on can't quietly go stale.
        with sqlite3.connect(db_path) as conn:
            groups = [
                ("chunk counts", _live_count_errors(conn, manifest, corpus_ids)),
                ("chunk granularity", _granularity_errors(conn, manifest)),
                *_table_errors(conn, manifest),
            ]
    elif SNAPSHOT_PATH.is_file():
        # CI: `data/index.sqlite` is gitignored and never built here, so
        # the committed snapshot is the only thing to validate against.
        # This used to fall through to nothing at all (#157).
        print(f"chunk counts: no DB at {db_path}, using committed snapshot")
        groups = [
            ("chunk counts", validate_snapshot(load_snapshot(), manifest)),
            ("chunk granularity", _granularity_errors(None, manifest)),
            *_table_errors(None, manifest),
        ]
    else:
        exit_code = 1
        print(
            f"chunk counts: no DB at {db_path} and no snapshot at "
            f"{SNAPSHOT_PATH.relative_to(REPO_ROOT)} — nothing to validate "
            f"against. Run `make generate-authors`, or pass "
            f"--skip-chunk-counts to waive.",
            file=sys.stderr,
        )
        # Still run the work-slug check: it needs no index at all, only the
        # committed table, so letting it fall through here would be exactly
        # the silent skip #157 was about. The verse canon likewise.
        groups = _table_errors(None, manifest)

    return 1 if _report(groups) else exit_code


if __name__ == "__main__":
    raise SystemExit(main())
