import { apiRequest } from './client';
import type { InvestigationResponse } from '../types/api';

export async function runInvestigation(url: string): Promise<InvestigationResponse> {
  return apiRequest<InvestigationResponse>('/api/investigate', {
    method: 'POST',
    body: JSON.stringify({ url }),
  });
}

export async function getInvestigation(id: string): Promise<InvestigationResponse> {
  return apiRequest<InvestigationResponse>(`/api/history/${encodeURIComponent(id)}`, {
    method: 'GET',
  });
}

export async function rerunInvestigation(id: string): Promise<InvestigationResponse> {
  return apiRequest<InvestigationResponse>(
    `/api/history/${encodeURIComponent(id)}/rerun`,
    { method: 'POST' },
  );
}
