// The Concordance's search box: a ⌕ icon and a bare input inside a bordered
// container. The filter bar's lemma search and the filter rail's work and
// surface finders were two copies with identical input rules (#893). Each
// keeps its own container class for its size and spacing.

export function SearchField(props: {
  /** The container's own class: `fbar-search` or `fr-search`. */
  class: string;
  placeholder: string;
  value: string;
  onInput: (value: string) => void;
  onKeyDown?: (e: KeyboardEvent) => void;
  onBlur?: () => void;
}) {
  return (
    <span class={["conc-search", props.class]}>
      <span class="ico">⌕</span>
      <input
        type="text"
        placeholder={props.placeholder}
        value={props.value}
        onInput={(e) => props.onInput(e.currentTarget.value)}
        onKeyDown={(e) => props.onKeyDown?.(e)}
        onBlur={() => props.onBlur?.()}
      />
    </span>
  );
}
