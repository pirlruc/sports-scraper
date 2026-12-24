/** Names of places and distances as a visitor reads them. */

import { regionLabel, t } from "./i18n/catalog.ts";

interface Place {
  locality?: string;
  municipality: string;
  district: string;
  region: string;
}

/** Join the known parts without repeating one, as in "Lisboa · Lisboa" or "Ilha da Madeira · Madeira". */
export function placeText({ locality, municipality, district, region }: Place): string {
  const parts: string[] = [];
  for (const part of [municipality, district, region === "mainland" ? "" : regionLabel(region)]) {
    if (
      part &&
      !parts.some((known) => known === part || (known === district && known.endsWith(part)))
    ) {
      parts.push(part);
    }
  }
  const town = parts.join(" · ");
  return withVillage(town, locality === municipality ? "" : locality) || t("placeUnknown");
}

/** "Santa Cita, Tomar · Santarém" */
function withVillage(town: string, village: string | undefined): string {
  return [village, town].filter(Boolean).join(", ");
}

/** Sources write "0.5 km". Portuguese uses a comma. */
export function distanceName(name: string): string {
  return name.replace(/(\d)\.(\d+\s*km)/gi, "$1,$2");
}

/** The 18 districts of the mainland and the two autonomous regions, as the catalog names them. */
export const DISTRICTS = [
  "Aveiro",
  "Beja",
  "Braga",
  "Bragança",
  "Castelo Branco",
  "Coimbra",
  "Évora",
  "Faro",
  "Guarda",
  "Leiria",
  "Lisboa",
  "Portalegre",
  "Porto",
  "Santarém",
  "Setúbal",
  "Viana do Castelo",
  "Vila Real",
  "Viseu",
  "Madeira",
  "Açores",
] as const;

const MADEIRA = new Set(["Ilha da Madeira", "Ilha do Porto Santo", "Madeira"]);

/** The district list entry and region for a town's district. Island districts are named after their island. */
export function districtRegion(district: string): {
  district: string;
  region: "mainland" | "madeira" | "azores";
} {
  if (MADEIRA.has(district)) {
    return { district: "Madeira", region: "madeira" };
  }
  if (district.startsWith("Ilha") || district === "Açores") {
    return { district: "Açores", region: "azores" };
  }
  return { district, region: "mainland" };
}
