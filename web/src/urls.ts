/** Sanitize external URLs so only http(s) links are rendered in href attributes. */

export function safeHref(raw: string | null | undefined): string | null {
  if (!raw) {
    return null;
  }
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.href;
    }
    return null;
  } catch {
    return null;
  }
}

/** The address of a race page. The slug comes from the API, so it is encoded. */
export function eventPath(slug: string, ...rest: readonly string[]): string {
  return ["/events", encodeURIComponent(slug), ...rest].join("/");
}

/** A calendar file: an http(s) address from the API, or a path on the API. */
export function calendarFile(
  baseUrl: string,
  stored: string | null | undefined,
  fallback: string,
): string {
  const absolute = safeHref(stored);
  if (absolute) {
    return absolute;
  }
  return stored?.startsWith("/") && !stored.startsWith("//")
    ? `${baseUrl}${stored}`
    : `${baseUrl}${fallback}`;
}
