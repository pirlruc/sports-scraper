/** Region chips fit the map without a geocoder. */
export function regionBounds(region: string): [[number, number], [number, number]] {
  if (region === "madeira") {
    return [
      [32.6, -17.3],
      [32.9, -16.6],
    ];
  }
  if (region === "azores") {
    return [
      [36.9, -31.3],
      [39.8, -25.0],
    ];
  }
  return [
    [36.9, -9.5],
    [42.2, -6.2],
  ];
}

export function placedEvents<T extends { latitude?: number | null; longitude?: number | null }>(
  events: T[],
): { placed: T[]; missing: number } {
  const placed = events.filter((event) => event.latitude != null && event.longitude != null);
  return { placed, missing: events.length - placed.length };
}
