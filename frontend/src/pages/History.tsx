import { Eye, Loader2, RotateCw, Search, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiClientError } from '../api/client';
import { Card } from '../components/common/Card';
import { EmptyState, ErrorBanner, LoadingState } from '../components/common/FeedbackStates';
import { StatusBadge } from '../components/common/StatusBadge';
import { useDeleteInvestigation, useHistoryList } from '../hooks/useHistory';
import { useRerunInvestigation } from '../hooks/useInvestigation';
import type { OverallStatus } from '../types/api';
import { formatDurationMs, formatHttpStatus, formatTimestamp } from '../utils/formatters';

const PAGE_SIZE = 15;

export function History() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<OverallStatus | ''>('');
  const [sortOrder, setSortOrder] = useState<'newest' | 'oldest'>('newest');
  const [offset, setOffset] = useState(0);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [activeRerunId, setActiveRerunId] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useHistoryList({
    search,
    status: statusFilter,
    sort: sortOrder,
    limit: PAGE_SIZE,
    offset,
  });

  const deleteMutation = useDeleteInvestigation();
  const rerunMutation = useRerunInvestigation();

  const handleRerun = async (id: string) => {
    if (rerunMutation.isPending) {
      return;
    }
    setActiveRerunId(id);
    try {
      const result = await rerunMutation.mutateAsync(id);
      navigate(`/investigate/${encodeURIComponent(result.id)}`);
    } catch {
      // Handled via rerunMutation.error
    } finally {
      setActiveRerunId(null);
    }
  };

  const handleDelete = async (id: string) => {
    if (deleteMutation.isPending) {
      return;
    }
    try {
      await deleteMutation.mutateAsync(id);
      setConfirmDeleteId(null);
    } catch {
      // Handled via deleteMutation.error
    }
  };

  const total = data?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  const actionError =
    (rerunMutation.error instanceof ApiClientError ? rerunMutation.error : null) ??
    (deleteMutation.error instanceof ApiClientError ? deleteMutation.error : null);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-[var(--text-primary)]">
            Investigation History
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)]">
            Browse, filter, re-run, or remove saved URL diagnostics.
          </p>
        </div>

        <Link
          to="/"
          className="h-10 px-4 rounded-[var(--radius-md)] bg-[var(--accent-primary)] hover:bg-[var(--accent-primary-hover)] text-[var(--accent-primary-text)] text-xs font-semibold inline-flex items-center justify-center shrink-0"
        >
          New Investigation
        </Link>
      </div>

      {/* Filters */}
      <Card className="p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="relative">
          <Search
            className="h-4 w-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <label htmlFor="history-search" className="sr-only">
            Search by domain
          </label>
          <input
            id="history-search"
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
            placeholder="Search by domain..."
            className="w-full h-10 pl-9 pr-3 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-input)] text-xs sm:text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
          />
        </div>

        <div>
          <label htmlFor="history-status-filter" className="sr-only">
            Filter by result status
          </label>
          <select
            id="history-status-filter"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as OverallStatus | '');
              setOffset(0);
            }}
            className="w-full h-10 px-3 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-input)] text-xs sm:text-sm text-[var(--text-primary)]"
          >
            <option value="">All statuses</option>
            <option value="completed">Completed</option>
            <option value="partially_completed">Partially Completed</option>
            <option value="failed">Failed</option>
          </select>
        </div>

        <div>
          <label htmlFor="history-sort" className="sr-only">
            Sort investigations by date
          </label>
          <select
            id="history-sort"
            value={sortOrder}
            onChange={(e) => {
              setSortOrder(e.target.value as 'newest' | 'oldest');
              setOffset(0);
            }}
            className="w-full h-10 px-3 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-input)] text-xs sm:text-sm text-[var(--text-primary)]"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </div>
      </Card>

      {(rerunMutation.isError || deleteMutation.isError) && (
        <ErrorBanner
          title="Action Failed"
          code={actionError?.code}
          message={
            actionError?.message ?? 'An error occurred while updating investigation history.'
          }
        />
      )}

      {isLoading && <LoadingState message="Loading investigation history..." />}

      {isError && (
        <ErrorBanner
          title="Failed to Load History"
          message={
            error instanceof Error
              ? error.message
              : 'Could not retrieve investigation history from backend.'
          }
          action={
            <button
              type="button"
              onClick={() => void refetch()}
              className="px-3 py-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-medium text-[var(--text-primary)] cursor-pointer"
            >
              Retry
            </button>
          }
        />
      )}

      {!isLoading && !isError && data && data.items.length === 0 && (
        <EmptyState
          title="No matching investigations"
          description={
            search || statusFilter
              ? 'Try clearing your domain search or status filter.'
              : 'Run your first investigation from the Dashboard to build your diagnostic history.'
          }
          action={
            search || statusFilter ? (
              <button
                type="button"
                onClick={() => {
                  setSearch('');
                  setStatusFilter('');
                  setOffset(0);
                }}
                className="px-4 py-2 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-xs font-medium text-[var(--text-primary)] cursor-pointer"
              >
                Reset Filters
              </button>
            ) : (
              <Link
                to="/"
                className="px-4 py-2 rounded-[var(--radius-md)] bg-[var(--accent-primary)] text-[var(--accent-primary-text)] text-xs font-semibold"
              >
                Investigate a URL
              </Link>
            )
          }
        />
      )}

      {!isLoading && !isError && data && data.items.length > 0 && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs sm:text-sm">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] text-xs">
                  <th className="py-3 px-4 font-semibold">Target URL</th>
                  <th className="py-3 px-4 font-semibold whitespace-nowrap">HTTP Status</th>
                  <th className="py-3 px-4 font-semibold whitespace-nowrap">Date</th>
                  <th className="py-3 px-4 font-semibold whitespace-nowrap">Duration</th>
                  <th className="py-3 px-4 font-semibold whitespace-nowrap">Result Status</th>
                  <th className="py-3 px-4 font-semibold text-right whitespace-nowrap">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {data.items.map((item) => {
                  const isRerunning = rerunMutation.isPending && activeRerunId === item.id;
                  const isConfirming = confirmDeleteId === item.id;

                  return (
                    <tr
                      key={item.id}
                      className="hover:bg-[rgba(255,255,255,0.025)] transition-colors"
                    >
                      <td className="py-3.5 px-4 max-w-xs">
                        <Link
                          to={`/investigate/${encodeURIComponent(item.id)}`}
                          className="block group"
                        >
                          <p className="font-semibold text-[var(--text-primary)] group-hover:text-[var(--accent-primary)] truncate">
                            {item.hostname}
                          </p>
                          <p className="text-xs font-mono text-[var(--text-muted)] truncate">
                            {item.original_url}
                          </p>
                        </Link>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-[var(--text-primary)] whitespace-nowrap">
                        {formatHttpStatus(item.http_status_code)}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-[var(--text-secondary)] whitespace-nowrap">
                        {formatTimestamp(item.created_at)}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-[var(--accent-primary)] whitespace-nowrap">
                        {formatDurationMs(item.total_duration_ms)}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <StatusBadge status={item.overall_status} />
                      </td>
                      <td className="py-3.5 px-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center justify-end gap-2">
                          <Link
                            to={`/investigate/${encodeURIComponent(item.id)}`}
                            className="p-1.5 rounded-md border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--border-strong)]"
                            title="View investigation"
                            aria-label={`View investigation for ${item.hostname}`}
                          >
                            <Eye className="h-4 w-4" aria-hidden="true" />
                          </Link>

                          <button
                            type="button"
                            disabled={rerunMutation.isPending}
                            onClick={() => void handleRerun(item.id)}
                            className="p-1.5 rounded-md border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--accent-primary)] hover:border-[var(--border-accent)] cursor-pointer disabled:opacity-50"
                            title="Re-run investigation"
                            aria-label={`Re-run investigation for ${item.hostname}`}
                          >
                            {isRerunning ? (
                              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                            ) : (
                              <RotateCw className="h-4 w-4" aria-hidden="true" />
                            )}
                          </button>

                          {isConfirming ? (
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                disabled={deleteMutation.isPending}
                                onClick={() => void handleDelete(item.id)}
                                className="px-2 py-1 rounded text-xs font-semibold bg-red-500/20 text-red-300 border border-red-500/40 hover:bg-red-500/30 cursor-pointer"
                              >
                                Confirm
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteId(null)}
                                className="px-2 py-1 rounded text-xs text-[var(--text-secondary)] border border-[var(--border-subtle)] cursor-pointer"
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(item.id)}
                              className="p-1.5 rounded-md border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-red-400 hover:border-red-500/40 cursor-pointer"
                              title="Delete investigation"
                              aria-label={`Delete investigation for ${item.hostname}`}
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="px-4 py-3 border-t border-[var(--border-subtle)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>
              Showing {offset + 1}–{Math.min(offset + data.items.length, total)} of {total}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={!hasPrev}
                onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                className="px-3 py-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={!hasNext}
                onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                className="px-3 py-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
