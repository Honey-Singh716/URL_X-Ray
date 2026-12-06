import { Clock, Lock, ShieldCheck } from 'lucide-react';
import { Card } from '../components/common/Card';

export function About() {
  return (
    <div className="space-y-6 max-w-4xl">
      <Card className="p-6 sm:p-8 space-y-3">
        <h1 className="text-xl sm:text-2xl font-bold text-[var(--text-primary)]">
          About URL X-RAY
        </h1>
        <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
          URL X-RAY is a developer network diagnostic platform that traces how a website connects,
          authenticates, redirects, and responds from the backend server — preserving completed
          stage telemetry even when downstream stages fail.
        </p>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card className="p-5 space-y-2">
          <div className="flex items-center gap-2 text-[var(--accent-primary)]">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">SSRF Protection</h2>
          </div>
          <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
            Restricts targets to HTTP/HTTPS on approved ports, blocks localhost, private,
            link-local, multicast, and cloud metadata IPs, validates every redirect hop, and pins
            connections to the validated IP to defend against DNS rebinding.
          </p>
        </Card>

        <Card className="p-5 space-y-2">
          <div className="flex items-center gap-2 text-[var(--diag-tls)]">
            <Lock className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Strict Verification &amp; Sanitization
            </h2>
          </div>
          <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
            TLS certificate verification is always enforced. Sensitive headers such as
            Authorization, Cookie, Set-Cookie, and API keys are redacted before display or storage,
            and response bodies are bounded and never stored.
          </p>
        </Card>

        <Card className="p-5 space-y-2">
          <div className="flex items-center gap-2 text-[var(--diag-dns)]">
            <Clock className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Honest Timing Attribution
            </h2>
          </div>
          <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
            Each stage (DNS, TCP, TLS, HTTP) is measured independently with a monotonic clock
            (`time.perf_counter`). Unavailable stages are reported explicitly rather than derived or
            estimated.
          </p>
        </Card>
      </div>
    </div>
  );
}
