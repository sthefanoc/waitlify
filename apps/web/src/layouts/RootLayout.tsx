import { Outlet } from 'react-router';
import { AuthProvider } from '../auth/AuthProvider';

export function RootLayout() {
  return (
    <AuthProvider>
      <Outlet />
    </AuthProvider>
  );
}
