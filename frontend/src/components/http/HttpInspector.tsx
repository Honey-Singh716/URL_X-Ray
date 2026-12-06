import { ArrowRight, Search, ShieldOff } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { HttpResult } from '../../types/api';
import { formatBytes, formatDurationMs, formatHttpStatus } from '../../utils/formatters';
import { Card } from '../common/Card';
import { ErrorBanner } from '../common/FeedbackStates';
import { StatusBadge } from '../common/StatusBadge';

interface HttpInspectorProps {
  http: HttpResult;
}

export function HttpInspector({ http }: HttpInspectorProps) {
  const [headerQuery, setHeaderQuery] = useState('');

  const filteredHeaders = useMemo(() => {
    const q = headerQuery.trim().toLowerCase();
    if (!q) {
      return http.headers;
    }
    return http.headers.filter(
      (item) =>
        item.name.toLowerCase().includes(q) ||
        item.value.toLowerCase().includes(q) ||
        (item.description ?? '').toLowerCase().includes(q),
    );
  }, [http.headers, headerQuery]);

  return (
    <div className="space-y-6">
      {http.status !== 'success' && http.error_message && (
        <ErrorBanner
          title={http.status === 'failed' ? 'HTTP Request Failed' : 'HTTP Stage Skipped'}
          code={http.error_code ?? undefined}
          message={http.error_message}
        />
      )}

      {/* HTTP Summary */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            HTTP Response Summary
          </h2>
          <StatusBadge status={http.status} />
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">HTTP Status Code</dt>
            <dd className="mt-1 font-mono font-semibold text-[var(--text-primary)]">
              {formatHttpStatus(http.status_code, http.reason_phrase)}
            </dd>
          </div>
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">HTTP Method</dt>
            <dd className="mt-1 font-mono font-semibold text-[var(--text-primary)]">
              {http.method}
            </dd>
          </div>
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">Response Duration</dt>
            <dd className="mt-1 font-mono font-semibold text-[var(--text-primary)]">
              {formatDurationMs(http.duration_ms)}
            </dd>
          </div>
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">Content Type</dt>
            <dd className="mt-1 font-mono text-xs text-[var(--text-primary)] break-all">
              {http.content_type ?? 'N/A'}
            </dd>
          </div>
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">Response Size</dt>
            <dd className="mt-1 font-mono font-semibold text-[var(--text-primary)]">
              {formatBytes(http.response_size_bytes)}
            </dd>
          </div>
          <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5">
            <dt className="text-xs text-[var(--text-muted)]">Final URL</dt>
            <dd className="mt-1 font-mono text-xs text-[var(--text-primary)] break-all">
              {http.final_url ?? 'N/A'}
            </dd>
          </div>
        </dl>
      </Card>

      {/* Redirect Chain */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Redirect Chain</h2>
          <span className="text-xs font-mono text-[var(--text-secondary)]">
            {http.redirect_count} {http.redirect_count === 1 ? 'hop' : 'hops'}
          </span>
        </div>

        {http.redirect_chain.length === 0 ? (
          <p className="text-xs sm:text-sm text-[var(--text-muted)]">
            {http.status === 'skipped'
              ? 'No redirect trace available because the HTTP stage did not execute.'
              : 'No HTTP redirects were observed.'}
          </p>
        ) : (
          <ol className="space-y-2.5">
            {http.redirect_chain.map((hop, idx) => (
              <li
                key={`${hop.url}-${idx}`}
                className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3.5 text-xs space-y-1.5"
              >
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono font-semibold px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Hop {idx + 1} · HTTP {hop.status_code}
                  </span>
                  {hop.resolved_ip && (
                    <span className="font-mono text-[var(--text-muted)]">
                      IP: {hop.resolved_ip}
                    </span>
                  )}
                </div>
                <div className="flex flex-col sm:flex-row sm:items-center gap-1.5 font-mono text-[var(--text-secondary)] break-all">
                  <span>{hop.url}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-[var(--accent-primary)] shrink-0 hidden sm:inline" />
                  <span className="text-[var(--text-primary)]">{hop.location}</span>
                </div>
              </li>
            ))}
          </ol>
        )}
      </Card>

      {/* Searchable Headers Table */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Response Headers ({http.headers.length})
            </h2>
            <p className="text-xs text-[var(--text-muted)]">
              Sensitive headers (such as cookies or authorization tokens) are redacted before
              storage and display.
            </p>
          </div>

          <div className="relative w-full sm:w-72">
            <Search
              className="h-4 w-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <label htmlFor="headers-search" className="sr-only">
              Search response headers
            </label>
            <input
              id="headers-search"
              type="search"
              value={headerQuery}
              onChange={(e) => setHeaderQuery(e.target.value)}
              placeholder="Filter headers..."
              className="w-full h-9 pl-9 pr-3 rounded-[var(--radius-md)] border border-[var(--border-strong)] bg-[var(--bg-input)] text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
            />
          </div>
        </div>

        {http.headers.length === 0 ? (
          <p className="text-xs sm:text-sm text-[var(--text-muted)]">
            No response headers were collected.
          </p>
        ) : filteredHeaders.length === 0 ? (
          <p className="text-xs sm:text-sm text-[var(--text-muted)]">
            No headers matched "{headerQuery}".
          </p>
        ) : (
          <div className="overflow-x-auto rounded-[var(--radius-md)] border border-[var(--border-subtle)]">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)]">
                  <th className="py-2.5 px-3 font-semibold whitespace-nowrap">Header Name</th>
                  <th className="py-2.5 px-3 font-semibold">Header Value</th>
                  <th className="py-2.5 px-3 font-semibold">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {filteredHeaders.map((header, idx) => (
                  <tr
                    key={`${header.name}-${idx}`}
                    className="hover:bg-[rgba(255,255,255,0.02)] align-top"
                  >
                    <td className="py-2.5 px-3 font-mono text-[var(--accent-primary)] whitespace-nowrap">
                      {header.name}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[var(--text-primary)] break-all max-w-md">
                      {header.redacted ? (
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded border border-amber-500/35 bg-amber-500/12 text-amber-300">
                          <ShieldOff className="h-3 w-3" aria-hidden="true" />
                          <span>{header.value}</span>
                        </span>
                      ) : (
                        header.value
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-[var(--text-secondary)] min-w-[220px]">
                      {header.description ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
