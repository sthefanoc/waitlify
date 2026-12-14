import { Link } from 'react-router';
import { textLink } from '../components/ui/styles';
import { usePageTitle } from '../hooks/usePageTitle';
import { AuthCard } from '../layouts/AuthCard';

export function NotFoundPage() {
  usePageTitle('Page not found');
  return (
    <AuthCard title="Page not found" description="The page you requested does not exist.">
      <Link to="/" className={textLink}>
        Go to the home page
      </Link>
    </AuthCard>
  );
}
