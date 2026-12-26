import { useEffect, useState, type ReactNode } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router';
import { api } from '../lib/api';
import { num } from '../lib/format';
import { isActiveRoom } from '../lib/race';
import { useAuth } from '../state/auth';
import { useGame } from '../state/game';
import { Button, ButtonLink, cx, PlayerAvatar } from './ui';

export function Logo({ className }: { className?: string }) {
  return (
    <Link to="/" className={cx('font-mono text-[17px] font-semibold tracking-wide text-ink no-underline', className)} aria-label="Cryptoleet home">
      crypto<span className="text-amber">leet</span>
    </Link>
  );
}

function NavItem({ to, children }: { to: string; children: ReactNode }) {
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) => cx('rounded-md px-3 py-2 text-sm no-underline', isActive ? 'bg-panel2 text-ink' : 'text-muted hover:text-ink')}
    >
      {children}
    </NavLink>
  );
}

function RatingPill({ username }: { username: string }) {
  const { race } = useGame();
  const [rating, setRating] = useState<number | null>(null);
  const raceOver = race.raceOver !== null;
  useEffect(() => {
    let live = true;
    api
      .profile(username)
      .then((p) => live && setRating(p.rating))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [username, raceOver]);
  if (rating === null) return null;
  return (
    <span className="hidden font-mono text-[13px] text-muted sm:inline">
      Elo <b className="font-medium text-ink">{num(rating)}</b>
    </span>
  );
}

export function TopBar() {
  const { user } = useAuth();
  return (
    <header className="flex h-14 items-center gap-4 border-b border-line bg-bg2 px-4 sm:gap-7 sm:px-6">
      <Logo />
      <nav aria-label="Main" className="flex gap-1">
        {user ? <NavItem to="/home">Home</NavItem> : <NavItem to="/">How it works</NavItem>}
        <NavItem to="/leaderboard">Leaderboard</NavItem>
      </nav>
      <div className="flex-1" />
      {user ? (
        <>
          <RatingPill username={user.username} />
          <Link to={`/u/${user.username}`} aria-label="Your profile" className="no-underline text-ink">
            <PlayerAvatar name={user.username} avatar={user.avatar} />
          </Link>
        </>
      ) : user === null ? (
        <>
          <ButtonLink to="/login" variant="ghost" size="sm" className="h-[34px]">
            Log in
          </ButtonLink>
          <ButtonLink to="/signup" variant="primary" size="sm" className="hidden h-[34px] sm:inline-flex">
            Create an account
          </ButtonLink>
        </>
      ) : null}
    </header>
  );
}

function RoomBanner() {
  const { race } = useGame();
  const { pathname } = useLocation();
  if (!race.room || !isActiveRoom(race) || pathname === '/room') return null;
  const what = race.room.state === 'lobby' ? 'waiting in the lobby' : race.room.state === 'countdown' ? 'starting' : 'racing';
  return (
    <div className="flex items-center justify-center gap-3 border-b border-[#5c4416] bg-amber-bg px-4 py-2 text-[13px]">
      <span>
        Room <b className="font-mono">{race.room.roomCode}</b> is {what}.
      </span>
      <Link to="/room" className="font-medium">
        Go back to the room
      </Link>
    </div>
  );
}

function ConnectionBanner() {
  const { status, takeOver } = useGame();
  const { user } = useAuth();
  if (!user) return null;
  if (status === 'replaced')
    return (
      <div role="status" className="flex items-center justify-center gap-3 border-b border-line bg-panel px-4 py-2 text-[13px] text-muted">
        Cryptoleet is open in another tab or window.
        <Button size="sm" onClick={takeOver}>
          Use it here
        </Button>
      </div>
    );
  if (status === 'reconnecting')
    return (
      <div role="status" className="border-b border-line bg-panel px-4 py-2 text-center text-[13px] text-muted">
        Connection to the game server lost. Reconnecting…
      </div>
    );
  return null;
}

export function Footer() {
  return (
    <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-6 py-5 text-xs text-muted">
      <Logo className="text-sm" />
      <nav aria-label="Legal" className="flex gap-5">
        <Link to="/terms" className="text-muted">
          Terms of Service
        </Link>
        <Link to="/privacy" className="text-muted">
          Privacy Policy
        </Link>
      </nav>
    </footer>
  );
}

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <TopBar />
      <ConnectionBanner />
      <RoomBanner />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}

export function BareLayout() {
  return (
    <div className="flex min-h-screen flex-col">
      <ConnectionBanner />
      <Outlet />
    </div>
  );
}

export function Container({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx('mx-auto w-full max-w-[930px] px-4 py-9 sm:px-6', className)}>{children}</div>;
}
