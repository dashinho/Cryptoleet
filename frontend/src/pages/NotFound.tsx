import { Container } from '../components/Layout';
import { ButtonLink, Card } from '../components/ui';

export function NotFound({ what = 'page' }: { what?: string }) {
  return (
    <Container>
      <Card className="mx-auto max-w-[480px] px-6 py-6">
        <div className="eyebrow">404</div>
        <h1 className="mt-1 text-xl font-semibold">That {what} doesn't exist</h1>
        <p className="mt-1 mb-4 text-muted">Check the link, or start again from the home page.</p>
        <ButtonLink to="/" variant="primary">
          Go to the home page
        </ButtonLink>
      </Card>
    </Container>
  );
}
