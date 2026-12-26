// One WebSocket to the game server, reconnecting with backoff. The session cookie
// authenticates the upgrade; the server re-attaches us to our room on every reconnect.
import { CLOSE_REPLACED, type ClientMessage, type ServerMessage } from './protocol';

export type SocketStatus = 'connecting' | 'open' | 'reconnecting' | 'replaced' | 'closed';

interface Handlers {
  message: (msg: ServerMessage, receivedAt: number) => void;
  status: (status: SocketStatus) => void;
}

const BACKOFF_MS = [500, 1000, 2000, 4000, 8000];

export function socketUrl(loc: Pick<Location, 'protocol' | 'host'> = window.location): string {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host}/ws`;
}

export class GameSocket {
  private ws: WebSocket | null = null;
  private attempt = 0;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private stopped = false;

  constructor(
    private readonly handlers: Handlers,
    private readonly url: string = socketUrl(),
  ) {}

  connect(): void {
    this.stopped = false;
    this.clearRetry();
    this.handlers.status(this.attempt === 0 ? 'connecting' : 'reconnecting');
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => {
      this.attempt = 0;
      this.handlers.status('open');
    };
    ws.onmessage = (ev) => {
      let msg: ServerMessage;
      try {
        msg = JSON.parse(String(ev.data)) as ServerMessage;
      } catch {
        return;
      }
      this.handlers.message(msg, Date.now());
    };
    ws.onclose = (ev) => {
      if (this.ws !== ws) return;
      this.ws = null;
      if (this.stopped) return this.handlers.status('closed');
      if (ev.code === CLOSE_REPLACED) return this.handlers.status('replaced');
      const delay = BACKOFF_MS[Math.min(this.attempt, BACKOFF_MS.length - 1)]!;
      this.attempt += 1;
      this.handlers.status('reconnecting');
      this.retryTimer = setTimeout(() => this.connect(), delay);
    };
  }

  /** Returns false when the socket isn't open, so callers can tell the user. */
  send(msg: ClientMessage): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return false;
    this.ws.send(JSON.stringify(msg));
    return true;
  }

  close(): void {
    this.stopped = true;
    this.clearRetry();
    const ws = this.ws;
    this.ws = null;
    ws?.close(1000);
    this.handlers.status('closed');
  }

  private clearRetry(): void {
    if (this.retryTimer) clearTimeout(this.retryTimer);
    this.retryTimer = null;
  }
}
