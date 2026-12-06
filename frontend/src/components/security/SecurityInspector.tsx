import { Info, Shield } from 'lucide-react';
import type { SecurityResult } from '../../types/api';
import { Card } from '../common/Card';
import { EmptyState } from '../common/FeedbackStates';
import { StatusBadge } from '../common/StatusBadge';

interface SecurityInspectorProps {
  security: SecurityResult;
}

export function SecurityInspector({ security }: SecurityInspectorProps) {
  return (
    <div className="space-y-6">
      {/* Explicit Scope Disclaimer */}
      <div
        role="note"
        className="rounded-[var(--radius-md)] border border-sky-500/30 bg-sky-500/10 p-4 flex items-start gap-3"
      >
        <Info className="h-5 w-5 text-sky-400 shrink-0 mt-0.5" aria-hidden="true" />
        <div className="text-xs sm:text-sm text-sky-100 space-y-1">
          <p className="font-semibold">Basic HTTP-Header Inspection Only</p>
          <p className="text-sky-200/90">{security.disclaimer}</p>
        </div>
      </div>

      {!security.checked ? (
        <EmptyState
          title="Security Headers Unavailable"
          description={
            security.error_message ??
            'Security response headers could not be inspected because no HTTP response was received.'
          }
        />
      ) : (
        <>
          <Card className="p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] flex items-center justify-center text-[var(--accent-primary)]">
                <Shield className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Observed Security Headers
                </h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  {security.present_count} of {security.total_count} inspected standard headers
                  were present on the final HTTP response.
                </p>
              </div>
            </div>
            <span className="font-mono text-lg font-bold text-[var(--accent-primary)]">
              {security.present_count} / {security.total_count}
            </span>
          </Card>

          <div className="space-y-3">
            {security.headers.map((item) => (
              <Card key={item.name} className="p-4 sm:p-5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                  <h3 className="font-mono text-sm font-semibold text-[var(--text-primary)]">
                    {item.name}
                  </h3>
                  <StatusBadge status={item.status} />
                </div>

                <p className="text-xs sm:text-sm text-[var(--text-secondary)]">
                  {item.explanation}
                </p>

                <div className="rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 font-mono text-xs break-all">
                  {item.present && item.value ? (
                    <span className="text-[var(--text-primary)]">{item.value}</span>
                  ) : (
                    <span className="text-[var(--text-muted)]">Not present in response</span>
                  )}
                </div>

                {item.recommendation && (
                  <p className="text-xs text-amber-200/90 bg-amber-500/8 border border-amber-500/25 rounded-[var(--radius-sm)] px-3 py-2">
                    Recommendation: {item.recommendation}
                  </p>
                )}
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
