export const VERIFICATION_METHODS = [
  "manual",
  "rule_strong",
  "rule+embed",
  "rule+embed+llm",
  "rule_weak",
] as const;

export type VerificationMethod = (typeof VERIFICATION_METHODS)[number];

/** "Verified": a curator stamp, or a multi-strategy consensus. Together with
 *  `UNVERIFIED_METHODS` this partitions `VERIFICATION_METHODS`, so the
 *  desktop panel and the mobile coverage drilldown group the same way (#896). */
export const VERIFIED_METHODS: readonly VerificationMethod[] = [
  "manual",
  "rule_strong",
  "rule+embed+llm",
];

/** "Unverified": a single, weaker strategy still pending review. */
export const UNVERIFIED_METHODS: readonly VerificationMethod[] = ["rule+embed", "rule_weak"];

/** A row's count over a group of methods. */
export function sumMethods(
  parts: Readonly<Record<VerificationMethod, number>>,
  methods: readonly VerificationMethod[],
): number {
  return methods.reduce((n, m) => n + parts[m], 0);
}

export const CORPUS_BUCKETS: { key: string; label: string }[] = [
  { key: "scrip", label: "Scripture" },
  { key: "class", label: "Classical" },
  { key: "med", label: "Medieval" },
  { key: "em", label: "Early Modern" },
  { key: "mod", label: "Modern" },
];

export const SOURCE_METHODS = [...VERIFICATION_METHODS];

/** The confidence-floor chip label, shared by the desktop header and
 *  the mobile filters bar. It was four byte-identical lines in both
 *  (#507) — the kind of duplication that lets one surface drift from
 *  the other while both claim to render the same filter state.
 *
 *  `undefined` means "no explicit floor", which the API treats as 0.8;
 *  a floor of exactly 0 is a real value and renders as such rather
 *  than falling back. One decimal below 1, none at or above it. */
export function confLabel(minConfidence: number | undefined): string {
  if (minConfidence === undefined) return "≥0.8";
  return `≥${minConfidence.toFixed(minConfidence >= 1 ? 0 : 1)}`;
}
