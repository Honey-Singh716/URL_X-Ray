import { apiRequest } from './client';
import type {
  DeleteInvestigationResponse,
  HistoryListResponse,
  OverallStatus,
} from '../types/api';

export interface HistoryQueryParams {
  search?: string;
  status?: OverallStatus | '';
  sort?: 'newest' | 'oldest';
  limit?: number;
  offset?: number;
}

export async function getHistory(
  params: HistoryQueryParams = {},
): Promise<HistoryListResponse> {
  const query = new URLSearchParams();
  if (params.search?.trim()) {
    query.set('search', params.search.trim());
  }
  if (params.status) {
    query.set('status', params.status);
  }
  if (params.sort) {
    query.set('sort', params.sort);
  }
  if (params.limit !== undefined) {
    query.set('limit', String(params.limit));
  }
  if (params.offset !== undefined) {
    query.set('offset', String(params.offset));
  }

  const suffix = query.toString() ? `?${query.toString()}` : '';
  return apiRequest<HistoryListResponse>(`/api/history${suffix}`, { method: 'GET' });
}

export async function deleteInvestigation(
  id: string,
): Promise<DeleteInvestigationResponse> {
  return apiRequest<DeleteInvestigationResponse>(
    `/api/history/${encodeURIComponent(id)}`,
    { method: 'DELETE' },
  );
}
