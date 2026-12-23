/** The marker of a place: the number of races inside a ring that shows their types. */
import { typeCounts, type ConcelhoGroup } from "./groups.ts";

const SVG = "http://www.w3.org/2000/svg";
const WIDTH = 5;
const GAP = 2;

export function ringSize(races: number): number {
  return Math.min(48, 28 + races * 2);
}

function shape(name: string, attributes: Record<string, string | number>): SVGElement {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, String(value));
  }
  return element;
}

export function buildRing(group: ConcelhoGroup): HTMLElement {
  const size = ringSize(group.events.length);
  const middle = size / 2;
  const radius = middle - 1 - WIDTH / 2;
  const around = 2 * Math.PI * radius;
  const counts = typeCounts(group.events);
  const gap = counts.length > 1 ? GAP : 0;
  const ring = shape("svg", {
    class: "race-ring",
    width: size,
    height: size,
    viewBox: `0 0 ${size} ${size}`,
    "aria-hidden": "true",
  });
  ring.append(shape("circle", { class: "face", cx: middle, cy: middle, r: middle }));
  let start = 0;
  for (const [code, count] of counts) {
    const length = (count / group.events.length) * around;
    ring.append(
      shape("circle", {
        class: `slice type-${code}`,
        cx: middle,
        cy: middle,
        r: radius,
        "stroke-width": WIDTH,
        "stroke-dasharray": `${Math.max(length - gap, 1)} ${around}`,
        "stroke-dashoffset": -start,
        transform: `rotate(-90 ${middle} ${middle})`,
      }),
    );
    start += length;
  }
  const label = shape("text", { x: middle, y: middle });
  label.textContent = String(group.events.length);
  ring.append(label);
  const holder = document.createElement("span");
  holder.append(ring);
  return holder;
}
