-- 0043_xref_judge_model.sql
-- ════════════════════════════════════════════════════════════════════
-- Which model gave a cross-reference its LLM verdict (#1037).
--
-- `source_method = 'rule+embed+llm'` says a model judged the row, and
-- `curated_by` / `curated_at` (0039) say who decided it last and when, but
-- not which model. Verdicts from two models could not be told apart.
--
--   judge_model  the backend's model id, e.g. 'claude-sonnet-5-6'
--                NULL = no LLM verdict, or one that predates this column
--
-- No backfill: `--llm-model` and `LLM_MODEL` override the default, so the
-- date of a verdict does not say which model gave it. A later human
-- decision leaves the value alone, as it does `source_method`.
-- ════════════════════════════════════════════════════════════════════

ALTER TABLE cross_references ADD COLUMN judge_model TEXT;
