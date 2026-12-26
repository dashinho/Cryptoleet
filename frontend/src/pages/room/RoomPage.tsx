// /room: whatever room the game server has us in, by state.
import { useNavigate } from 'react-router';
import { Container, Footer, TopBar } from '../../components/Layout';
import { Button, ButtonLink, Card, Spinner } from '../../components/ui';
import { useGame } from '../../state/game';
import { Lobby } from './Lobby';
import { RaceView } from './RaceView';
import { Results } from './Results';

function Framed({ children }: { children: React.ReactNode }) {
  return (
    <>
      <TopBar />
      <main className="flex-1">{children}</main>
      <Footer />
    </>
  );
}

export function RoomPage() {
  const { race, status, reset } = useGame();
  const navigate = useNavigate();
  const room = race.room;

  if (!room) {
    return (
      <Framed>
        <Container>
          <Card className="px-6 py-6">
            {status === 'open' ? (
              <>
                <h1 className="text-xl font-semibold">You're not in a room</h1>
                <p className="mt-1 mb-4 text-muted">Create one or join with a code from the home page.</p>
                <ButtonLink to="/home" variant="primary">
                  Go to home
                </ButtonLink>
              </>
            ) : (
              <Spinner label="Connecting to the game server" />
            )}
          </Card>
        </Container>
      </Framed>
    );
  }

  switch (room.state) {
    case 'lobby':
    case 'countdown':
      return (
        <Framed>
          <Lobby />
        </Framed>
      );
    case 'running':
    case 'judging':
      return <RaceView />;
    case 'finished':
      return <Framed>{race.raceOver ? <Results /> : <Container><Spinner label="Saving the results" /></Container>}</Framed>;
    case 'aborted':
      return (
        <Framed>
          <Container>
            <Card className="px-6 py-6">
              <h1 className="text-xl font-semibold">This race was cancelled</h1>
              <p className="mt-1 mb-4 text-muted">
                Everyone left before it started, or the server restarted before the results were saved. Nothing was recorded and ratings didn't change.
              </p>
              <Button
                variant="primary"
                onClick={() => {
                  reset();
                  navigate('/home');
                }}
              >
                Back to home
              </Button>
            </Card>
          </Container>
        </Framed>
      );
  }
}
