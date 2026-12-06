import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  getInvestigation,
  rerunInvestigation,
  runInvestigation,
} from '../api/investigation';
import type { InvestigationResponse } from '../types/api';

export function useInvestigationDetail(id?: string) {
  return useQuery({
    queryKey: ['investigation', id],
    queryFn: () => getInvestigation(id!),
    enabled: Boolean(id),
    retry: 1,
  });
}

export function useRunInvestigation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (url: string) => runInvestigation(url),
    onSuccess: (data: InvestigationResponse) => {
      queryClient.setQueryData(['investigation', data.id], data);
      void queryClient.invalidateQueries({ queryKey: ['history'] });
    },
  });
}

export function useRerunInvestigation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => rerunInvestigation(id),
    onSuccess: (data: InvestigationResponse) => {
      queryClient.setQueryData(['investigation', data.id], data);
      void queryClient.invalidateQueries({ queryKey: ['history'] });
    },
  });
}
