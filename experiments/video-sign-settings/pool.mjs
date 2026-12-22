// Pooling for per-frame scores. The mean hides short failures (a smeared
// fingerspelled letter), so report the harmonic mean and low percentiles too.
export function pool(values, digits = 2) {
  const s = [...values].sort((a, b) => a - b), n = s.length, r = v => Math.round(v * 10 ** digits) / 10 ** digits;
  const pct = p => s[Math.min(n - 1, Math.max(0, Math.ceil((p / 100) * n) - 1))];
  return { mean: r(s.reduce((a, b) => a + b, 0) / n), hmean: r(n / s.reduce((a, b) => a + 1 / (b + 1), 0) - 1), p5: r(pct(5)), p10: r(pct(10)), p95: r(pct(95)), min: r(s[0]), max: r(s[n - 1]) };
}
