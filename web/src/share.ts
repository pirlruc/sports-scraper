/** Share the current search, falling back to the clipboard. */

interface ShareTarget {
  share?: (data: { url: string }) => Promise<void>;
  clipboard?: { writeText?: (text: string) => Promise<void> };
}

export async function shareUrl(
  url: string,
  target: ShareTarget,
): Promise<"shared" | "copied" | "unsupported"> {
  if (target.share) {
    await target.share({ url });
    return "shared";
  }
  if (target.clipboard?.writeText) {
    await target.clipboard.writeText(url);
    return "copied";
  }
  return "unsupported";
}
