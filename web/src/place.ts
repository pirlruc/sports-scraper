/** Names of places and distances as a visitor reads them. */

import { regionLabel, t } from "./i18n/catalog.ts";

interface Place {
  municipality: string;
  district: string;
  region: string;
}

/** Join the known parts without repeating one, as in "Lisboa · Lisboa" or "Ilha da Madeira · Madeira". */
export function placeText({ municipality, district, region }: Place): string {
  const parts: string[] = [];
  for (const part of [municipality, district, region === "mainland" ? "" : regionLabel(region)]) {
    if (part && !parts.some((known) => known === part || (known === district && known.endsWith(part)))) {
      parts.push(part);
    }
  }
  return parts.join(" · ") || t("placeUnknown");
}

/** Sources write "0.5 km". Portuguese uses a comma. */
export function distanceName(name: string): string {
  return name.replace(/(\d)\.(\d+\s*km)/gi, "$1,$2");
}
