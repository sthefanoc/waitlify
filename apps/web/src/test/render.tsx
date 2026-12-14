import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { routes } from '../routes';

export type RouteEntry = string | { pathname: string; state?: unknown };

/** Renders the real route table at `entry` using an in-memory router. */
export function renderRoute(entry: RouteEntry) {
  const router = createMemoryRouter(routes, { initialEntries: [entry] });
  const user = userEvent.setup();
  const result = render(<RouterProvider router={router} />);
  return { ...result, router, user };
}
