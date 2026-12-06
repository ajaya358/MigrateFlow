import assert from "node:assert/strict";
import { test } from "node:test";
import { decode } from "../lib/api.ts";
import { changeRows, metrics, pipelineStages } from "../lib/view.ts";
import type { Job } from "../lib/types.ts";

test("empty dashboard shows zero counts", () => {
  assert.deepEqual(metrics(undefined, 0).map(([, count]) => count), [0, 0, 0, 0, 0, 0]);
});

test("pipeline distinguishes preview, execution, failure and dry run", () => {
  const job: Job = {
    id: "test", filename: "synthetic.csv", size: 100, created_at: "", started_at: null,
    ended_at: null, current_batch: null, current_events: [],
    summary: {
      raw: 3, normalized: 2, duplicates: 1, validation_failures: 0, submitted: 0,
      accepted: 0, rejected: 0, uncertain: 0, skipped: 0, batches: 0, retries: 0,
      duration_seconds: 0, status: "READY", dry_run: false,
    },
  };
  assert.deepEqual(pipelineStages(undefined), ["Pending", "Pending", "Pending", "Pending"]);
  assert.deepEqual(pipelineStages(job), ["Completed", "Completed", "Completed", "Pending"]);
  job.started_at = "2026-01-01T00:00:00Z";
  job.summary.status = "RUNNING";
  assert.equal(pipelineStages(job)[3], "In progress");
  job.summary.status = "PARTIALLY_COMPLETED";
  assert.equal(pipelineStages(job)[3], "Failed");
  job.summary.status = "COMPLETED";
  assert.equal(pipelineStages(job)[3], "Completed");
  job.summary.dry_run = true;
  assert.equal(pipelineStages(job)[3], "Pending");
});

test("review marks changed fields and preserves nulls", () => {
  assert.deepEqual(changeRows({ dob: "07/04/1988" }, { dob: "1988-07-04", phone: null }, ["dob", "phone"]),
    [
      { field: "Date of birth", original: "07/04/1988", normalized: "1988-07-04", change: "Updated" },
      { field: "Phone", original: null, normalized: null, change: "" },
    ]);
});

test("API errors surface sanitized backend messages", async () => {
  await assert.rejects(decode(Response.json({ detail: "Migration expired" }, { status: 404 })), /Migration expired/);
  await assert.rejects(decode(new Response("unexpected HTML", { status: 502 })), /HTTP 502/);
});

test("API success returns server data", async () => {
  assert.deepEqual(await decode(Response.json({ status: "COMPLETED" })), { status: "COMPLETED" });
});
