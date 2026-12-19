import { For, createSignal, onSettled } from "solid-js";
import type { TargetLang } from "~/utils/types";
import { MobileSheet } from "~/components/shell/MobileSheet";
import { TargetLangToggle } from "~/Reader/components/TargetLangToggle";
import { STORAGE_KEYS, readString, writeString } from "~/utils/storage";

const SCALES = [
  { key: "s", label: "S", size: "16px" },
  { key: "m", label: "M", size: "18.5px" },
  { key: "l", label: "L", size: "20px" },
] as const;

export function ReaderMobileSettingsSheet(props: {
  open: boolean;
  target: TargetLang;
  onTarget: (t: TargetLang) => void;
  onClose: () => void;
}) {
  const [scale, setScale] = createSignal<(typeof SCALES)[number]["key"]>("m");

  onSettled(() => {
    const saved = readString(STORAGE_KEYS.readerTextScale);
    const match = SCALES.find((s) => s.key === saved);
    if (match) {
      setScale(match.key);
      document.documentElement.style.setProperty("--reader-text-size", match.size);
    }
  });

  function pickScale(item: (typeof SCALES)[number]) {
    setScale(item.key);
    writeString(STORAGE_KEYS.readerTextScale, item.key);
    document.documentElement.style.setProperty("--reader-text-size", item.size);
  }

  return (
    <MobileSheet open={props.open} title="Reader settings" onClose={props.onClose}>
      <section class="reader-settings-section">
        <h3>Translation language</h3>
        <TargetLangToggle
          variant="sheet"
          target={props.target}
          onTarget={props.onTarget}
        />
      </section>
      <section class="reader-settings-section">
        <h3>Text size</h3>
        <div class="reader-scale-toggle">
          <For each={SCALES}>
            {(s) => (
              <button
                type="button"
                class={["reader-scale-btn", { active: scale() === s.key }]}
                onClick={() => pickScale(s)}
              >
                {s.label}
              </button>
            )}
          </For>
        </div>
      </section>
    </MobileSheet>
  );
}
