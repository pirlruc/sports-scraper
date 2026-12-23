/** The Leaflet map. It is created once; the races live in a layer that is replaced on its own. */
import L from "leaflet";

import { formatDate } from "../format.ts";
import { eventTypeLabel, t } from "../i18n/catalog.ts";
import type { ConcelhoGroup } from "./groups.ts";
import { buildRing, ringSize } from "./ring.ts";

type Bounds = [[number, number], [number, number]];

const POPUP_ROWS = 8;
const FOCUS_ZOOM = 11;

export interface RaceMap {
  show: (groups: readonly ConcelhoGroup[]) => void;
  fit: (bounds: Bounds) => void;
  focus: (key: string) => void;
  remove: () => void;
}

function isPlainClick(event: MouseEvent): boolean {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

function buildPopup(group: ConcelhoGroup, onOpen: (path: string) => void): HTMLElement {
  const wrap = document.createElement("div");
  const heading = document.createElement("strong");
  heading.textContent = `${group.name} (${group.events.length})`;
  const list = document.createElement("ul");
  for (const event of group.events.slice(0, POPUP_ROWS)) {
    const path = `/events/${encodeURIComponent(event.slug)}`;
    const link = document.createElement("a");
    link.href = path;
    link.textContent = event.name;
    link.addEventListener("click", (click) => {
      if (isPlainClick(click)) {
        click.preventDefault();
        onOpen(path);
      }
    });
    const item = document.createElement("li");
    const dot = document.createElement("span");
    dot.className = `race-dot type-${event.event_type}`;
    item.append(
      dot,
      link,
      ` · ${eventTypeLabel(event.event_type)} · ${formatDate(event.start_date)}`,
    );
    list.append(item);
  }
  wrap.append(heading, list);
  if (group.events.length > POPUP_ROWS) {
    const rest = document.createElement("p");
    rest.textContent = `+ ${group.events.length - POPUP_ROWS} ${t("moreRaces")}`;
    wrap.append(rest);
  }
  return wrap;
}

export function createRaceMap(element: HTMLElement, onOpen: (path: string) => void): RaceMap {
  const map = L.map(element);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    maxZoom: 19,
  }).addTo(map);
  const layer = L.layerGroup().addTo(map);
  const markers = new Map<string, L.Marker>();
  return {
    show(groups) {
      layer.clearLayers();
      markers.clear();
      for (const group of groups) {
        const size = ringSize(group.events.length);
        const marker = L.marker([group.latitude, group.longitude], {
          icon: L.divIcon({ html: buildRing(group), className: "", iconSize: [size, size] }),
          // The buttons below the map open the same places with the keyboard.
          keyboard: false,
        });
        marker.bindPopup(() => buildPopup(group, onOpen));
        marker.addTo(layer);
        markers.set(group.key, marker);
      }
    },
    fit(bounds) {
      map.fitBounds(bounds);
    },
    focus(key) {
      const marker = markers.get(key);
      if (marker) {
        map.setView(marker.getLatLng(), Math.max(map.getZoom(), FOCUS_ZOOM));
        marker.openPopup();
      }
    },
    remove() {
      map.remove();
    },
  };
}
