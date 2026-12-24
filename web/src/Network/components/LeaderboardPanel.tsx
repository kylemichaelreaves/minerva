import { For, createMemo } from "solid-js";
import type { TopWorkRow } from "~/api/networkApi";
import { logWeight } from "~/Network/components/arcLayout";
import { NetPanel } from "~/Network/components/NetPanel";

export function LeaderboardPanel(props: {
  rows: TopWorkRow[];
  onOpen: (author: string, work: string) => void;
}) {
  return (
    <NetPanel
      panel="leaderboard"
      title="Top-cited works"
      question="What does everyone keep coming back to?"
    >
        <div class="net-leader-wrap">
          <div class="net-leader-rows">
            <For each={props.rows}>
              {(row, i) => (
                <button
                  type="button"
                  class="net-leader-row"
                  onClick={() => props.onOpen(row.author, row.work)}
                >
                  <div class="rk">{String(i() + 1).padStart(2, "0")}</div>
                  <div class="work">
                    {row.work}
                    <span class="auth">{row.author}</span>
                  </div>
                  <div class="spark">
                    <LeaderboardSparkline n={row.n} max={props.rows[0]?.n ?? row.n} />
                  </div>
                  <div class="cnt">{row.n.toLocaleString()}</div>
                </button>
              )}
            </For>
          </div>
        </div>
    </NetPanel>
  );
}

/* Simple bar — the design's century sparkline needs century-bucket
   data the index doesn't track yet. A log-scaled fill bar communicates
   the same "this is much bigger than #10" relationship faithfully. */
function LeaderboardSparkline(props: { n: number; max: number }) {
  const sw = 80;
  const sh = 12;
  const w = createMemo(() =>
    Math.max(
      2,
      // The shared weight (#895). Its own guard here, `max(2, max)`, left a
      // one-citation leader's bar 63% full.
      logWeight(props.n, props.max) * sw,
    ),
  );
  return (
    <svg aria-hidden="true" width={sw} height={sh} viewBox={`0 0 ${sw} ${sh}`} style={{ display: "block" }}>
      <rect x={0} y={0} width={sw} height={sh - 2} fill="var(--paper-edge)" />
      <rect
        x={0}
        y={0}
        width={w()}
        height={sh - 2}
        fill="var(--net-navy)"
        fill-opacity={0.7}
      />
      <line
        x1={0}
        x2={sw}
        y1={sh - 1}
        y2={sh - 1}
        stroke="var(--rule)"
        stroke-width={0.5}
      />
    </svg>
  );
}
