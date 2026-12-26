import { lazy, Suspense, useEffect, type ReactNode } from 'react';
import { createBrowserRouter, Navigate, RouterProvider, useLocation, useParams } from 'react-router';
import { BareLayout, Container, Layout } from './components/Layout';
import { Spinner } from './components/ui';
import { AuthPage } from './pages/Auth';
import { Avatars } from './pages/Avatars';
import { Home } from './pages/Home';
import { Invite } from './pages/Invite';
import { Landing } from './pages/Landing';
import { Leaderboard } from './pages/Leaderboard';
import { Privacy, Terms } from './pages/Legal';
import { NotFound } from './pages/NotFound';
import { Profile } from './pages/Profile';
import { AuthProvider, useAuth } from './state/auth';
import { GameProvider } from './state/game';

// The editor and Markdown renderer are large; load them only on the pages that use them.
const RoomPage = lazy(() => import('./pages/room/RoomPage').then((m) => ({ default: m.RoomPage })));
const MatchDetail = lazy(() => import('./pages/MatchDetail').then((m) => ({ default: m.MatchDetail })));

/** Pages that need a session: wait for /auth/me, then send guests to log in. */
function RequireAuth({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const { pathname, search } = useLocation();
  if (user === undefined)
    return (
      <Container>
        <Spinner />
      </Container>
    );
  if (user === null) return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  return <>{children}</>;
}

/** A fresh Profile per player: going from /u/a to /u/b must not keep a's data or errors. */
function ProfileRoute() {
  const { username } = useParams();
  return <Profile key={username} />;
}

/** Sets the browser tab title and shows a spinner while a lazily loaded page arrives. */
function Title({ text, children }: { text: string; children: ReactNode }) {
  useEffect(() => {
    document.title = text ? `${text} · Cryptoleet` : 'Cryptoleet';
  }, [text]);
  return (
    <Suspense
      fallback={
        <Container>
          <Spinner />
        </Container>
      }
    >
      {children}
    </Suspense>
  );
}

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <Title text=""><Landing /></Title> },
      { path: '/login', element: <Title text="Log in"><AuthPage mode="login" /></Title> },
      { path: '/signup', element: <Title text="Sign up"><AuthPage mode="signup" /></Title> },
      { path: '/home', element: <Title text="Home"><RequireAuth><Home /></RequireAuth></Title> },
      { path: '/r/:code', element: <Title text="Invite"><RequireAuth><Invite /></RequireAuth></Title> },
      { path: '/avatars', element: <Title text="Avatars"><RequireAuth><Avatars /></RequireAuth></Title> },
      { path: '/u/:username', element: <Title text="Profile"><ProfileRoute /></Title> },
      { path: '/matches/:id', element: <Title text="Race"><MatchDetail /></Title> },
      { path: '/leaderboard', element: <Title text="Leaderboard"><Leaderboard /></Title> },
      { path: '/privacy', element: <Title text="Privacy Policy"><Privacy /></Title> },
      { path: '/terms', element: <Title text="Terms of Service"><Terms /></Title> },
      { path: '*', element: <Title text="Not found"><NotFound /></Title> },
    ],
  },
  {
    element: <BareLayout />,
    children: [{ path: '/room', element: <Title text="Room"><RequireAuth><RoomPage /></RequireAuth></Title> }],
  },
]);

export function App() {
  return (
    <AuthProvider>
      <GameProvider>
        <RouterProvider router={router} />
      </GameProvider>
    </AuthProvider>
  );
}
