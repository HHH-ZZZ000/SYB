/** Clock, observation and threshold are milliseconds. Receipt alone never makes a reading fresh. */
export function freshness(observedMs, nowMs, ttlMs) {
  if (![observedMs, nowMs, ttlMs].every(Number.isFinite) || ttlMs <= 0 || observedMs > nowMs)
    return { ageMs: null, freshness: "unknown" };
  const ageMs = nowMs - observedMs;
  return { ageMs, freshness: ageMs > ttlMs ? "stale" : "fresh" };
}

export function sourceState(source, nowMs) {
  const { attempt, valid } = source;
  const age = freshness(valid?.observed_ms, nowMs, source.ttl_ms);
  const outcome = attempt?.result || (source.available ? "not_attempted" : "missing");
  const current = outcome === "success" && Number.isFinite(attempt.observed_ms)
    && age.freshness === "fresh" && attempt.observed_ms === valid?.observed_ms
    && attempt.channel !== "imu_backfill" && valid.channel !== "imu_backfill";
  return { ...age, outcome, current };
}
