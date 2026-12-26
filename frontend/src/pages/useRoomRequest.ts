// Sends create / join / spectate and goes to /room once the server puts us in the room,
// or turns the server's refusal into a readable message. A request made while the socket
// is still connecting (right after log-in, or during a reconnect) waits for it.
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import type { ErrorCode } from '../lib/protocol';
import { useGame } from '../state/game';

export type RoomRequest = { type: 'create' } | { type: 'join'; roomCode: string } | { type: 'spectate'; roomCode: string };

export function roomErrorText(code: ErrorCode, re: string | undefined, fallback: string): string {
  switch (code) {
    case 'room_not_found':
      return re === 'spectate' ? 'That race is over or the code is wrong.' : 'No open room has that code. Check it and try again.';
    case 'wrong_state':
      return 'That race has already started. You can watch it instead.';
    case 'room_full':
      return 'That room is full: 8 players at most.';
    case 'already_in_room':
      return "You're already in a room. Leave it first.";
    default:
      return fallback;
  }
}

const QUEUE_TIMEOUT_MS = 10_000;

export function useRoomRequest() {
  const { race, send, dismiss, status } = useGame();
  const navigate = useNavigate();
  const [queued, setQueued] = useState<RoomRequest | null>(null);
  const [pending, setPending] = useState<{ type: RoomRequest['type']; roomIdBefore: string | null } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const roomId = race.room?.roomId ?? null;

  // Send a queued request as soon as the connection is open; give up after a while.
  useEffect(() => {
    if (!queued) return;
    if (status === 'open') {
      setQueued(null);
      if (send(queued)) setPending({ type: queued.type, roomIdBefore: roomId });
      else setError('Not connected to the game server. Try again in a moment.');
      return;
    }
    const t = setTimeout(() => {
      setQueued(null);
      setError('Could not reach the game server. Check your connection and try again.');
    }, QUEUE_TIMEOUT_MS);
    return () => clearTimeout(t);
  }, [queued, status, send, roomId]);

  useEffect(() => {
    if (pending && roomId && roomId !== pending.roomIdBefore) {
      setPending(null);
      navigate('/room');
    }
  }, [pending, roomId, navigate]);

  const notice = race.notice;
  useEffect(() => {
    if (!pending || !notice) return;
    if (notice.re !== undefined && notice.re !== pending.type) return;
    setError(roomErrorText(notice.code, notice.re, notice.message));
    setPending(null);
    dismiss();
  }, [pending, notice, dismiss]);

  return {
    busy: pending !== null || queued !== null,
    error,
    go(msg: RoomRequest) {
      setError(null);
      setQueued(msg);
    },
  };
}
