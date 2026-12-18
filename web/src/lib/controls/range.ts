// SPDX-License-Identifier: MIT
/** The slider's reckoning: how much of its track is filled. */

/** How far `value` is along `min`..`max`, in percent, kept to the track. */
export function fillPercent(args: { value: number; min: number; max: number }): number {
  const { value, min, max } = args;
  if (max <= min) return 0;
  return Math.max(0, Math.min(100, ((value - min) / (max - min)) * 100));
}
