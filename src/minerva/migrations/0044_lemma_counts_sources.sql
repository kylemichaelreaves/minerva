-- 0044_lemma_counts_sources.sql
-- ════════════════════════════════════════════════════════════════════
-- What `lemma_counts` was last built from (#548).
--
-- Every `terms lemmatize` rebuilt `lemma_counts` in full, however few
-- chunks it touched. One row per (author, work, chunk language) records
-- what that work looked like at the last build; a work whose row no longer
-- matches is stale and only it is rebuilt.
--
--   chunks         lemmatized chunks
--   tokens         SUM(chunk_lemma_state.token_count)
--   lemmatized_at  MAX(chunk_lemma_state.lemmatized_at)
--
-- Written in the same transaction as `lemma_counts`. Left empty here: an
-- empty table means "never recorded", and the next rebuild is a full one.
-- ════════════════════════════════════════════════════════════════════

CREATE TABLE lemma_counts_sources (
    author         TEXT NOT NULL,
    work           TEXT NOT NULL,
    lang           TEXT NOT NULL,
    chunks         INTEGER NOT NULL,
    tokens         INTEGER NOT NULL,
    lemmatized_at  TEXT NOT NULL,
    PRIMARY KEY (author, work, lang)
);
