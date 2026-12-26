// The game-server connection and the current room, shared by every page. Connects while a
// user is logged in, so a reload or a dropped connection re-attaches to the running race.
import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, useState, type ReactNode } from 'react';
import { ClockSync } from '../lib/clock';
import type { ClientMessage } from '../lib/protocol';
import { initialRace, raceReducer, type RaceState } from '../lib/race';
import { GameSocket, type SocketStatus } from '../lib/socket';
import { useAuth } from './auth';

interface GameValue {
  race: RaceState;
  status: SocketStatus;
  /** Server time now, from the clock offset estimate. */
  serverNow: () => number;
  /** Sends a message; false (and a notice) if the connection is down. */
  send: (msg: ClientMessage) => boolean;
  /** Forget a finished or aborted room locally. */
  reset: () => void;
  dismiss: () => void;
  /** Reconnect after another tab took over the session's connection. */
  takeOver: () => void;
}

const GameContext = createContext<GameValue | null>(null);

export function GameProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [race, dispatch] = useReducer(raceReducer, initialRace);
  const [status, setStatus] = useState<SocketStatus>('closed');
  const clockRef = useRef(new ClockSync());
  const socketRef = useRef<GameSocket | null>(null);

  const userId = user?.id ?? null;
  useEffect(() => {
    if (!userId) return;
    const socket = new GameSocket({
      status: setStatus,
      message: (msg, receivedAt) => {
        if (msg.type === 'hello' || msg.type === 'room_state') clockRef.current.add(msg.serverNow, receivedAt);
        dispatch({ kind: 'server', msg });
      },
    });
    socketRef.current = socket;
    socket.connect();
    return () => {
      socket.close();
      socketRef.current = null;
      dispatch({ kind: 'reset' });
    };
  }, [userId]);

  const send = useCallback((msg: ClientMessage) => {
    const ok = socketRef.current?.send(msg) ?? false;
    if (ok) dispatch({ kind: 'sent', msg });
    else
      dispatch({
        kind: 'server',
        msg: { type: 'error', code: 'server_error', message: 'Not connected to the game server. Reconnecting…' },
      });
    return ok;
  }, []);

  const serverNow = useCallback(() => clockRef.current.serverNow(), []);
  const reset = useCallback(() => dispatch({ kind: 'reset' }), []);
  const dismiss = useCallback(() => dispatch({ kind: 'dismiss' }), []);
  const takeOver = useCallback(() => socketRef.current?.connect(), []);

  const value = useMemo<GameValue>(
    () => ({
      race,
      status,
      serverNow,
      send,
      reset,
      dismiss,
      takeOver,
    }),
    [race, status, send, serverNow, reset, dismiss, takeOver],
  );
  return <GameContext.Provider value={value}>{children}</GameContext.Provider>;
}

export function useGame(): GameValue {
  const v = useContext(GameContext);
  if (!v) throw new Error('useGame outside GameProvider');
  return v;
}

/** Re-renders every `intervalMs` and returns the server time. */
export function useServerTime(intervalMs = 250): number {
  const { serverNow } = useGame();
  const [now, setNow] = useState(serverNow);
  useEffect(() => {
    const t = setInterval(() => setNow(serverNow()), intervalMs);
    return () => clearInterval(t);
  }, [serverNow, intervalMs]);
  return now;
}
