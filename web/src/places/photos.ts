/** One photo per municipality, from Wikimedia Commons. api/scripts/make_place_images.py makes them. */
import names from "./photos.json" with { type: "json" };

export interface PhotoCredit {
  municipality: string;
  title: string;
  author: string;
  licence: string;
  licence_url: string;
  source: string;
}

/** The size of every file. The page keeps this room before a photo arrives. */
export const PHOTO_WIDTH = 480;
export const PHOTO_HEIGHT = 320;

const known: ReadonlySet<string> = new Set(names);

/** The file name of a municipality: "Lagoa (Açores)" is "lagoa-acores". */
export function placeSlug(municipality: string): string {
  return municipality
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

/** The photo of a municipality, or nothing when the town is unknown or has none. */
export function placePhoto(municipality: string): string | null {
  const slug = placeSlug(municipality);
  return known.has(slug) ? `/places/${slug}.webp` : null;
}

/** Who took the photos. The list is large, so a page asks for it only when it shows it. */
export async function photoCredits(): Promise<PhotoCredit[]> {
  const { default: credits } = await import("./credits.json", { with: { type: "json" } });
  return credits;
}
