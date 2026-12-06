import { Globe, Lock, Network, Server } from 'lucide-react';
import { Card } from '../common/Card';

const STAGES = [
  {
    name: 'DNS Resolution',
    color: 'var(--diag-dns)',
    icon: Globe,
    description:
      'Resolves the domain name into IPv4 (A) and IPv6 (AAAA) addresses and verifies every IP against SSRF rules.',
  },
  {
    name: 'TCP Connection',
    color: 'var(--diag-tcp)',
    icon: Network,
    description:
      'Establishes a direct TCP handshake to the validated destination IP and port with a bounded timeout.',
  },
  {
    name: 'TLS Handshake',
    color: 'var(--diag-tls)',
    icon: Lock,
    description:
      'Performs strict certificate verification using SNI, inspecting TLS version, cipher suite, issuer, and expiry.',
  },
  {
    name: 'HTTP & Headers',
    color: 'var(--diag-http)',
    icon: Server,
    description:
      'Issues a bounded GET request pinned to the validated IP, traces redirects, and checks security headers.',
  },
];

export function StageGuideGrid() {
  return (
    <div className="space-y-3">
      <h2 className="text-sm font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
        Diagnostic Pipeline
      </h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {STAGES.map((stage) => {
          const Icon = stage.icon;
          return (
            <Card key={stage.name} className="p-4 space-y-2.5">
              <div className="flex items-center gap-2.5">
                <span
                  className="h-8 w-8 rounded-lg flex items-center justify-center border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]"
                  style={{ color: stage.color }}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">{stage.name}</h3>
              </div>
              <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
                {stage.description}
              </p>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
