import { useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  History,
  Info,
  LayoutDashboard,
  Menu,
  Radar,
  X,
} from 'lucide-react';
import { BrandLogo } from '../common/BrandLogo';
import { useHealth } from '../../hooks/useHealth';

interface AppShellProps {
  children: ReactNode;
}

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/investigate', label: 'Investigate', icon: Radar, end: false },
  { to: '/history', label: 'History', icon: History, end: false },
  { to: '/about', label: 'About', icon: Info, end: false },
];

export function AppShell({ children }: AppShellProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { data: health, isLoading, isError } = useHealth();

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)]">
        <div className="h-16 px-5 flex items-center border-b border-[var(--border-subtle)]">
          <NavLink to="/" aria-label="URL X-RAY Home">
            <BrandLogo />
          </NavLink>
        </div>

        <nav className="flex-1 px-3 py-5 space-y-1" aria-label="Primary navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  [
                    'flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-[rgba(163,230,53,0.14)] text-[var(--accent-primary)] border border-[var(--border-accent)]'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[rgba(255,255,255,0.04)] border border-transparent',
                  ].join(' ')
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[var(--border-subtle)] text-xs text-[var(--text-muted)]">
          <p className="font-medium text-[var(--text-secondary)]">URL X-RAY</p>
          <p className="mt-0.5">See what happens behind every URL.</p>
        </div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Mobile Drawer */}
      <aside
        className={[
          'fixed inset-y-0 left-0 z-50 w-64 bg-[var(--bg-sidebar)] border-r border-[var(--border-subtle)] transform transition-transform duration-200 lg:hidden flex flex-col',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full',
        ].join(' ')}
        aria-label="Mobile navigation drawer"
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-[var(--border-subtle)]">
          <BrandLogo />
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="p-1.5 rounded-md text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[rgba(255,255,255,0.06)]"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-5 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  [
                    'flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-[rgba(163,230,53,0.14)] text-[var(--accent-primary)] border border-[var(--border-accent)]'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[rgba(255,255,255,0.04)] border border-transparent',
                  ].join(' ')
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
        <header className="h-16 sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[rgba(9,12,16,0.88)] backdrop-blur-md px-4 sm:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-xs sm:text-sm text-[var(--text-secondary)]">
              Website Network Intelligence &amp; Diagnostic Platform
            </span>
          </div>

          <div
            className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-xs"
            aria-live="polite"
          >
            <Activity
              className={[
                'h-3.5 w-3.5',
                isLoading
                  ? 'text-[var(--diag-tls)]'
                  : isError
                    ? 'text-[var(--diag-error)]'
                    : 'text-[var(--accent-primary)]',
              ].join(' ')}
              aria-hidden="true"
            />
            <span className="text-[var(--text-secondary)]">
              {isLoading
                ? 'Checking API...'
                : isError
                  ? 'API Offline'
                  : `API Online (${health?.version ?? 'ok'})`}
            </span>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
