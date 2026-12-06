export type Status = "CREATED" | "VALIDATING" | "READY" | "RUNNING" |
  "COMPLETED" | "PARTIALLY_COMPLETED" | "FAILED";

export interface Summary {
  raw: number; normalized: number; duplicates: number; validation_failures: number;
  submitted: number; accepted: number; rejected: number; uncertain: number; skipped: number;
  batches: number; retries: number; duration_seconds: number; status: Status; dry_run: boolean;
}

export interface Job {
  id: string; filename: string; size: number; created_at: string;
  started_at: string | null; ended_at: string | null;
  current_batch: number | null; current_events: (number | null)[]; summary: Summary;
}

export interface Config {
  demo_mode: boolean; uploads: boolean; rate_limit: number; batch_size: number;
  max_retries: number; max_upload_size: number; scenarios: string[]; target: string;
}

export type Row = Record<string, string | number | null>;
export interface Records {
  normalized: Row[];
  raw: { row: number; fields: Row }[];
  duplicates: Row[];
}

export interface Report {
  summary: Summary; anomalies: Row[]; duplicates: Row[];
  batches: { batch_id: number; records: number; events: (number | null)[]; outcome: string }[];
  failures: Row[];
}

export const fields = ["patient_id", "first_name", "last_name", "dob", "email", "phone",
  "account_balance", "last_modified"];
export const artifacts = ["normalized_records.json", "failed_records.json", "migration_report.json"];
export const normalizedCsv = "normalized_patients.csv";
