/** Elevation samples from a GPX document. */

export function elevationSamples(gpx: string): number[] {
  const values: number[] = [];
  for (const match of gpx.matchAll(/<ele>(-?\d+(?:\.\d+)?)<\/ele>/g)) {
    const sample = match[1];
    if (sample) {
      values.push(Number(sample));
    }
  }
  return values;
}

export function previewPath(samples: number[]): string {
  if (samples.length === 0) {
    return "";
  }
  const low = Math.min(...samples);
  const high = Math.max(...samples);
  const span = high - low || 1;
  return samples
    .map((sample, index) => {
      const x = samples.length === 1 ? 0 : (index / (samples.length - 1)) * 100;
      const y = 40 - ((sample - low) / span) * 40;
      return `${x},${y}`;
    })
    .join(" ");
}
