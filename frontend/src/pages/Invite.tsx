// /r/:code — an invite link. Joins the room once connected, or offers to watch if the
// race has already started.
import { useEffect, useRef } from 'react';
import { Link, Navigate, useParams } from 'react-router';
import { Container } from '../components/Layout';
import { Button, ButtonLink, Card, ErrorBox, Spinner } from '../components/ui';
import { normalizeRoomCode, ROOM_CODE_RE } from '../lib/validation';
import { useGame } from '../state/game';
import { useRoomRequest } from './useRoomRequest';

export function Invite() {
  const { code: raw = '' } = useParams();
  const code = normalizeRoomCode(raw);
  const valid = ROOM_CODE_RE.test(code);
  const { status, race } = useGame();
  const alreadyHere = race.room?.roomCode === code;
  const request = useRoomRequest();
  const sent = useRef(false);

  useEffect(() => {
    if (valid && status === 'open' && !sent.current && !alreadyHere) {
      sent.current = true;
      request.go({ type: 'join', roomCode: code });
    }
  }, [valid, status, code, request, alreadyHere]);

  if (alreadyHere && !request.busy) return <Navigate to="/room" replace />;

  return (
    <Container>
      <Card className="mx-auto max-w-[480px] px-6 py-6">
        <div className="eyebrow">Invite</div>
        <h1 className="mt-1 mb-3 font-mono text-[26px] tracking-[0.2em]">{valid ? code : raw}</h1>
        {!valid ? (
          <ErrorBox>This invite link is broken: room codes are 6 letters and digits.</ErrorBox>
        ) : request.error ? (
          <>
            <ErrorBox>{request.error}</ErrorBox>
            <div className="mt-4 flex gap-2">
              <Button variant="primary" onClick={() => request.go({ type: 'spectate', roomCode: code })}>
                Watch this race
              </Button>
              <ButtonLink to="/home">Go to home</ButtonLink>
            </div>
          </>
        ) : (
          <Spinner label="Joining the room" />
        )}
        <p className="mt-4 text-xs text-muted">
          Not you? <Link to="/home">Go to your home page</Link>.
        </p>
      </Card>
    </Container>
  );
}
