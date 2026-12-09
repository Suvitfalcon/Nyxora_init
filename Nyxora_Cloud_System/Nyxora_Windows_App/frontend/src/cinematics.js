// Camera choreography is presentation-only: no agent state or API access.
export const clamp = (value, min = 0, max = 1) => Math.min(max, Math.max(min, value));
export const mix = (from, to, amount) => from + (to - from) * amount;
export const smooth = value => { const p = clamp(value); return p * p * (3 - 2 * p); };
export const easeOut = value => 1 - Math.pow(1 - clamp(value), 3);
export const INTRO_SESSION_KEY = 'nyxora-chromatic-intro-v2';
export const QUALITY_STORAGE_KEY = 'nyxora-chromatic-quality-v2';

export function chapterAt(progress) {
  return progress < 0.3 ? 0 : progress < 0.68 ? 1 : 2;
}

export function introPose({ progress = 0, arrival = 1, exit = 0, narrow = false, reduced = false } = {}) {
  if (reduced) return { distance: narrow ? 11.8 : 10.5, cameraX: 0, cameraY: 0, rotationY: -0.22, rotationX: 0.05, rotationZ: -0.08, spread: 0, travel: 0, scale: 1.08, fov: 43, flash: 0 };
  const p = clamp(progress);
  const pullback = smooth(p / 0.48);
  const approach = smooth((p - 0.48) / 0.52);
  const arrive = easeOut(arrival);
  const baseDistance = mix(mix(10.6, 15.7, pullback), 6.5, approach) + (narrow ? 1.5 : 0);
  const distance = mix(3.2, baseDistance, arrive);
  const e = clamp(exit);
  const anticipation = smooth(e / 0.2);
  const flight = smooth((e - 0.2) / 0.8);
  return {
    distance: mix(distance + anticipation * 2.1, -10.5, flight),
    cameraX: Math.sin(p * Math.PI * 2) * 0.6 * (1 - flight),
    cameraY: Math.sin(p * Math.PI) * 0.45 * (1 - flight),
    rotationY: -0.22 + Math.sin(p * Math.PI * 2) * 0.72 + (1 - arrive) * 1.05 + flight * Math.PI / 2,
    rotationX: 0.06 + Math.sin(p * Math.PI) * 0.2,
    rotationZ: -0.08 + Math.sin(p * Math.PI * 2) * 0.16 - flight * 0.42,
    spread: pullback * (1 - approach * 0.65),
    travel: flight,
    scale: 1.08 + pullback * 0.04,
    fov: 43 + flight * 27,
    flash: Math.pow(Math.sin(Math.PI * smooth((e - 0.58) / 0.42)), 3) * 0.8,
  };
}

export function dashboardPose(progress = 0, reduced = false) {
  const p = reduced ? 0 : clamp(progress);
  const eased = smooth(p);
  return { distance: mix(8.8, 6.0, eased), rotationY: -0.3 + eased * 1.15, rotationX: eased * 0.2, rotationZ: -0.08 - eased * 0.13, spread: eased * 0.35, scale: 0.96 };
}
