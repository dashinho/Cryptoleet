// Server clock estimate. The server is authoritative for time: the client only displays
// `endsAt − (local time + offset)`.
//
// Each sample is serverNow − local receive time, which equals the true offset minus the
// one-way delay. The largest recent sample therefore comes from the fastest message and is
// the best estimate.

export class ClockSync {
  private samples: number[] = [];

  constructor(private readonly keep = 10) {}

  add(serverNow: number, localNow: number): void {
    this.samples.push(serverNow - localNow);
    if (this.samples.length > this.keep) this.samples.shift();
  }

  /** Milliseconds to add to the local clock to get server time. */
  get offset(): number {
    return this.samples.length === 0 ? 0 : Math.max(...this.samples);
  }

  serverNow(localNow: number = Date.now()): number {
    return localNow + this.offset;
  }
}
