import L from "leaflet";
import type { EventSummary } from "../api/client.ts";
import { groupByMunicipality } from "./groups.ts";

function buildPopupNode(title: string, events: readonly { slug: string; name: string }[]): HTMLElement {
  const wrap = document.createElement("div");
  const heading = document.createElement("strong");
  heading.textContent = `${title} (${events.length})`;
  wrap.append(heading);
  const list = document.createElement("ul");
  for (const event of events.slice(0, 8)) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `/events/${encodeURIComponent(event.slug)}`;
    link.textContent = event.name;
    item.append(link);
    list.append(item);
  }
  wrap.append(list);
  return wrap;
}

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
    const { groups } = groupByMunicipality(events);
    for (const group of groups) {
      const placed = group.events.filter((e) => e.latitude != null && e.longitude != null);
      if (placed.length === 0) {
        continue;
      }
      const lat = placed.reduce((sum, e) => sum + (e.latitude ?? 0), 0) / placed.length;
      const lon = placed.reduce((sum, e) => sum + (e.longitude ?? 0), 0) / placed.length;
      const marker = L.circleMarker([lat, lon], {
        radius: Math.min(20, 8 + placed.length * 2),
        color: "#065f46",
        fillColor: "#047857",
        fillOpacity: 0.85,
      }).addTo(map);
      marker.bindPopup(buildPopupNode(group.name, placed));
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
