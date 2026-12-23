-- 0045_drop_occurrence_renderings.sql
-- ════════════════════════════════════════════════════════════════════
-- Drop `occurrence_renderings` (0001, extended by 0005): the wording one
-- translation gives to one occurrence of a term (#953).
--
-- Nothing in production ever wrote to it. Its inserter was called only
-- from tests, `terms import` cannot fill it, and the live index held 0
-- rows. The Reader shows `term_renderings`, the per-translation wording of
-- a term, which stays.
--
-- Its four indexes go with the table.
-- ════════════════════════════════════════════════════════════════════

DROP TABLE IF EXISTS occurrence_renderings;
