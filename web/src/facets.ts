/** The number of races behind each option of a filter. */

type Counts = readonly { key: string; count: number }[] | undefined;

export function facetText(items: Counts, key: string): string {
  const found = items?.find((item) => item.key === key);
  return found === undefined ? "" : ` (${found.count})`;
}

/**
 * Whether an option would show no race. The counts follow every filter, also the one of the
 * option itself, so ask only while nothing of the same group is chosen.
 */
export function isEmptyOption(items: Counts, key: string): boolean {
  return items !== undefined && !items.some((item) => item.key === key && item.count > 0);
}
