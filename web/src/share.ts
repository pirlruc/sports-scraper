/** Share the current search, falling back to the clipboard. */

interface ShareTarget {
  share?: (data: { url: string }) => Promise<void>;
  clipboard: { writeText: (text: string) => Promise<void> };
}

export async function shareUrl(url: string, target: ShareTarget): Promise<"shared" | "copied"> {
  if (target.share) {
    await target.share({ url });
    return "shared";
  }
  await target.clipboard.writeText(url);
  return "copied";
}
