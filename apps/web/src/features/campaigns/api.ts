import { apiRequest } from '../../lib/api';

export const statuses = ['draft', 'active', 'paused', 'archived'] as const;
export type Status = (typeof statuses)[number];
export interface Fields {
  capacity?: number | null;
  name: string;
  slug: string;
  description: string;
  launch_date: string | null;
}
export interface Design {
  brand: string;
  headline: string;
  supporting_text: string;
  cta: string;
  theme: 'forest' | 'sunset' | 'indigo';
  centered: boolean;
  show_countdown: boolean;
}
export interface Campaign extends Fields, Design {
  public_path: string | null;
  id: string;
  status: Status;
  transitions: Status[];
  created_at: string;
  updated_at: string;
}
export interface Results {
  count: number;
  next: string | null;
  previous: string | null;
  results: Campaign[];
}
const root = '/api/campaigns/';
function path(id: string) {
  if (!/^[a-f0-9-]{36}$/i.test(id)) throw new Error('Invalid campaign ID');
  return root + id + '/';
}
function campaign(value: unknown): Campaign {
  const data = value as Partial<Campaign> | null;
  if (
    !data ||
    typeof data.id !== 'string' ||
    typeof data.name !== 'string' ||
    typeof data.slug !== 'string' ||
    typeof data.description !== 'string' ||
    !data.status ||
    !statuses.includes(data.status) ||
    !Array.isArray(data.transitions) ||
    !data.transitions.every((s) => statuses.includes(s)) ||
    !(data.launch_date === null || typeof data.launch_date === 'string') ||
    typeof data.created_at !== 'string' ||
    typeof data.updated_at !== 'string'
  )
    throw new Error('Invalid campaign response');
  path(data.id);
  return data as Campaign;
}
export async function list(query: string, signal: AbortSignal): Promise<Results> {
  const data = (await apiRequest(root + query, { signal })) as Results | null;
  if (!Array.isArray(data?.results) || typeof data.count !== 'number')
    throw new Error('Invalid campaign list');
  return { ...data, results: data.results.map(campaign) };
}
export async function retrieve(id: string, signal: AbortSignal) {
  return campaign(await apiRequest(path(id), { signal }));
}
export async function create(body: Fields) {
  return campaign(await apiRequest(root, { method: 'POST', body }));
}
export async function update(
  id: string,
  body: Fields | { status: Status } | (Partial<Design> & { publish?: boolean }),
) {
  return campaign(await apiRequest(path(id), { method: 'PATCH', body }));
}
export async function remove(id: string) {
  await apiRequest(path(id), { method: 'DELETE' });
}
