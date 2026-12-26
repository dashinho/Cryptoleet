import { useState } from 'react';
import { Container } from '../../components/Layout';
import { Badge, Button, Card, ErrorBox, PageTitle, PlayerAvatar } from '../../components/ui';
import { languageInfo } from '../../lib/languages';
import { GRACE_S, MAX_PLAYERS, PENALTY_S } from '../../lib/rules';
import { myPlayer } from '../../lib/race';
import { useGame, useServerTime } from '../../state/game';

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="cursor-pointer text-amber hover:underline"
      onClick={() => {
        void navigator.clipboard
          ?.writeText(text)
          .then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          })
          .catch(() => undefined);
      }}
    >
      {copied ? 'Copied' : 'Copy'}
    </button>
  );
}

export function Lobby() {
  const { race, send } = useGame();
  const now = useServerTime(100);
  const room = race.room!;
  const me = myPlayer(race);
  const isPlayer = race.role === 'player';
  const inviteLink = `${window.location.origin}/r/${room.roomCode}`;
  const countdown = room.state === 'countdown' && room.startsAt !== null ? Math.max(0, Math.ceil((room.startsAt - now) / 1000)) : null;
  const notice = race.notice;

  return (
    <Container>
      <PageTitle
        eyebrow={`Room · ${room.state === 'countdown' ? 'countdown' : 'lobby'}`}
        title={countdown !== null ? `Starting in ${countdown}…` : 'Waiting for players'}
        sub={isPlayer ? 'The race starts when every player is ready. You need at least 2.' : "You're watching this room. The race shows here when it starts."}
        actions={
          <>
            <Button variant="ghost" onClick={() => send({ type: 'leave', roomId: room.roomId })}>
              {isPlayer ? 'Leave room' : 'Stop watching'}
            </Button>
            {isPlayer && me && (
              <Button variant={me.ready ? 'secondary' : 'primary'} size="lg" onClick={() => send({ type: 'ready', roomId: room.roomId, ready: !me.ready })}>
                {me.ready ? 'Not ready' : "I'm ready"}
              </Button>
            )}
          </>
        }
      />

      {notice && (
        <div className="mt-5">
          <ErrorBox>{notice.code === 'no_problem' ? 'No problem is available for this group right now, so the race could not start. Everyone has been set to not ready.' : notice.message}</ErrorBox>
        </div>
      )}

      {countdown !== null && (
        <Card className="mt-6 flex items-center gap-6 border-[#5c4416] bg-gradient-to-r from-[#2a1f0e] to-panel px-6 py-5" aria-live="assertive">
          <span className="w-10 text-center font-mono text-[46px] leading-none font-semibold text-amber">{countdown}</span>
          <div>
            <h2 className="font-semibold">The problem is revealed to everyone at the same server time.</h2>
            <p className="text-[13px] text-muted">If a player leaves now and fewer than 2 remain, the room goes back to the lobby.</p>
          </div>
        </Card>
      )}

      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_330px]">
        <Card>
          <div className="flex items-center justify-between border-b border-line px-[18px] py-3.5">
            <h2 className="font-semibold">
              Players <span className="font-normal text-muted">{room.players.length} of {MAX_PLAYERS}</span>
            </h2>
            <span className="text-xs text-muted">{room.spectators} watching</span>
          </div>
          <ul>
            {room.players.map((p) => (
              <li key={p.id} className="flex items-center gap-3 border-b border-line px-[18px] py-3 last:border-b-0">
                <PlayerAvatar name={p.username} avatar={p.avatar} size={30} />
                <div className="min-w-0 flex-1">
                  {p.username}
                  {p.id === race.me?.id && <span className="text-muted"> (you)</span>}
                  {!p.connected && (
                    <div className="text-[11px] text-muted">
                      <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-amber" />
                      connection lost · keeps the slot for {GRACE_S} s
                    </div>
                  )}
                </div>
                {p.ready ? <Badge tone="ok">READY</Badge> : <Badge tone="outline">NOT READY</Badge>}
              </li>
            ))}
            {Array.from({ length: Math.max(0, Math.min(2, MAX_PLAYERS - room.players.length)) }, (_, i) => (
              <li key={`open-${i}`} className="flex items-center gap-3 border-b border-line px-[18px] py-3 text-[13px] text-dim last:border-b-0">
                <span className="h-[30px] w-[30px] rounded-[22%] border border-dashed border-[#353c47]" />
                Open slot
              </li>
            ))}
          </ul>
        </Card>

        <div className="space-y-4">
          <Card className="px-[22px] py-5">
            <div className="label">Room code</div>
            <div className="mt-1.5 mb-3 font-mono text-[30px] font-medium tracking-[0.27em]" data-testid="room-code">
              {room.roomCode}
            </div>
            <div className="flex justify-between gap-2 rounded-md border border-line bg-bg2 px-2.5 py-2 font-mono text-xs text-muted">
              <span className="truncate">{inviteLink}</span>
              <CopyButton text={inviteLink} />
            </div>
            <p className="mt-2.5 text-[11px] text-muted">Anyone with a Cryptoleet account can join with the code while the room is in the lobby, or watch at any time.</p>
          </Card>
          <Card className="px-[22px] pt-3.5 pb-2.5">
            <div className="label mb-1">Race rules</div>
            {[
              ['Languages', race.languages.length ? race.languages.map((l) => languageInfo(l).label).join(', ') : '—'],
              ['Rejected submit', `+${PENALTY_S} s`],
              ['Problem', 'chosen at start'],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between border-b border-line py-2 text-[13px]">
                <span className="text-muted">{k}</span>
                <span>{v}</span>
              </div>
            ))}
            <p className="py-2 text-xs leading-relaxed text-muted">The server picks an approved problem near the players' average rating that none of you has seen.</p>
          </Card>
        </div>
      </div>
    </Container>
  );
}
