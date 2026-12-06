import { Globe, Lock, Network } from 'lucide-react';
import type { DnsResult, TcpResult, TlsResult } from '../../types/api';
import { formatDurationMs, formatTimestamp } from '../../utils/formatters';
import { Card } from '../common/Card';
import { ErrorBanner } from '../common/FeedbackStates';
import { StatusBadge } from '../common/StatusBadge';

interface NetworkInspectorProps {
  dns: DnsResult;
  tcp: TcpResult;
  tls: TlsResult;
}

export function NetworkInspector({ dns, tcp, tls }: NetworkInspectorProps) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Left column: DNS + TCP */}
      <div className="space-y-6">
        <Card className="p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Globe className="h-5 w-5 text-[var(--diag-dns)]" aria-hidden="true" />
              <h2 className="text-base font-semibold text-[var(--text-primary)]">DNS Resolution</h2>
            </div>
            <StatusBadge status={dns.status} />
          </div>

          <dl className="divide-y divide-[var(--border-subtle)] text-sm">
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Hostname</dt>
              <dd className="font-mono text-[var(--text-primary)] break-all">{dns.hostname}</dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Lookup Duration</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {formatDurationMs(dns.duration_ms)}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col gap-1.5">
              <dt className="text-[var(--text-secondary)]">Resolved IPv4 Addresses</dt>
              <dd className="font-mono text-xs text-[var(--text-primary)] flex flex-wrap gap-1.5">
                {dns.ipv4_addresses.length > 0 ? (
                  dns.ipv4_addresses.map((ip) => (
                    <span
                      key={ip}
                      className="px-2 py-0.5 rounded bg-[var(--bg-input)] border border-[var(--border-subtle)]"
                    >
                      {ip}
                    </span>
                  ))
                ) : (
                  <span className="text-[var(--text-muted)]">None</span>
                )}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col gap-1.5">
              <dt className="text-[var(--text-secondary)]">Resolved IPv6 Addresses</dt>
              <dd className="font-mono text-xs text-[var(--text-primary)] flex flex-wrap gap-1.5">
                {dns.ipv6_addresses.length > 0 ? (
                  dns.ipv6_addresses.map((ip) => (
                    <span
                      key={ip}
                      className="px-2 py-0.5 rounded bg-[var(--bg-input)] border border-[var(--border-subtle)] break-all"
                    >
                      {ip}
                    </span>
                  ))
                ) : (
                  <span className="text-[var(--text-muted)]">None</span>
                )}
              </dd>
            </div>
          </dl>

          {dns.error_message && (
            <ErrorBanner
              title={dns.status === 'failed' ? 'DNS Resolution Error' : 'DNS Note'}
              code={dns.error_code ?? undefined}
              message={dns.error_message}
            />
          )}
        </Card>

        <Card className="p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Network className="h-5 w-5 text-[var(--diag-tcp)]" aria-hidden="true" />
              <h2 className="text-base font-semibold text-[var(--text-primary)]">TCP Connection</h2>
            </div>
            <StatusBadge status={tcp.status} />
          </div>

          <dl className="divide-y divide-[var(--border-subtle)] text-sm">
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Destination IP</dt>
              <dd className="font-mono text-[var(--text-primary)] break-all">
                {tcp.target_ip ?? 'N/A'}
              </dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Destination Port</dt>
              <dd className="font-mono text-[var(--text-primary)]">{tcp.port ?? 'N/A'}</dd>
            </div>
            <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
              <dt className="text-[var(--text-secondary)]">Connection Duration</dt>
              <dd className="font-mono text-[var(--text-primary)]">
                {formatDurationMs(tcp.duration_ms)}
              </dd>
            </div>
          </dl>

          {tcp.error_message && (
            <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-input)] p-3 text-xs text-[var(--text-secondary)]">
              {tcp.error_code && (
                <span className="font-mono text-red-300 mr-2">[{tcp.error_code}]</span>
              )}
              <span>{tcp.error_message}</span>
            </div>
          )}
        </Card>
      </div>

      {/* Right column: TLS & Certificate */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Lock className="h-5 w-5 text-[var(--diag-tls)]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              TLS Handshake &amp; Certificate
            </h2>
          </div>
          <StatusBadge status={tls.status} />
        </div>

        <dl className="divide-y divide-[var(--border-subtle)] text-sm">
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1 items-start sm:items-center">
            <dt className="text-[var(--text-secondary)]">Certificate Verification</dt>
            <dd>
              <StatusBadge status={tls.verification_status} />
            </dd>
          </div>
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
            <dt className="text-[var(--text-secondary)]">Handshake Duration</dt>
            <dd className="font-mono text-[var(--text-primary)]">
              {formatDurationMs(tls.duration_ms)}
            </dd>
          </div>
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
            <dt className="text-[var(--text-secondary)]">TLS Version</dt>
            <dd className="font-mono text-[var(--text-primary)]">{tls.tls_version ?? 'N/A'}</dd>
          </div>
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
            <dt className="text-[var(--text-secondary)]">Cipher Suite</dt>
            <dd className="font-mono text-[var(--text-primary)] text-right break-all">
              {tls.cipher_suite
                ? `${tls.cipher_suite}${tls.cipher_bits ? ` (${tls.cipher_bits}-bit)` : ''}`
                : 'N/A'}
            </dd>
          </div>
          <div className="py-2.5 flex flex-col gap-1">
            <dt className="text-[var(--text-secondary)]">Certificate Subject</dt>
            <dd className="font-mono text-xs text-[var(--text-primary)] break-all">
              {tls.subject ?? 'N/A'}
            </dd>
          </div>
          <div className="py-2.5 flex flex-col gap-1">
            <dt className="text-[var(--text-secondary)]">Certificate Issuer</dt>
            <dd className="font-mono text-xs text-[var(--text-primary)] break-all">
              {tls.issuer ?? 'N/A'}
            </dd>
          </div>
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
            <dt className="text-[var(--text-secondary)]">Validity Start</dt>
            <dd className="font-mono text-xs text-[var(--text-primary)]">
              {formatTimestamp(tls.valid_from)}
            </dd>
          </div>
          <div className="py-2.5 flex flex-col sm:flex-row sm:justify-between gap-1">
            <dt className="text-[var(--text-secondary)]">Certificate Expiration</dt>
            <dd className="font-mono text-xs text-[var(--text-primary)]">
              {formatTimestamp(tls.valid_until)}
            </dd>
          </div>
          {tls.san_names.length > 0 && (
            <div className="py-2.5 flex flex-col gap-1.5">
              <dt className="text-[var(--text-secondary)]">Subject Alternative Names (SANs)</dt>
              <dd className="font-mono text-xs text-[var(--text-primary)] flex flex-wrap gap-1.5">
                {tls.san_names.slice(0, 12).map((san) => (
                  <span
                    key={san}
                    className="px-2 py-0.5 rounded bg-[var(--bg-input)] border border-[var(--border-subtle)]"
                  >
                    {san}
                  </span>
                ))}
                {tls.san_names.length > 12 && (
                  <span className="text-[var(--text-muted)]">
                    +{tls.san_names.length - 12} more
                  </span>
                )}
              </dd>
            </div>
          )}
        </dl>

        {tls.error_message && (
          <div
            className={[
              'rounded-[var(--radius-md)] border p-3 text-xs',
              tls.status === 'failed'
                ? 'border-red-500/35 bg-red-500/10 text-red-200'
                : 'border-[var(--border-subtle)] bg-[var(--bg-input)] text-[var(--text-secondary)]',
            ].join(' ')}
          >
            {tls.error_code && (
              <span className="font-mono font-semibold mr-2">[{tls.error_code}]</span>
            )}
            <span>{tls.error_message}</span>
          </div>
        )}
      </Card>
    </div>
  );
}
