import { Container, ButtonLink } from "../components/ui.jsx";

export default function NotFound() {
  return (
    <Container className="py-24 text-center">
      <p className="font-mono text-sm text-ember-deep">404</p>
      <h1 className="mt-3 text-5xl font-bold sm:text-5xl">We couldn’t find that page.</h1>
      <p className="mt-4 text-muted">It may have moved, or the address might be mistyped.</p>
      <div className="mt-8"><ButtonLink to="/">Back to home</ButtonLink></div>
    </Container>
  );
}
