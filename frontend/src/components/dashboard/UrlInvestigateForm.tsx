import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowRight, Link2, Loader2 } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { ApiClientError } from '../../api/client';
import { useRunInvestigation } from '../../hooks/useInvestigation';
import { ErrorBanner } from '../common/FeedbackStates';

const urlSchema = z.object({
  url: z
    .string()
    .trim()
    .min(1, 'Please enter a website URL to investigate.')
    .max(2048, 'URL cannot exceed 2048 characters.')
    .refine(
      (val) => /^https?:\/\//i.test(val),
      'URL must start with http:// or https://',
    )
    .refine((val) => {
      try {
        const parsed = new URL(val);
        return Boolean(parsed.hostname);
      } catch {
        return false;
      }
    }, 'Please enter a valid URL (for example: https://github.com).'),
});

type UrlFormValues = z.infer<typeof urlSchema>;

const QUICK_EXAMPLES = [
  'https://github.com',
  'https://google.com',
  'https://portfolio-honey-singh.vercel.app/',
];

export function UrlInvestigateForm() {
  const navigate = useNavigate();
  const mutation = useRunInvestigation();

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<UrlFormValues>({
    resolver: zodResolver(urlSchema),
    defaultValues: { url: '' },
  });

  const onSubmit = async (values: UrlFormValues) => {
    if (mutation.isPending) {
      return;
    }
    try {
      const result = await mutation.mutateAsync(values.url);
      navigate(`/investigate/${encodeURIComponent(result.id)}`);
    } catch {
      // Handled via mutation.error state
    }
  };

  const apiError = mutation.error instanceof ApiClientError ? mutation.error : null;

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-3">
        <label htmlFor="target-url-input" className="sr-only">
          Target website URL
        </label>
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Link2
              className="h-4 w-4 text-[var(--text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="target-url-input"
              type="url"
              inputMode="url"
              autoComplete="url"
              disabled={mutation.isPending}
              placeholder="Enter website URL (e.g. https://github.com)"
              aria-invalid={Boolean(errors.url)}
              aria-describedby={errors.url ? 'url-input-error' : undefined}
              {...register('url')}
              className={[
                'w-full h-12 pl-10 pr-4 rounded-[var(--radius-md)] border bg-[var(--bg-input)] text-sm sm:text-base text-[var(--text-primary)] placeholder:text-[var(--text-muted)] font-mono transition-colors disabled:opacity-60',
                errors.url
                  ? 'border-red-500/60 focus:border-red-400'
                  : 'border-[var(--border-strong)] focus:border-[var(--accent-primary)]',
              ].join(' ')}
            />
          </div>

          <button
            type="submit"
            disabled={mutation.isPending}
            className="h-12 px-6 rounded-[var(--radius-md)] bg-[var(--accent-primary)] hover:bg-[var(--accent-primary-hover)] text-[var(--accent-primary-text)] font-semibold text-sm inline-flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed shrink-0"
          >
            {mutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Investigating...</span>
              </>
            ) : (
              <>
                <span>Analyze</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>

        {errors.url && (
          <p id="url-input-error" role="alert" className="text-xs text-red-400">
            {errors.url.message}
          </p>
        )}
      </form>

      <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
        <span>Try:</span>
        {QUICK_EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            disabled={mutation.isPending}
            onClick={() => setValue('url', example, { shouldValidate: true })}
            className="px-2.5 py-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-input)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--border-strong)] font-mono transition-colors cursor-pointer disabled:opacity-50"
          >
            {example}
          </button>
        ))}
      </div>

      {mutation.isPending && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-[var(--radius-md)] border border-[var(--border-accent)] bg-[rgba(163,230,53,0.07)] px-4 py-3 text-xs sm:text-sm text-[var(--text-secondary)] flex items-center gap-3"
        >
          <Loader2
            className="h-4 w-4 animate-spin text-[var(--accent-primary)] shrink-0"
            aria-hidden="true"
          />
          <span>
            Running live server-side diagnostics (URL validation, DNS lookup, TCP handshake, TLS
            verification, HTTP request, and security header checks)...
          </span>
        </div>
      )}

      {mutation.isError && (
        <ErrorBanner
          title="Investigation Could Not Start"
          code={apiError?.code}
          message={
            apiError?.message ??
            (mutation.error instanceof Error
              ? mutation.error.message
              : 'An unexpected error occurred while running the investigation.')
          }
        />
      )}
    </div>
  );
}
