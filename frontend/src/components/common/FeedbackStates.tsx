import { AlertCircle, Inbox, Loader2 } from 'lucide-react';
import type { ReactNode } from 'react';
import { Card } from './Card';

export function LoadingState({ message = 'Loading diagnostic data...' }: { message?: string }) {
  return (
    <Card className="p-8 flex flex-col items-center justify-center text-center gap-3">
      <Loader2 className="h-7 w-7 animate-spin text-[var(--accent-primary)]" aria-hidden="true" />
      <p className="text-sm text-[var(--text-secondary)]">{message}</p>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Card className="p-8 flex flex-col items-center justify-center text-center gap-2.5">
      <div className="h-11 w-11 rounded-full bg-[var(--bg-surface-elevated)] border border-[var(--border-subtle)] flex items-center justify-center text-[var(--text-muted)]">
        <Inbox className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-[var(--text-primary)]">{title}</h3>
      <p className="text-xs sm:text-sm text-[var(--text-secondary)] max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </Card>
  );
}

export function ErrorBanner({
  title = 'Request Failed',
  message,
  code,
  action,
}: {
  title?: string;
  message: string;
  code?: string;
  action?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="rounded-[var(--radius-md)] border border-red-500/35 bg-red-500/10 px-4 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <p className="text-sm font-semibold text-red-200">{title}</p>
            {code && (
              <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-red-500/20 text-red-300 border border-red-500/30">
                {code}
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs sm:text-sm text-red-200/90">{message}</p>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}
