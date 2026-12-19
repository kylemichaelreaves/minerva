// F2 unified-rail filter UI. Top-down: Scope segmented control →
// applied-filters card (chips + reset) → Work checkbox list with
// search + "+N more" → Case → Number → Gender (prose lock-state when
// single-valued) → Surface form chips with "+N more".

import { For, Show, createMemo, createSignal } from "solid-js";
import type { ConcScope, LemmaDetailResponse } from "~/api/concordanceApi";
import {
  abbrevWork,
  caseLabelFor,
  CASES_ORDER,
  GENDER_LABEL,
  formatGenderShare,
  GENDERS_ORDER,
  lockedGender,
  numberLabelFor,
  NUMBERS_ORDER,
  sortBucketsByOrder,
} from "~/Concordance/constants";
import { FilterChipGroup } from "~/Concordance/components/FilterChipGroup";
import type { FilterChip } from "~/Concordance/activeFilters";
import { RemovableChip } from "~/Concordance/components/RemovableChip";
import { SearchField } from "~/Concordance/components/SearchField";

const WORK_CAP = 8;
const SURFACE_CAP = 6;

export function FilterRail(props: {
  data: LemmaDetailResponse;
  scope: ConcScope;
  scopeAuthors?: string[];
  scopeWorks?: string[];
  caseFilter?: string;
  numberFilter?: string;
  surface?: string;
  onSetScope: (patch: { scope: ConcScope; scopeAuthors?: string[]; scopeWorks?: string[] }) => void;
  onSetCase: (v: string | undefined) => void;
  onSetNumber: (v: string | undefined) => void;
  onSetSurface: (v: string | undefined) => void;
  /** Toggle one work in the multi-select scope (add if absent, remove
   *  if present). */
  onToggleWork: (w: string) => void;
  /** Clear ALL selected works. */
  onClearWorks: () => void;
  /** The applied-filters card's pills. The page derives them, so its
   *  reset and its mobile badge read the same list (#902). */
  pills: FilterChip[];
  onResetAll: () => void;
}) {
  // Morphology abbreviations are language-specific: German uses Akk/Vok,
  // Greek & Latin the classical Acc/Voc (+ a dual number). Drive both
  // off the response's ``lang`` so the detail rail matches the data.
  const caseLabel = createMemo(() => caseLabelFor(props.data.lang));
  const numberLabel = createMemo(() => numberLabelFor(props.data.lang));

  const orderedCases = createMemo(() => sortBucketsByOrder(props.data.case_breakdown, CASES_ORDER));
  const orderedNumbers = createMemo(() =>
    sortBucketsByOrder(props.data.number_breakdown, NUMBERS_ORDER),
  );
  const orderedGenders = createMemo(() =>
    sortBucketsByOrder(props.data.gender_breakdown, GENDERS_ORDER),
  );

  /** The lemma's dominant gender, when it has one — see `lockedGender`
   *  in the Concordance constants for the threshold, and for why it
   *  must be computed over the **raw** buckets rather than
   *  `orderedGenders()`: reading the canonically-sorted list scored
   *  whichever of Masc/Fem/Neut came first against the threshold, so
   *  this rail showed a multi-gender chooser while the identity card
   *  beside it reported a locked gender (#507). */
  const locked = createMemo(() => lockedGender(props.data.gender_breakdown));

  /** Fast membership test for the checkbox `.on` state + applied pills. */
  const selectedWorks = createMemo(() => new Set(props.scopeWorks ?? []));

  /** The one selected work. Only read where `selectedWorks().size === 1`,
   *  so joining the set yields exactly that work — the same value as
   *  `scopeWorks[0]`, duplicates included. */
  const soleWork = () => [...selectedWorks()].join("");

  /** Author segment label: one author → its name; multiple → "N
   *  authors"; none → the "Author" prompt. */
  const authorLabel = createMemo(() => {
    const [first, ...rest] = props.scopeAuthors ?? [];
    if (first === undefined) return "Author";
    if (rest.length === 0) return first;
    return `${rest.length + 1} authors`;
  });

  const [workSearch, setWorkSearch] = createSignal("");
  const [workExpanded, setWorkExpanded] = createSignal(false);
  const [surfaceExpanded, setSurfaceExpanded] = createSignal(false);

  /** Work list, filtered by the in-rail search field. Substring match
   *  on the displayed work title (post-abbreviation). */
  const visibleWorks = createMemo(() => {
    const all = props.data.work_breakdown;
    const q = workSearch().trim().toLowerCase();
    const filtered = q
      ? all.filter(
          (b) => abbrevWork(b.value).toLowerCase().includes(q) || b.value.toLowerCase().includes(q),
        )
      : all;
    return workExpanded() || q ? filtered : filtered.slice(0, WORK_CAP);
  });
  const workOverflow = createMemo(() => props.data.work_breakdown.length - WORK_CAP);

  const visibleSurfaces = createMemo(() =>
    surfaceExpanded()
      ? props.data.surface_breakdown
      : props.data.surface_breakdown.slice(0, SURFACE_CAP),
  );
  const surfaceOverflow = createMemo(() => props.data.surface_breakdown.length - SURFACE_CAP);

  return (
    <div class="filter-rail">
      {/* Scope segmented control sits at the top — replaces the header
          pill duplicate on F2's LIVE design. The Author/Work segments
          are only active when we already have a value for them; the
          ScopePillDetail in the page header still drives the user into
          those scopes via keyboard shortcuts and the work-list. */}
      <div class="fr-group">
        <div class="fr-label">
          <span>Scope</span>
        </div>
        <div class="fr-scope">
          <button
            type="button"
            class={["seg", { on: props.scope === "corpus" }]}
            aria-pressed={props.scope === "corpus" ? "true" : "false"}
            onClick={() => {
              if (props.scope !== "corpus") {
                props.onSetScope({
                  scope: "corpus",
                  scopeAuthors: undefined,
                  scopeWorks: undefined,
                });
              }
            }}
          >
            Corpus
          </button>
          <button
            type="button"
            class={["seg", { on: props.scope === "author" }]}
            aria-pressed={props.scope === "author" ? "true" : "false"}
            onClick={() => {
              // Only navigable when we already have an author to scope
              // to — the work-list click below sets one, as does the
              // index page when the user clicks a lemma from an author
              // scope. Otherwise the segment is a no-op (cursor stays
              // pointer so the click target is still discoverable).
              if (props.scope !== "author" && props.scopeAuthors?.length) {
                props.onSetScope({ scope: "author" });
              }
            }}
          >
            {authorLabel()}
          </button>
          <button
            type="button"
            class={["seg", { on: props.scope === "work" }]}
            aria-pressed={props.scope === "work" ? "true" : "false"}
            onClick={() => {
              if (props.scope !== "work" && selectedWorks().size > 0) {
                props.onSetScope({ scope: "work" });
              }
            }}
          >
            {selectedWorks().size === 0
              ? "Work"
              : selectedWorks().size === 1
                ? abbrevWork(soleWork())
                : `${selectedWorks().size} works`}
          </button>
        </div>
      </div>

      <Show when={props.pills.length > 0}>
        <div class="applied-filters">
          <div class="hd">
            <span>
              {props.pills.length} filter{props.pills.length === 1 ? "" : "s"} applied
            </span>
            <button type="button" class="reset" onClick={() => props.onResetAll()}>
              ↺ reset
            </button>
          </div>
          <div class="pills">
            <For each={props.pills}>
              {(p) => <RemovableChip k={p.k} v={p.v} italic={p.italic} onRemove={p.onRemove} />}
            </For>
          </div>
        </div>
      </Show>

      <Show when={props.data.work_breakdown.length > 0}>
        <div class="fr-group">
          <div class="fr-label">
            <span>
              Work
              <Show when={selectedWorks().size > 0}>
                <span class="applied">
                  ·{" "}
                  {selectedWorks().size === 1
                    ? abbrevWork(soleWork())
                    : `${selectedWorks().size} selected`}
                </span>
              </Show>
            </span>
            <Show when={selectedWorks().size > 0}>
              <button type="button" class="clr" onClick={() => props.onClearWorks()}>
                clear
              </button>
            </Show>
          </div>
          <Show when={props.data.work_breakdown.length > WORK_CAP}>
            <SearchField
              class="fr-search"
              placeholder="Find work…"
              value={workSearch()}
              onInput={setWorkSearch}
            />
          </Show>
          <For each={visibleWorks()}>
            {(b) => (
              <button
                type="button"
                class={["fr-check", { on: selectedWorks().has(b.value) }]}
                aria-pressed={selectedWorks().has(b.value) ? "true" : "false"}
                onClick={() => props.onToggleWork(b.value)}
                title={b.value}
              >
                <span class="box" />
                <span>{abbrevWork(b.value)}</span>
                <span class="ct">{b.count.toLocaleString()}</span>
              </button>
            )}
          </For>
          <Show when={!workExpanded() && !workSearch() && workOverflow() > 0}>
            <button type="button" class="fr-more" onClick={() => setWorkExpanded(true)}>
              + {workOverflow()} more work{workOverflow() === 1 ? "" : "s"} ▾
            </button>
          </Show>
        </div>
      </Show>

      <Show when={orderedCases().length > 0}>
        <FilterChipGroup
          label="Case"
          applied={
            props.caseFilter ? (caseLabel()[props.caseFilter] ?? props.caseFilter) : undefined
          }
          onClear={() => props.onSetCase(undefined)}
          buckets={orderedCases()}
          selected={props.caseFilter}
          labelFor={(v) => caseLabel()[v] ?? v}
          titleFor={(b) => `${b.count.toLocaleString()} occurrence${b.count === 1 ? "" : "s"}`}
          onToggle={props.onSetCase}
        />
      </Show>

      <Show when={orderedNumbers().length > 0}>
        <FilterChipGroup
          label="Number"
          applied={
            props.numberFilter
              ? (numberLabel()[props.numberFilter] ?? props.numberFilter)
              : undefined
          }
          onClear={() => props.onSetNumber(undefined)}
          buckets={orderedNumbers()}
          selected={props.numberFilter}
          labelFor={(v) => numberLabel()[v] ?? v}
          titleFor={(b) => b.count.toLocaleString()}
          onToggle={props.onSetNumber}
        />
      </Show>

      <Show when={orderedGenders().length > 0}>
        <div class="fr-group">
          <div class="fr-label">
            <span>Gender</span>
          </div>
          <Show
            when={locked()}
            fallback={
              <div class="fr-opts">
                <For each={orderedGenders()}>
                  {(b) => (
                    <span class="fr-opt muted" title={b.count.toLocaleString()}>
                      {GENDER_LABEL[b.value] ?? b.value}
                    </span>
                  )}
                </For>
              </div>
            }
          >
            {/* Dominant gender — render as prose. The lemma identity
                card carries this fact too; the rail slot stays so the
                IA doesn't shift between lemmas. The measured share is
                reported rather than "single attested", which overstated
                the >95% case — and that case is most of them. */}
            {(l) => (
              <div class="fr-locked">
                <span>
                  <b>{GENDER_LABEL[l().value] ?? l().value}</b> only —{" "}
                  {formatGenderShare(l().share)} of attested forms for this lemma.
                </span>
              </div>
            )}
          </Show>
        </div>
      </Show>

      <Show when={props.data.surface_breakdown.length > 0}>
        <FilterChipGroup
          label="Surface form"
          applied={props.surface}
          onClear={() => props.onSetSurface(undefined)}
          buckets={visibleSurfaces()}
          selected={props.surface}
          labelFor={(v) => v}
          titleFor={(b) => b.count.toLocaleString()}
          onToggle={props.onSetSurface}
        >
          <Show when={!surfaceExpanded() && surfaceOverflow() > 0}>
            <button type="button" class="fr-more" onClick={() => setSurfaceExpanded(true)}>
              + {surfaceOverflow()} more form{surfaceOverflow() === 1 ? "" : "s"} ▾
            </button>
          </Show>
        </FilterChipGroup>
      </Show>
    </div>
  );
}
