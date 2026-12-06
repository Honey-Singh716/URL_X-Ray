import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import type { InvestigationResponse } from '../../types/api';
import { formatBytes, formatDurationMs, formatHttpStatus } from '../../utils/formatters';
import { Card } from '../common/Card';
import { StatusBadge } from '../common/StatusBadge';

interface OverviewPanelProps {
  investigation: InvestigationResponse;
}

const STAGE_COLORS: Record<string, string> = {
  dns: '#38bdf8',
  tcp: '#a855f7',
  tls: '#f59e0b',
  http: '#22c55e',
};

export function OverviewPanel({ investigation }: OverviewPanelProps) {
  const { dns, tcp, tls, http, security, timing } = investigation;

  const allIps = [...dns.ipv4_addresses, ...dns.ipv6_addresses];
  const chartData = timing.stages
    .filter((stage) => stage.duration_ms !== null && stage.duration_ms > 0)
    .map((stage) => ({
      name: stage.label,
      stage: stage.stage,
      value: stage.duration_ms as number,
      color: STAGE_COLORS[stage.stage] ?? '#a3e635',
    }));

  const stageSum = chartData.reduce((acc, item) => acc + item.value, 0);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Website Overview */}
        <Card className="p-5 sm:p-6 space-y-4">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Website Overview</h2>
          <dl className="divide-y divide-[var(--border-subtle)] text-sm">
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Domain</dt>
              <dd className="font-mono text-[var(--text-primary)] break-all">
                {investigation.hostname}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Resolved IP Addresses</dt>
              <dd className="font-mono text-[var(--text-primary)] text-right break-all">
                {allIps.length > 0 ? allIps.join(', ') : 'N/A'}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Final URL</dt>
              <dd className="font-mono text-[var(--text-primary)] text-right break-all">
                {http.final_url ?? 'N/A'}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Redirect Count</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {http.status === 'skipped' ? 'N/A' : http.redirect_count}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">HTTP Status</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {formatHttpStatus(http.status_code, http.reason_phrase)}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Content Type</dt>
              <dd className="font-mono text-[var(--text-primary)] text-right break-all">
                {http.content_type ?? 'N/A'}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Response Size</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {formatBytes(http.response_size_bytes)}
              </dd>
            </div>
          </dl>
        </Card>

        {/* Independent Stage Duration Breakdown */}
        <Card className="p-5 sm:p-6 space-y-4 flex flex-col justify-between">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Measured Stage Breakdown
            </h2>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Distribution across independently measured diagnostic stages.
            </p>
          </div>

          {chartData.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={chartData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={52}
                      outerRadius={80}
                      paddingAngle={2}
                      stroke="none"
                    >
                      {chartData.map((entry) => (
                        <Cell key={entry.stage} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#161d27',
                        borderColor: 'rgba(255,255,255,0.14)',
                        borderRadius: '8px',
                        color: '#f1f5f9',
                        fontSize: '12px',
                      }}
                      formatter={(val: number) => [`${val} ms`, 'Duration']}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-2.5">
                {chartData.map((entry) => {
                  const pct = stageSum > 0 ? ((entry.value / stageSum) * 100).toFixed(1) : '0.0';
                  return (
                    <div
                      key={entry.stage}
                      className="flex items-center justify-between text-xs gap-2"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className="h-2.5 w-2.5 rounded-full shrink-0"
                          style={{ backgroundColor: entry.color }}
                        />
                        <span className="text-[var(--text-secondary)] truncate">{entry.name}</span>
                      </div>
                      <span className="font-mono text-[var(--text-primary)] shrink-0">
                        {formatDurationMs(entry.value)} ({pct}%)
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="py-10 text-center text-xs text-[var(--text-muted)]">
              No independent stage timing measurements were completed for this target.
            </div>
          )}
        </Card>
      </div>

      {/* Stage Status Summary */}
      <Card className="p-5 sm:p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">Stage Summary</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">DNS</span>
              <StatusBadge status={dns.status} />
            </div>
            <p className="text-xs font-mono text-[var(--text-secondary)]">
              {formatDurationMs(dns.duration_ms)}
            </p>
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">TCP</span>
              <StatusBadge status={tcp.status} />
            </div>
            <p className="text-xs font-mono text-[var(--text-secondary)]">
              {formatDurationMs(tcp.duration_ms)}
            </p>
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">TLS</span>
              <StatusBadge status={tls.status} />
            </div>
            <p className="text-xs font-mono text-[var(--text-secondary)]">
              {tls.tls_version ?? formatDurationMs(tls.duration_ms)}
            </p>
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">HTTP</span>
              <StatusBadge status={http.status} />
            </div>
            <p className="text-xs font-mono text-[var(--text-secondary)]">
              {formatHttpStatus(http.status_code)}
            </p>
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">Headers</span>
              <StatusBadge status={security.checked ? 'present' : 'unavailable'} />
            </div>
            <p className="text-xs font-mono text-[var(--text-secondary)]">
              {security.checked ? `${security.present_count}/${security.total_count} present` : 'N/A'}
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
