export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ApiErrorResponse {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

export type StageStatus = 'success' | 'failed' | 'skipped' | 'unavailable';
export type OverallStatus = 'completed' | 'partially_completed' | 'failed';

export interface DnsResult {
  hostname: string;
  ipv4_addresses: string[];
  ipv6_addresses: string[];
  duration_ms: number | null;
  status: StageStatus;
  error_code: string | null;
  error_message: string | null;
}

export interface TcpResult {
  target_ip: string | null;
  port: number | null;
  status: StageStatus;
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
}

export interface TlsResult {
  status: StageStatus;
  tls_version: string | null;
  cipher_suite: string | null;
  cipher_bits: number | null;
  subject: string | null;
  issuer: string | null;
  valid_from: string | null;
  valid_until: string | null;
  san_names: string[];
  verification_status: 'verified' | 'failed' | 'not_applicable' | 'unavailable';
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
}

export interface RedirectHop {
  url: string;
  status_code: number;
  location: string;
  resolved_ip: string | null;
}

export interface HttpHeaderItem {
  name: string;
  value: string;
  redacted: boolean;
  description: string | null;
}

export interface HttpResult {
  status: StageStatus;
  method: string;
  initial_url: string | null;
  final_url: string | null;
  status_code: number | null;
  reason_phrase: string | null;
  content_type: string | null;
  response_size_bytes: number | null;
  redirect_count: number;
  redirect_chain: RedirectHop[];
  headers: HttpHeaderItem[];
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
}

export interface SecurityHeaderCheck {
  name: string;
  present: boolean;
  value: string | null;
  status: 'present' | 'warning' | 'missing';
  explanation: string;
  recommendation: string | null;
}

export interface SecurityResult {
  checked: boolean;
  present_count: number;
  total_count: number;
  headers: SecurityHeaderCheck[];
  disclaimer: string;
  error_message: string | null;
}

export interface TimingStage {
  stage: 'dns' | 'tcp' | 'tls' | 'http';
  label: string;
  duration_ms: number | null;
  status: StageStatus;
  included_scope: string;
  unavailable_reason: string | null;
}

export interface TimingResult {
  dns_ms: number | null;
  tcp_ms: number | null;
  tls_ms: number | null;
  http_ms: number | null;
  total_ms: number | null;
  stages: TimingStage[];
  methodology: string;
}

export interface StageError {
  stage: 'dns' | 'tcp' | 'tls' | 'http' | 'security';
  error_code: string;
  error_message: string;
}

export interface InvestigationResponse {
  id: string;
  original_url: string;
  normalized_url: string;
  hostname: string;
  created_at: string;
  overall_status: OverallStatus;
  dns: DnsResult;
  tcp: TcpResult;
  tls: TlsResult;
  http: HttpResult;
  security: SecurityResult;
  timing: TimingResult;
  stage_errors: StageError[];
}

export interface InvestigationSummary {
  id: string;
  original_url: string;
  normalized_url: string;
  hostname: string;
  created_at: string;
  overall_status: OverallStatus;
  http_status_code: number | null;
  total_duration_ms: number | null;
  dns_ms: number | null;
  tcp_ms: number | null;
  tls_ms: number | null;
  http_ms: number | null;
  redirect_count: number;
  primary_ip: string | null;
}

export interface HistoryListResponse {
  items: InvestigationSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface DeleteInvestigationResponse {
  deleted: boolean;
  id: string;
}
