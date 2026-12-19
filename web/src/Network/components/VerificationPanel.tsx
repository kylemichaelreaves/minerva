import { For } from "solid-js";
import type { VerificationRow } from "~/api/networkApi";
import { NetPanel } from "~/Network/components/NetPanel";
import { VERIFICATION_METHODS } from "~/Network/constants";

/** One shade per method, in `VERIFICATION_METHODS` order. */
const COLORS = [
  "var(--net-navy)",
  "color-mix(in oklab, var(--net-navy) 70%, var(--paper))",
  "color-mix(in oklab, var(--net-navy) 45%, var(--paper))",
  "color-mix(in oklab, var(--net-navy) 22%, var(--paper))",
  "var(--paper-edge)",
];

export function VerificationPanel(props: { rows: VerificationRow[] }) {
  return (
    <NetPanel
      panel="verification"
      title="Verification coverage"
      question="How sure are we — per author?"
    >
        <div class="net-verif-wrap">
          <div class="net-verif-legend">
            <For each={VERIFICATION_METHODS}>
              {(k, i) => (
                <span>
                  <i style={{ background: COLORS[i()] }} />
                  {k}
                </span>
              )}
            </For>
          </div>
          <div class="net-verif-rows">
            <For each={props.rows}>
              {(row) => {
                const total = row.total || 1;
                return (
                  <div class="net-verif-row">
                    <div class="name" title={row.author}>
                      {row.author}
                    </div>
                    <div class="net-verif-bar">
                      <For each={VERIFICATION_METHODS}>
                        {(k, i) => {
                          // Every method is a key: the backend fills all five
                          // with `.get(m, 0)` (network_queries.py), so no
                          // guard is needed here (#896).
                          const v = row.parts[k] / total;
                          return (
                            <span
                              style={{
                                width: `${(v * 100).toFixed(2)}%`,
                                background: COLORS[i()],
                              }}
                              title={`${k}: ${row.parts[k].toLocaleString()}`}
                            />
                          );
                        }}
                      </For>
                    </div>
                    <div class="total">{row.total.toLocaleString()}</div>
                  </div>
                );
              }}
            </For>
          </div>
        </div>
    </NetPanel>
  );
}

