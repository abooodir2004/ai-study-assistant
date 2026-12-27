import type { Routes } from '@angular/router';
import { NAV } from './core/nav';

const title = (page: string) => `${page} | AI Study Assistant`;

/** loadComponent downloads a page only when it is first opened. */
export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    title: title('Dashboard'),
    loadComponent: () => import('./pages/dashboard').then((m) => m.Dashboard),
  },
  {
    path: 'documents',
    title: title('My Documents'),
    loadComponent: () => import('./pages/documents').then((m) => m.Documents),
  },
  {
    path: 'documents/:id',
    title: title('Document'),
    loadComponent: () => import('./pages/document-detail').then((m) => m.DocumentDetail),
  },
  {
    path: 'chat',
    title: title('AI Chat'),
    loadComponent: () => import('./pages/chat').then((m) => m.Chat),
  },
  {
    path: 'settings',
    title: title('Settings'),
    loadComponent: () => import('./pages/settings').then((m) => m.Settings),
  },
  ...NAV.filter((item) => item.plan).map((item) => ({
    path: item.path.slice(1),
    title: title(item.label),
    data: { item },
    loadComponent: () => import('./pages/planned').then((m) => m.Planned),
  })),
  {
    path: '**',
    title: title('Not found'),
    loadComponent: () => import('./pages/not-found').then((m) => m.NotFound),
  },
];
