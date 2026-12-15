import { Unsubscribe } from './features/campaigns/Email';
import { PublicPage } from './features/campaigns/PublicPage';
import { CampaignList, CampaignPage, CampaignForm } from './features/campaigns/pages';
import type { RouteObject } from 'react-router';
import { GuestOnly, RequireAuth } from './auth/guards';
import { AppShell } from './layouts/AppShell';
import { RootLayout } from './layouts/RootLayout';
import { DashboardPage } from './pages/DashboardPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { RegisterPage } from './pages/RegisterPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { SettingsPage } from './pages/SettingsPage';

/**
 * Route table. Public: landing, forgot/reset password, 404. Guest-only: sign in and
 * register. Everything under `RequireAuth` needs a restored session.
 */
export const routes: RouteObject[] = [
  { path: 'unsubscribe', element: <Unsubscribe /> },
  { path: 'p/:slug/:key', element: <PublicPage /> },
  {
    element: <RootLayout />,
    children: [
      { index: true, element: <LandingPage /> },
      {
        element: <GuestOnly />,
        children: [
          { path: 'login', element: <LoginPage /> },
          { path: 'register', element: <RegisterPage /> },
        ],
      },
      { path: 'forgot-password', element: <ForgotPasswordPage /> },
      // `uid` and `token` are optional so the page stays mounted when it strips them.
      { path: 'reset-password/:uid?/:token?', element: <ResetPasswordPage /> },
      {
        element: <RequireAuth />,
        children: [
          {
            element: <AppShell />,
            children: [
              { path: 'dashboard', element: <DashboardPage /> },
              { path: 'campaigns', element: <CampaignList /> },
              { path: 'campaigns/new', element: <CampaignForm /> },
              { path: 'campaigns/:id', element: <CampaignPage /> },
              { path: 'campaigns/:id/edit', element: <CampaignPage edit /> },
              { path: 'settings', element: <SettingsPage /> },
            ],
          },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
];
