// Keep the most recent evidence keys without depending on DOM, storage or a clock.
export class EventHistory {
  constructor(entries = [], limit = 200) {
    if (!Number.isSafeInteger(limit) || limit < 1) throw new RangeError("Invalid history limit");
    this.limit = limit;
    this.records = new Map();
    for (const [key, value] of entries) this.remember(key, value);
  }
  remember(key, value) {
    this.records.delete(key);
    this.records.set(key, value);
    if (this.records.size > this.limit) this.records.delete(this.records.keys().next().value);
  }
  has(key) { return this.records.has(key); }
  get(key) { return this.records.get(key); }
  [Symbol.iterator]() { return this.records.entries(); }
}

// Reference input only. Each source uses an increasing sequence across recoveries.
// No sensor access or notification delivery. The caller observes the decision.
export function createFaultReceiver() {
  const faults = new Set(["uart_timeout", "sensor_offline"]);
  const valid = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(value);
  const history = new EventHistory();
  const latest = new Map();
  return function receive(event) {
    if (!event || !valid(event.device) || !valid(event.eventId) || !faults.has(event.fault) ||
        !Number.isSafeInteger(event.seq) || event.seq < 1 || !["open", "resolved"].includes(event.state))
      return { notify: false, reason: "invalid" };
    const { device, fault, eventId, seq, state } = event;
    const source = device + "|" + fault;
    const key = source + "|" + eventId;
    const prior = history.get(key);
    if (prior)
      return { notify: false, reason: prior.seq === seq && prior.state === state ? "duplicate" : "conflict" };
    const last = latest.get(source);
    if (last && seq <= last.seq)
      return { notify: false, reason: last.seq === seq ? "conflict" : "late" };
    const notify = state === "open" && last?.state !== "open";
    history.remember(key, { seq, state });
    latest.set(source, { seq, state });
    return { notify, reason: notify ? "new_fault" : state === "resolved" ? "resolved" : "ongoing" };
  };
}
