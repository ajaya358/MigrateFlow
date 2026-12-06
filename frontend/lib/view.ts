import type { Job, Row, Summary } from "./types.ts";

export function label(key: string) {
  const names: Record<string, string> = {
    patient_id: "Patient ID", dob: "Date of birth", malformed_csv_recovery: "Malformed CSV recovery",
  };
  return names[key] || key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
}

export function isFinal(job: Job | undefined) {
  return job && ["COMPLETED", "PARTIALLY_COMPLETED", "FAILED"].includes(job.summary.status);
}

export function pipelineStages(job: Job | undefined) {
  type State = "Pending" | "In progress" | "Completed" | "Failed";
  const states: [State, State, State, State] = ["Pending", "Pending", "Pending", "Pending"];
  if (!job) return states;
  const { status, normalized, dry_run } = job.summary;
  if (status === "CREATED") return states;
  if (status === "VALIDATING") return ["In progress", "Pending", "Pending", "Pending"] as const;
  states[0] = "Completed";
  states[1] = normalized ? "Completed" : "Failed";
  if (normalized) states[2] = "Completed";
  if (job.started_at && !dry_run) {
    if (status === "RUNNING") states[3] = "In progress";
    else if (status === "COMPLETED") states[3] = "Completed";
    else if (isFinal(job)) states[3] = "Failed";
  }
  return states;
}

export function changeRows(raw: Row, normalized: Row, keys: string[]) {
  return keys.map((key) => ({
    field: label(key), original: raw[key] ?? null, normalized: normalized[key] ?? null,
    change: String(raw[key] ?? "") === String(normalized[key] ?? "") ? "" : "Updated",
  }));
}

export function metrics(summary: Summary | undefined, issues: number) {
  return [
    ["Records extracted", summary?.raw ?? 0],
    ["Unique patients", summary?.normalized ?? 0],
    ["Duplicates removed", summary?.duplicates ?? 0],
    ["Data quality issues", issues],
    ["Successfully migrated", summary?.accepted ?? 0],
    ["Failed records", (summary?.rejected ?? 0) + (summary?.validation_failures ?? 0)],
  ] as const;
}
