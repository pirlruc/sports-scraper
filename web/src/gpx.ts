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

interface ElevationStats {
  minM: number;
  maxM: number;
  gainM: number;
  maxKm: number;
}

export function elevationStats(samples: readonly [number, number][]): ElevationStats | null {
  if (samples.length === 0) {
    return null;
  }
  let minM = samples[0]![1];
  let maxM = minM;
  let gainM = 0;
  let prev = minM;
  for (const [, ele] of samples) {
    if (ele < minM) {
      minM = ele;
    }
    if (ele > maxM) {
      maxM = ele;
    }
    if (ele > prev) {
      gainM += ele - prev;
    }
    prev = ele;
  }
  const maxKm = samples[samples.length - 1]![0];
  return {
    minM: Math.round(minM),
    maxM: Math.round(maxM),
    gainM: Math.round(gainM),
    maxKm: Math.round(maxKm * 10) / 10,
  };
}
