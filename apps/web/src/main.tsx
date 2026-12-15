import { Published } from './features/campaigns/PublicPage';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './index.css';

const rootElement = document.getElementById('root');

if (!rootElement) {
  throw new Error('Root element #root was not found.');
}

const alias = document.querySelector<HTMLMetaElement>('meta[name="campaign"]')?.content.split('/');
createRoot(rootElement).render(
  <StrictMode>
    {alias ? <Published slug={alias[2] ?? ''} token={alias[3] ?? ''} alias /> : <App />}
  </StrictMode>,
);
