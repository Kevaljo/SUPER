import { Link } from 'react-router-dom';

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-extrabold">Page not found</h1>
      <p className="text-ink-soft">The page you opened does not exist.</p>
      <Link to="/" className="btn-secondary mx-auto">Go to the discharge desk</Link>
    </main>
  );
}
