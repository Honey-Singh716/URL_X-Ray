import type { LucideIcon } from 'lucide-react';
import { Card } from './Card';

interface MetricCardProps {
  label: string;
  value: string;
  sublabel?: string;
  icon: LucideIcon;
  accentColor?: string;
}

export function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accentColor = 'var(--accent-primary)',
}: MetricCardProps) {
  return (
    <Card className="p-4 flex items-start gap-3.5">
      <div
        className="h-10 w-10 rounded-lg flex items-center justify-center shrink-0 border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]"
        style={{ color: accentColor }}
      >
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-[var(--text-secondary)] truncate">{label}</p>
        <p className="mt-0.5 text-lg font-bold font-mono text-[var(--text-primary)] truncate">
          {value}
        </p>
        {sublabel && (
          <p className="mt-0.5 text-xs text-[var(--text-muted)] truncate">{sublabel}</p>
        )}
      </div>
    </Card>
  );
}
