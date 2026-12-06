import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  deleteInvestigation,
  getHistory,
  type HistoryQueryParams,
} from '../api/history';

export function useHistoryList(params: HistoryQueryParams = {}) {
  return useQuery({
    queryKey: ['history', params],
    queryFn: () => getHistory(params),
    retry: 1,
  });
}

export function useDeleteInvestigation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteInvestigation(id),
    onSuccess: (_res, id) => {
      queryClient.removeQueries({ queryKey: ['investigation', id] });
      void queryClient.invalidateQueries({ queryKey: ['history'] });
    },
  });
}
