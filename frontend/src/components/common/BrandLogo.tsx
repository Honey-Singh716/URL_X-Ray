import { Crosshair } from 'lucide-react';

export function BrandLogo() {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-accent)] bg-[rgba(163,230,53,0.12)] text-[var(--accent-primary)]">
        <Crosshair className="h-5 w-5" aria-hidden="true" />
      </div>
      <div className="flex items-baseline gap-1 font-bold tracking-tight text-lg">
        <span className="text-[var(--text-primary)]">URL</span>
        <span className="text-[var(--accent-primary)]">X-RAY</span>
      </div>
    </div>
  );
}
