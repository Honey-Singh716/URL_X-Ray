import {
  Activity,
  ArrowLeft,
  Clock,
  Globe,
  Loader2,
  Lock,
  Network,
  RotateCw,
  Server,
} from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ApiClientError } from '../api/client';
import { Card } from '../components/common/Card';
import { ErrorBanner, LoadingState } from '../components/common/FeedbackStates';
import { MetricCard } from '../components/common/MetricCard';
import { StatusBadge } from '../components/common/StatusBadge';
import { UrlInvestigateForm } from '../components/dashboard/UrlInvestigateForm';
import { HttpInspector } from '../components/http/HttpInspector';
import { OverviewPanel } from '../components/investigation/OverviewPanel';
import { NetworkInspector } from '../components/network/NetworkInspector';
import { PerformanceInspector } from '../components/performance/PerformanceInspector';
import { SecurityInspector } from '../components/security/SecurityInspector';
import {
  useInvestigationDetail,
  useRerunInvestigation,
} from '../hooks/useInvestigation';
import {
  formatDurationMs,
  formatHttpStatus,
  formatTimestamp,
} from '../utils/formatters';

type InspectorTab = 'overview' | 'network' | 'http' | 'security' | 'performance';

const TABS: { id: InspectorTab; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'network', label: 'Network' },
  { id: 'http', label: 'HTTP' },
  { id: 'security', label: 'Security' },
  { id: 'performance', label: 'Performance' },
];

export function Investigation() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<InspectorTab>('overview');

  const { data: investigation, isLoading, isError, error, refetch } =
    useInvestigationDetail(id);
  const rerunMutation = useRerunInvestigation();

  if (!id) {
    return (
      <div className="space-y-6">
        <Card className="p-6 sm:p-8 space-y-5">
          <div className="space-y-1.5">
            <h1 className="text-xl sm:text-2xl font-bold text-[var(--text-primary)]">
              Start a New Investigation
            </h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Enter any public HTTP or HTTPS URL to trace DNS, TCP, TLS, HTTP, and security
              headers in real time.
            </p>
          </div>
          <UrlInvestigateForm />
        </Card>
      </div>
    );
  }

  if (isLoading) {
    return <LoadingState message="Loading investigation results..." />;
  }

  if (isError || !investigation) {
    const apiErr = error instanceof ApiClientError ? error : null;
    return (
      <div className="space-y-4">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to History</span>
        </Link>
        <ErrorBanner
          title="Unable to Load Investigation"
          code={apiErr?.code}
          message={
            apiErr?.message ??
            (error instanceof Error ? error.message : 'Investigation could not be loaded.')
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
      </div>
    );
  }

  const handleRerun = async () => {
    if (rerunMutation.isPending) {
      return;
    }
    try {
      const nextResult = await rerunMutation.mutateAsync(investigation.id);
      setActiveTab('overview');
      navigate(`/investigate/${encodeURIComponent(nextResult.id)}`);
    } catch {
      // Handled via rerunMutation.error
    }
  };

  const rerunError = rerunMutation.error instanceof ApiClientError ? rerunMutation.error : null;

  return (
    <div className="space-y-6">
      {/* Header */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5 min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <StatusBadge status={investigation.overall_status} />
              <span className="text-xs font-mono text-[var(--text-muted)]">
                {formatTimestamp(investigation.created_at)}
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold text-[var(--text-primary)] break-all">
              {investigation.hostname}
            </h1>
            <p className="text-xs sm:text-sm font-mono text-[var(--text-secondary)] break-all">
              Target URL: {investigation.original_url}
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0 flex-wrap">
            <Link
              to="/"
              className="h-10 px-3.5 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] hover:bg-[rgba(255,255,255,0.06)] text-xs font-medium text-[var(--text-primary)] inline-flex items-center gap-1.5 transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Dashboard</span>
            </Link>

            <button
              type="button"
              disabled={rerunMutation.isPending}
              onClick={() => void handleRerun()}
              className="h-10 px-4 rounded-[var(--radius-md)] bg-[var(--accent-primary)] hover:bg-[var(--accent-primary-hover)] text-[var(--accent-primary-text)] text-xs font-semibold inline-flex items-center gap-2 transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {rerunMutation.isPending ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  <span>Re-running...</span>
                </>
              ) : (
                <>
                  <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Re-run Investigation</span>
                </>
              )}
            </button>
          </div>
        </div>

        {rerunMutation.isError && (
          <ErrorBanner
            title="Re-run Failed"
            code={rerunError?.code}
            message={
              rerunError?.message ??
              (rerunMutation.error instanceof Error
                ? rerunMutation.error.message
                : 'Failed to re-run investigation.')
            }
          />
        )}

        {investigation.stage_errors.length > 0 && (
          <div className="space-y-2">
            {investigation.stage_errors.map((err, idx) => (
              <ErrorBanner
                key={`${err.stage}-${idx}`}
                title={`Stage Issue: ${err.stage.toUpperCase()}`}
                code={err.error_code}
                message={err.error_message}
              />
            ))}
          </div>
        )}
      </Card>

      {/* 6 Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3.5">
        <MetricCard
          label="Total Duration"
          value={formatDurationMs(investigation.timing.total_ms)}
          icon={Clock}
          accentColor="var(--accent-primary)"
        />
        <MetricCard
          label="DNS Resolution"
          value={formatDurationMs(investigation.timing.dns_ms)}
          sublabel={investigation.dns.status}
          icon={Globe}
          accentColor="var(--diag-dns)"
        />
        <MetricCard
          label="TCP Connection"
          value={formatDurationMs(investigation.timing.tcp_ms)}
          sublabel={investigation.tcp.status}
          icon={Network}
          accentColor="var(--diag-tcp)"
        />
        <MetricCard
          label="TLS Handshake"
          value={formatDurationMs(investigation.timing.tls_ms)}
          sublabel={investigation.tls.tls_version ?? investigation.tls.status}
          icon={Lock}
          accentColor="var(--diag-tls)"
        />
        <MetricCard
          label="HTTP Request"
          value={formatDurationMs(investigation.timing.http_ms)}
          sublabel={investigation.http.status}
          icon={Server}
          accentColor="var(--diag-http)"
        />
        <MetricCard
          label="HTTP Status"
          value={
            investigation.http.status_code !== null
              ? String(investigation.http.status_code)
              : 'N/A'
          }
          sublabel={formatHttpStatus(
            investigation.http.status_code,
            investigation.http.reason_phrase,
          )}
          icon={Activity}
          accentColor="var(--text-primary)"
        />
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Investigation sections"
        className="flex items-center gap-2 overflow-x-auto pb-1 border-b border-[var(--border-subtle)]"
      >
        {TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveTab(tab.id)}
              className={[
                'px-4 py-2 rounded-t-[var(--radius-md)] text-xs sm:text-sm font-medium whitespace-nowrap transition-colors cursor-pointer border-b-2',
                isActive
                  ? 'border-[var(--accent-primary)] text-[var(--accent-primary)] bg-[rgba(163,230,53,0.08)]'
                  : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[rgba(255,255,255,0.04)]',
              ].join(' ')}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Active Tab Panel */}
      <div role="tabpanel">
        {activeTab === 'overview' && <OverviewPanel investigation={investigation} />}
        {activeTab === 'network' && (
          <NetworkInspector
            dns={investigation.dns}
            tcp={investigation.tcp}
            tls={investigation.tls}
          />
        )}
        {activeTab === 'http' && <HttpInspector http={investigation.http} />}
        {activeTab === 'security' && <SecurityInspector security={investigation.security} />}
        {activeTab === 'performance' && (
          <PerformanceInspector timing={investigation.timing} />
        )}
      </div>
    </div>
  );
}
