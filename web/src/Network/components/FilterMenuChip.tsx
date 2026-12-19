import { For, Show, createMemo } from "solid-js";
import { createDisclosure } from "~/hooks/createDisclosure";

export function FilterMenuChip(props: {
  label: string;
  value: string;
  active: boolean;
  options: { key: string; label: string }[];
  selected: string[];
  onToggle: (key: string) => void;
  onClear: () => void;
}) {
  let wrapEl: HTMLDivElement | undefined;
  let triggerEl: HTMLButtonElement | undefined;
  const { open, toggle } = createDisclosure({
    root: () => wrapEl,
    trigger: () => triggerEl,
  });

  const selectedSet = createMemo(() => new Set(props.selected));

  return (
    <div class="net-chip-wrap" ref={wrapEl}>
      <button
        ref={triggerEl}
        class={["net-chip", { active: props.active }]}
        aria-haspopup="menu"
        aria-expanded={open() ? "true" : "false"}
        onClick={toggle}
        title={`${props.label} filter`}
      >
        <span class="lbl">{props.label}</span>
        <span class="val">{props.value}</span>
        <span class="caret">▾</span>
      </button>
      <Show when={open()}>
        <div class="net-menu">
          <div class="net-menu-head">
            <span>{props.label}</span>
            <Show when={props.selected.length > 0}>
              <button onClick={() => props.onClear()}>Clear</button>
            </Show>
          </div>
          <div class="net-menu-list" role="menu" aria-label={`${props.label} filter`}>
            <For
              each={props.options}
              fallback={
                <div
                  style={{
                    padding: "8px 10px",
                    color: "var(--ink-mute)",
                    "font-size": "11px",
                  }}
                >
                  No options.
                </div>
              }
            >
              {(opt) => {
                const on = () => selectedSet().has(opt.key);
                return (
                  <button
                    role="menuitemcheckbox"
                    aria-checked={on() ? "true" : "false"}
                    class={["net-menu-item", { on: on() }]}
                    onClick={() => props.onToggle(opt.key)}
                  >
                    <span class="mark" aria-hidden="true">
                      {on() ? "✓" : " "}
                    </span>
                    <span>{opt.label}</span>
                    <span class="hint" />
                  </button>
                );
              }}
            </For>
          </div>
        </div>
      </Show>
    </div>
  );
}

/* ============================================================
   Header
   ============================================================ */
