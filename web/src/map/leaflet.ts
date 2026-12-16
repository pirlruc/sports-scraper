import L from "leaflet";

import type { EventSummary } from "../api/client.ts";

export function mountLeaflet(
  element: HTMLElement | null,
  events: EventSummary[],
  bounds: [[number, number], [number, number]],
): () => void {
  if (element === null) {
    return () => undefined;
  }
  let map: ReturnType<typeof L.map> | undefined;
  try {
    map = L.map(element);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap",
    }).addTo(map);
    for (const event of events) {
      if (event.latitude != null && event.longitude != null) {
        L.marker([event.latitude, event.longitude]).addTo(map);
      }
    }
    map.fitBounds(bounds);
    const created = map;
    return () => {
      created.remove();
    };
  } catch {
    map?.remove();
    return () => undefined;
  }
}
