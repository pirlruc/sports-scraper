/**
 * The map asks openstreetmap.org for its tiles, which tells that site the reader's address. It
 * waits for a click, also on a shared map link. The click counts until the page reloads: it is
 * kept in memory and nowhere else (WEB-DATA-001).
 */
let allowed = false;

export function mapAllowed(): boolean {
  return allowed;
}

export function allowMap(): void {
  allowed = true;
}
