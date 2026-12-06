import {
  AlertTriangle,
  CheckCircle2,
  MinusCircle,
  SkipForward,
  XCircle,
} from 'lucide-react';
import type { OverallStatus, StageStatus } from '../../types/api';

type BadgeVariant =
  | OverallStatus
  | StageStatus
  | 'present'
  | 'warning'
  | 'missing'
  | 'verified'
  | 'not_applicable';

interface StatusBadgeProps {
  status: BadgeVariant;
  label?: string;
}

const BADGE_CONFIG: Record<
  BadgeVariant,
  { text: string; classes: string; Icon: typeof CheckCircle2 }
> = {
  completed: {
    text: 'Completed',
    classes: 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300',
    Icon: CheckCircle2,
  },
  partially_completed: {
    text: 'Partially Completed',
    classes: 'border-amber-500/35 bg-amber-500/12 text-amber-300',
    Icon: AlertTriangle,
  },
  failed: {
    text: 'Failed',
    classes: 'border-red-500/35 bg-red-500/12 text-red-300',
    Icon: XCircle,
  },
  success: {
    text: 'Success',
    classes: 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300',
    Icon: CheckCircle2,
  },
  skipped: {
    text: 'Skipped',
    classes: 'border-slate-500/35 bg-slate-500/12 text-slate-300',
    Icon: SkipForward,
  },
  unavailable: {
    text: 'Unavailable',
    classes: 'border-slate-500/35 bg-slate-500/12 text-slate-300',
    Icon: MinusCircle,
  },
  present: {
    text: 'Present',
    classes: 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300',
    Icon: CheckCircle2,
  },
  warning: {
    text: 'Review',
    classes: 'border-amber-500/35 bg-amber-500/12 text-amber-300',
    Icon: AlertTriangle,
  },
  missing: {
    text: 'Missing',
    classes: 'border-red-500/35 bg-red-500/12 text-red-300',
    Icon: XCircle,
  },
  verified: {
    text: 'Verified',
    classes: 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300',
    Icon: CheckCircle2,
  },
  not_applicable: {
    text: 'Not Applicable',
    classes: 'border-slate-500/35 bg-slate-500/12 text-slate-300',
    Icon: MinusCircle,
  },
};

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const cfg = BADGE_CONFIG[status] ?? BADGE_CONFIG.unavailable;
  const Icon = cfg.Icon;

  return (
    <span
      className={[
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-xs font-medium whitespace-nowrap',
        cfg.classes,
      ].join(' ')}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label ?? cfg.text}</span>
    </span>
  );
}
