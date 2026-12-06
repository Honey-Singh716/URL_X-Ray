import { Info } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { TimingResult } from '../../types/api';
import { formatDurationMs } from '../../utils/formatters';
import { Card } from '../common/Card';
import { StatusBadge } from '../common/StatusBadge';

interface PerformanceInspectorProps {
  timing: TimingResult;
}

const STAGE_COLORS: Record<string, string> = {
  dns: '#38bdf8',
  tcp: '#a855f7',
  tls: '#f59e0b',
  http: '#22c55e',
};

export function PerformanceInspector({ timing }: PerformanceInspectorProps) {
  const measuredStages = timing.stages.filter((s) => s.duration_ms !== null);

  return (
    <div className="space-y-6">
      {/* Measured Stage Durations Chart */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Independent Stage Timing Breakdown
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Only stages independently measured by the backend are plotted below.
            </p>
          </div>
          <div className="text-xs font-mono px-3 py-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-input)] text-[var(--text-primary)]">
            Total Observed Duration:{' '}
            <span className="text-[var(--accent-primary)] font-semibold">
              {formatDurationMs(timing.total_ms)}
            </span>
          </div>
        </div>

        {measuredStages.length > 0 ? (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={measuredStages}
                layout="vertical"
                margin={{ top: 8, right: 24, left: 16, bottom: 8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                <XAxis
                  type="number"
                  stroke="#94a3b8"
                  tick={{ fill: '#94a3b8', fontSize: 12 }}
                  unit=" ms"
                />
                <YAxis
                  type="category"
                  dataKey="label"
                  width={120}
                  stroke="#94a3b8"
                  tick={{ fill: '#e2e8f0', fontSize: 12 }}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(255,255,255,0.04)' }}
                  contentStyle={{
                    backgroundColor: '#161d27',
                    borderColor: 'rgba(255,255,255,0.14)',
                    borderRadius: '8px',
                    color: '#f1f5f9',
                    fontSize: '12px',
                  }}
                  formatter={(value: number) => [`${value} ms`, 'Measured Duration']}
                />
                <Bar dataKey="duration_ms" radius={[0, 6, 6, 0]} barSize={24}>
                  {measuredStages.map((entry) => (
                    <Cell
                      key={entry.stage}
                      fill={STAGE_COLORS[entry.stage] ?? '#a3e635'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-8 text-center text-xs sm:text-sm text-[var(--text-muted)]">
            No stage durations were available to chart for this investigation.
          </p>
        )}
      </Card>

      {/* Honest Stage-by-Stage Table */}
      <Card className="p-5 sm:p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Stage Measurements &amp; Scope
        </h2>

        <div className="space-y-3">
          {timing.stages.map((stage) => (
            <div
              key={stage.stage}
              className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2.5">
                  <span
                    className="h-2.5 w-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: STAGE_COLORS[stage.stage] ?? '#a3e635' }}
                  />
                  <span className="text-sm font-semibold text-[var(--text-primary)]">
                    {stage.label}
                  </span>
                  <StatusBadge status={stage.status} />
                </div>
                <p className="text-xs text-[var(--text-secondary)]">{stage.included_scope}</p>
                {stage.duration_ms === null && stage.unavailable_reason && (
                  <p className="text-xs text-amber-300/90">
                    Unavailable: {stage.unavailable_reason}
                  </p>
                )}
              </div>

              <div className="font-mono text-sm font-bold text-[var(--text-primary)] shrink-0">
                {stage.duration_ms !== null ? formatDurationMs(stage.duration_ms) : 'Unavailable'}
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Methodology Explanation */}
      <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 flex items-start gap-3">
        <Info className="h-5 w-5 text-[var(--accent-primary)] shrink-0 mt-0.5" aria-hidden="true" />
        <div className="space-y-1 text-xs sm:text-sm text-[var(--text-secondary)]">
          <p className="font-semibold text-[var(--text-primary)]">Measurement Methodology</p>
          <p>{timing.methodology}</p>
        </div>
      </div>
    </div>
  );
}
