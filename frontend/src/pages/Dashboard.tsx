import { ArrowRight, CheckCircle2, Clock, History, Radar, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card } from '../components/common/Card';
import { EmptyState, ErrorBanner, LoadingState } from '../components/common/FeedbackStates';
import { StatusBadge } from '../components/common/StatusBadge';
import { StageGuideGrid } from '../components/dashboard/StageGuideGrid';
import { UrlInvestigateForm } from '../components/dashboard/UrlInvestigateForm';
import { useHistoryList } from '../hooks/useHistory';
import { formatDurationMs, formatHttpStatus, formatTimestamp } from '../utils/formatters';

export function Dashboard() {
  const { data: recentData, isLoading, isError, error, refetch } = useHistoryList({
    sort: 'newest',
    limit: 5,
    offset: 0,
  });

  const { data: allSummary } = useHistoryList({ limit: 100, offset: 0 });
  const totalCount = allSummary?.total ?? recentData?.total ?? 0;
  const completedCount =
    allSummary?.items.filter((item) => item.overall_status === 'completed').length ?? 0;
  const partialOrFailedCount =
    allSummary?.items.filter((item) => item.overall_status !== 'completed').length ?? 0;

  return (
    <div className="space-y-8">
      {/* Hero & Investigation Launcher */}
      <Card className="p-6 sm:p-8">
        <div className="max-w-3xl space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[var(--border-accent)] bg-[rgba(163,230,53,0.1)] text-[var(--accent-primary)] text-xs font-medium">
            <Radar className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Live Network Intelligence</span>
          </div>

          <div className="space-y-2">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text-primary)]">
              See what happens behind every URL.
            </h1>
            <p className="text-sm sm:text-base text-[var(--text-secondary)]">
              Inspect real DNS resolution, TCP handshake latency, TLS certificate verification,
              HTTP redirect chains, response headers, and security header posture from the server.
            </p>
          </div>

          <UrlInvestigateForm />
        </div>
      </Card>

      {/* Summary of Previous Investigations */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-4 flex items-center gap-3.5">
          <div className="h-10 w-10 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] flex items-center justify-center text-[var(--accent-primary)]">
            <History className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-xs text-[var(--text-secondary)]">Saved Investigations</p>
            <p className="text-xl font-bold font-mono text-[var(--text-primary)]">{totalCount}</p>
          </div>
        </Card>

        <Card className="p-4 flex items-center gap-3.5">
          <div className="h-10 w-10 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] flex items-center justify-center text-emerald-400">
            <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-xs text-[var(--text-secondary)]">Completed (Recent 100)</p>
            <p className="text-xl font-bold font-mono text-[var(--text-primary)]">
              {completedCount}
            </p>
          </div>
        </Card>

        <Card className="p-4 flex items-center gap-3.5">
          <div className="h-10 w-10 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] flex items-center justify-center text-amber-400">
            <XCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-xs text-[var(--text-secondary)]">Partial / Failed (Recent 100)</p>
            <p className="text-xl font-bold font-mono text-[var(--text-primary)]">
              {partialOrFailedCount}
            </p>
          </div>
        </Card>
      </div>

      {/* Recent Investigations */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Recent Investigations
          </h2>
          <Link
            to="/history"
            className="text-xs font-medium text-[var(--accent-primary)] hover:text-[var(--accent-primary-hover)] inline-flex items-center gap-1"
          >
            <span>View all history</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>

        {isLoading && <LoadingState message="Loading recent investigations..." />}

        {isError && (
          <ErrorBanner
            title="Could Not Load Recent Investigations"
            message={
              error instanceof Error
                ? error.message
                : 'Unable to fetch saved investigations from backend.'
            }
            action={
              <button
                type="button"
                onClick={() => void refetch()}
                className="px-3 py-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-elevated)] cursor-pointer"
              >
                Retry
              </button>
            }
          />
        )}

        {!isLoading && !isError && recentData && recentData.items.length === 0 && (
          <EmptyState
            title="No investigations yet"
            description="Enter a public HTTP or HTTPS URL above to run your first live network diagnostic."
          />
        )}

        {!isLoading && !isError && recentData && recentData.items.length > 0 && (
          <Card className="divide-y divide-[var(--border-subtle)] overflow-hidden">
            {recentData.items.map((item) => (
              <Link
                key={item.id}
                to={`/investigate/${encodeURIComponent(item.id)}`}
                className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 hover:bg-[rgba(255,255,255,0.03)] transition-colors"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="font-semibold text-sm text-[var(--text-primary)] truncate">
                      {item.hostname}
                    </span>
                    <StatusBadge status={item.overall_status} />
                  </div>
                  <p className="text-xs font-mono text-[var(--text-muted)] truncate">
                    {item.original_url}
                  </p>
                </div>

                <div className="flex items-center gap-4 text-xs shrink-0 text-[var(--text-secondary)]">
                  <span className="font-mono">
                    HTTP: {formatHttpStatus(item.http_status_code)}
                  </span>
                  <span className="inline-flex items-center gap-1 font-mono text-[var(--accent-primary)]">
                    <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                    {formatDurationMs(item.total_duration_ms)}
                  </span>
                  <span className="hidden md:inline text-[var(--text-muted)]">
                    {formatTimestamp(item.created_at)}
                  </span>
                </div>
              </Link>
            ))}
          </Card>
        )}
      </div>

      {/* Diagnostic Stage Overview */}
      <StageGuideGrid />
    </div>
  );
}
