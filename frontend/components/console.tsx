"use client";

import {
  Activity, ArrowRight, BookOpen, CheckCircle2, ChevronRight, CircleAlert,
  Circle, Database, FileDown, FileSpreadsheet, FlaskConical, Github, LayoutGrid, Menu,
  Plus, ShieldCheck, Workflow,
} from "lucide-react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, apiUrl, download } from "@/lib/api";
import { artifacts, fields, normalizedCsv, type Config, type Job, type Records, type Report, type Row } from "@/lib/types";
import { changeRows, isFinal, label, metrics, pipelineStages } from "@/lib/view";
import { DataTable } from "./table";
import { ImportOptions } from "./import-options";

export type Section = "overview" | "migrations" | "records" | "quality" | "reports" | "documentation";
const navigation = [
  ["overview", "Overview", LayoutGrid], ["migrations", "Migrations", Workflow],
  ["records", "Patient records", Database], ["quality", "Data quality", ShieldCheck],
  ["reports", "Reports", FileSpreadsheet], ["documentation", "Documentation", BookOpen],
] as const;
const steps = ["Import", "Validate", "Review", "Configure", "Execute", "Results"];
const scenarioLabels: Record<string, string> = {
  success: "Successful ingestion", rate_limit: "HTTP 429 → success",
  unavailable: "HTTP 503 → success", rejection: "HTTP 400 rejection",
  exhaustion: "Retry exhaustion", partial: "Partial success (first batch rejected)",
};
const displayStatus = (value: string) => label(value.toLowerCase());
const time = (value: string | null) => value ? new Date(value).toLocaleString() : "—";

function Panel({ title, children, action }: {
  title: string; children: React.ReactNode; action?: React.ReactNode;
}) {
  return <section className="panel"><div className="panel-heading"><h2>{title}</h2>{action}</div>{children}</section>;
}

function Status({ job }: { job: Job }) {
  const status = job.summary.status;
  return <span className={`pill ${status === "COMPLETED" ? "green" : status === "FAILED" ? "red" : "neutral"}`}>
    {displayStatus(status)}
  </span>;
}

function Stats({ job, issueCount }: { job?: Job; issueCount: number }) {
  const icons = [FileSpreadsheet, Database, Workflow, CircleAlert, CheckCircle2, Activity];
  return <div className="stats">{metrics(job?.summary, issueCount).map(([title, number], index) => {
    const Icon = icons[index];
    return <div className="metric" key={title}><div className="metric-icon"><Icon size={16} /></div>
      <span>{title}</span><strong>{number.toLocaleString()}</strong></div>;
  })}</div>;
}

function Quality({ anomalies, duplicateRows }: { anomalies: Row[]; duplicateRows: Row[] }) {
  const counts = anomalies.reduce<Record<string, number>>((result, item) => {
    const category = String(item.category);
    result[category] = (result[category] ?? 0) + 1;
    return result;
  }, {});
  if (duplicateRows.length) counts.duplicate_records = duplicateRows.length;
  const invalid = ["invalid_record", "invalid_latest_conflict"];
  const prevented = Object.entries(counts).filter(([key]) => invalid.includes(key));
  const findings = Object.entries(counts).filter(([key]) => !invalid.includes(key));
  return <>{Object.keys(counts).length ?
    <>{findings.length > 0 && <ul className="breakdown" aria-label="Normalization and duplicate findings">{findings.map(([key, count]) =>
      <li key={key}><span>{label(key)}</span><strong>{count}</strong></li>)}</ul>}
      {prevented.length > 0 && <ul className="breakdown" aria-label="Validation failures">{prevented.map(([key, count]) =>
        <li key={key}><span>{label(key)}</span><strong className="pill red">{count}</strong></li>)}</ul>}</> :
    <p className="empty">Data quality findings will appear after validation.</p>}</>;
}

export function Console({ page, reviewer = false }: { page: Section; reviewer?: boolean }) {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selected, setSelected] = useState("");
  const [config, setConfig] = useState<Config>();
  const [loading, setLoading] = useState(true);
  const [jobData, setJobData] = useState<{
    id: string; records: Records; anomalies: Row[]; report?: Report;
  }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [menu, setMenu] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [step, setStep] = useState(0);
  const [batchSize, setBatchSize] = useState(100);
  const [retries, setRetries] = useState(2);
  const [scenario, setScenario] = useState("success");
  const [dryRun, setDryRun] = useState(false);
  const [rawView, setRawView] = useState(false);
  const [filter, setFilter] = useState("all");
  const [detail, setDetail] = useState<Row>();

  const job = jobs.find((item) => item.id === selected) ?? (page === "migrations" ? undefined : jobs[0]);
  const id = job?.id;
  const status = job?.summary.status;
  const { records, anomalies = [], report } = jobData?.id === id ? jobData ?? {} : {};
  const issueCount = anomalies.length + (records?.duplicates.length ?? 0);
  const title = navigation.find(([key]) => key === page)?.[1];

  const showError = useCallback((value: unknown) => {
    setError(value instanceof Error ? value.message : "The request could not be completed.");
  }, []);

  const refresh = useCallback(async () => {
    setJobs(await api<Job[]>("/migrations"));
  }, []);

  useEffect(() => {
    let active = true;
    void api<Config>("/config", {}, false).then((value) => {
      if (!active) return;
      setConfig(value);
      setBatchSize(value.batch_size);
      setRetries(value.max_retries);
      return refresh();
    }).catch((e) => { if (active) showError(e); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [refresh, showError]);

  useEffect(() => {
    let active = true;
    if (!id) return;
    const path = `/migrations/${id}`;
    void Promise.all([
      api<Records>(`${path}/records`),
      api<Row[]>(`${path}/anomalies`),
      status && ["COMPLETED", "PARTIALLY_COMPLETED", "FAILED"].includes(status)
        ? api<Report>(`${path}/report`) : Promise.resolve(undefined),
    ]).then(([data, issues, result]) => {
      if (!active) return;
      setJobData({ id, records: data, anomalies: issues, report: result });
    }).catch((e) => { if (active) showError(e); });
    return () => { active = false; };
  }, [id, status, showError]);

  const running = jobs.some((item) => item.summary.status === "RUNNING");
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => void refresh().catch(showError), 650);
    return () => clearInterval(timer);
  }, [refresh, running, showError]);

  async function create(file?: File) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const created = await api<Job>(file
        ? `/migrations?sample=false&filename=${encodeURIComponent(file.name)}`
        : "/migrations", {
        method: "POST", ...(file && { headers: { "Content-Type": "text/csv" }, body: file }),
      });
      if (page === "overview") {
        router.push(`/migrations?job=${created.id}`);
        return;
      }
      setSelected(created.id);
      setJobs((existing) => [created, ...existing]);
      setStep(1);
    } catch (e) { showError(e); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    if (page !== "migrations") return;
    const jobId = new URLSearchParams(window.location.search).get("job");
    if (!jobId) return;
    const frame = requestAnimationFrame(() => {
      setSelected(jobId);
      setStep(1);
    });
    return () => cancelAnimationFrame(frame);
  }, [page]);

  async function run() {
    if (!job || busy) return;
    setBusy(true);
    setError("");
    try {
      const started = await api<Job>(`/migrations/${job.id}/run`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ batch_size: batchSize, max_retries: retries, dry_run: dryRun, scenario }),
      });
      setJobs((current) => current.map((existing) => existing.id === started.id ? started : existing));
      setStep(4);
      await refresh();
    } catch (e) { showError(e); }
    finally { setBusy(false); }
  }

  function choose(jobId: string) {
    if (jobId && jobId === id) return;
    setJobData(undefined);
    setDetail(undefined);
    setSelected(jobId);
    const chosen = jobs.find((item) => item.id === jobId);
    setStep(isFinal(chosen) ? 5 : chosen?.summary.status === "RUNNING" ? 4 : chosen ? 1 : 0);
  }

  const activeStep = !job ? 0 : status === "RUNNING" ? 4 : isFinal(job) && job.started_at ? 5 : step;
  const selectJob = <label className="job-select">Migration <select aria-label="Select migration"
    value={id ?? ""} onChange={(e) => choose(e.target.value)}>
    {page === "migrations" && <option value="">New migration</option>}
    {jobs.map((item) => <option key={item.id} value={item.id}>{item.filename} · {item.id.slice(0, 8)}</option>)}
  </select></label>;
  const change = detail && records ? records.raw.filter(({ fields: raw }) =>
    String(raw.patient_id).trim() === detail.patient_id).at(-1) : undefined;
  const kept = detail && records?.duplicates.find((row) => row.patient_id === detail.patient_id);
  const original = kept ? records?.raw.find(({ row }) => row === kept.retained_row) : change;
  const duplicates = records?.duplicates ?? [];
  const recordsTable = (records?.normalized ?? []).map((record) => {
    const failure = report?.failures.find((entry) => entry.patient_id === record.patient_id &&
      entry.outcome !== "validation");
    return { ...record, validation_status: "Valid",
      delivery_status: failure ? label(String(failure.outcome)) :
        report?.summary.dry_run ? "Dry run" : report?.summary.accepted ? "Accepted" : "Pending" };
  });
  const rejectedRows: Row[] = anomalies.filter((item) => item.category === "invalid_record").map((item) => ({
      ...(records?.raw.find((record) => record.row === item.row)?.fields ?? {}),
      row: item.row, reason: item.reason, validation_status: "Invalid", delivery_status: "Not submitted",
    }));
  const visibleRecords = filter === "invalid" ? rejectedRows : filter === "valid"
    ? recordsTable : [...recordsTable, ...rejectedRows];

  const duplicateTable = <Panel title="Duplicate resolution">
    <DataTable rows={duplicates} columns={["patient_id", "retained_row", "discarded_row",
      "retained_timestamp", "discarded_timestamp", "reason"]} search={false} />
  </Panel>;
  const csvAction = job && job.summary.normalized > 0 && <button className="btn"
    onClick={() => void download(job.id, normalizedCsv).catch(showError)}><FileDown size={16} />Download normalized CSV</button>;
  const artifactButtons = job && isFinal(job) && <>
    {csvAction && <div className="button-row">{csvAction}<span className="muted">Cleaned, validated, and deduplicated patient records.</span></div>}
    <div className="button-row">{artifacts.map((artifact) => <button className="btn" key={artifact}
      onClick={() => void download(job.id, artifact).catch(showError)}><FileDown size={16} />{artifact}</button>)}</div>
    <p className="muted">The migration report shows execution results, including destination API outcomes when records were submitted.</p>
  </>;
  const jobTable = <Panel title="Recent migrations" action={<Link href="/migrations" className="text-link">All migrations <ArrowRight size={14} /></Link>}>
    {jobs.length ? <div className="table-scroll"><table><thead><tr><th>Dataset</th><th>Created</th><th>Patients</th><th>Status</th></tr></thead>
      <tbody>{jobs.map((item) => <tr key={item.id}><td><Link href={`/migrations?job=${item.id}`} className="text-link">{item.filename}</Link></td>
        <td>{time(item.created_at)}</td><td>{item.summary.normalized}</td><td><Status job={item} /></td></tr>)}</tbody></table></div> :
      <div className="empty centered"><div className="empty-icon"><FileSpreadsheet size={22} /></div><h3>No migrations yet</h3>
        <p>Import a CSV to review validation findings and configure ingestion.</p>
        <Link className="btn" href="/migrations">Start migration <ArrowRight size={16} /></Link></div>}
  </Panel>;

  async function signOut() {
    setSigningOut(true);
    try {
      const response = await fetch("/api/reviewer/auth/logout", { method: "POST" });
      if (!response.ok && response.status !== 401) throw new Error("Could not sign out. Try again.");
      window.location.replace("/login");
    } catch {
      setError("Could not sign out. Try again.");
      setSigningOut(false);
    }
  }

  return <div className="shell">
    <aside className={`sidebar ${menu ? "open" : ""}`}>
      <Link href="/" className="brand"><Image src="/icon.svg" alt="" width={38} height={38} unoptimized />
        <span><strong>MigrateFlow</strong><small>Migration Console</small></span></Link>
      <nav aria-label="Main navigation">{navigation.map(([key, name, Icon]) =>
        <Link key={key} href={key === "overview" ? "/" : `/${key}`} aria-current={key === page ? "page" : undefined}
          className={key === page ? "active" : ""}><Icon size={18} />{name}</Link>)}</nav>
      <div className="sidebar-footer"><ShieldCheck size={17} /><span>Extract. Normalize. Integrate.</span></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div className="breadcrumbs">
        <button className="icon-btn mobile-menu" aria-label="Toggle navigation" aria-expanded={menu} onClick={() => setMenu(!menu)}><Menu size={20} /></button>
        <span>Workspace</span><ChevronRight size={14} /><strong>{title}</strong></div>
        <div className="top-actions">{config?.demo_mode && <span className="pill green"><span className="dot" /> Demo</span>}
          {process.env.NEXT_PUBLIC_GITHUB_URL && <a className={reviewer ? "icon-btn reviewer-github" : "icon-btn"} aria-label="GitHub repository" href={process.env.NEXT_PUBLIC_GITHUB_URL}><Github size={18} /></a>}
          {reviewer && <details className="reviewer-menu">
            <summary className="icon-btn" aria-label="Reviewer account"><span aria-hidden="true">R</span></summary>
            <div className="reviewer-menu-panel"><strong>reviewer</strong>
              {process.env.NEXT_PUBLIC_GITHUB_URL && <a className="btn reviewer-menu-github" href={process.env.NEXT_PUBLIC_GITHUB_URL}>GitHub</a>}
              <button className="btn" type="button" disabled={signingOut} onClick={() => void signOut()}>Sign out</button>
            </div>
          </details>}
          <Link href="/migrations" className="btn primary" onClick={() => { if (page === "migrations") choose(""); }}><Plus size={16} /> New migration</Link></div>
      </header>
      <main>
        {loading && <p className="notice" role="status">Loading migration workspace…</p>}
        {config?.demo_mode && <div className="notice"><FlaskConical size={17} />
          <span>{config.uploads
            ? "Local simulator. Use synthetic test data. Do not upload real patient or confidential information."
            : "Demonstration environment. Synthetic sample data only. Do not upload real patient or confidential information."}</span></div>}
        {error && <div className="error" role="alert"><CircleAlert size={18} /><span>{error}</span>
          <button onClick={() => setError("")}>Dismiss</button></div>}
        {page === "overview" && <>
          <div className="intro"><div><h1>Patient Data Migration</h1><p>Import, validate, and migrate legacy healthcare records.</p></div>
            <button className="btn" disabled={busy || !config} onClick={() => void create()}><FileSpreadsheet size={16} />Use sample dataset</button></div>
          <Stats job={job} issueCount={issueCount} />
          <div className="overview-grid">
            <Panel title="Migration pipeline"><div className="pipeline">{pipelineStages(job).map((state, index) => {
              const Icon = { Pending: Circle, "In progress": Activity, Completed: CheckCircle2, Failed: CircleAlert }[state];
              const name = ["Extract", "Normalize", "Deduplicate", "Load"][index];
              return <div key={name} className={state === "Pending" ? "pending" : undefined}>
                <span className="metric-icon"><Icon size={16} aria-hidden="true" /></span><strong>{name}</strong><span className="muted">{state}</span>
              </div>;
            })}</div>
              <div className="endpoint"><Activity size={16} /><div><strong>{config?.target ?? "Migration API"}</strong><small>{config ? "Console API reachable" : "Waiting for console API configuration"}</small></div>
                {config && <span className="pill green">Connected</span>}</div></Panel>
            <Panel title="Data quality breakdown"><Quality anomalies={anomalies} duplicateRows={duplicates} /></Panel>
          </div>
          {jobTable}
        </>}
        {page === "migrations" && <>
          <div className="intro"><div><h1>Migrations</h1><p>Validate source records and control when ingestion begins.</p></div>{jobs.length > 0 && selectJob}</div>
          {!loading && selected && !job && <p className="notice" role="status">
            This migration is unavailable or has expired. Start a new migration to continue.
          </p>}
          <ol className="steps" aria-label="Migration steps">{steps.map((name, index) => <li key={name} className={index === activeStep ? "current" : ""}><span>{index + 1}</span>{name}</li>)}</ol>
          {activeStep === 0 && <Panel title="Import source data"><ImportOptions config={config} busy={busy} onImport={create} /></Panel>}
          {job && <div className="job-line"><FileSpreadsheet size={17} /><strong>{job.filename}</strong><span>{job.size.toLocaleString()} bytes</span><Status job={job} /></div>}
          {job && activeStep === 1 && <><Stats job={job} issueCount={issueCount} />
            <Panel title="Validation findings" action={<button className="btn primary" onClick={() => setStep(2)}>Review records <ArrowRight size={16} /></button>}>
              <Quality anomalies={anomalies} duplicateRows={duplicates} /></Panel></>}
          {job && activeStep === 2 && <>
            <Panel title="Review source and normalized records" action={<div className="button-row">
              <button className="btn" aria-pressed={!rawView} onClick={() => setRawView(false)}>Normalized</button>
              <button className="btn" aria-pressed={rawView} onClick={() => setRawView(true)}>Original</button></div>}>
              <DataTable key={String(rawView)} rows={rawView ? records?.raw.map(({ row, fields }) => ({ row, ...fields })) ?? []
                : records?.normalized ?? []} columns={rawView ? ["row", ...fields] : fields} onSelect={rawView ? undefined : setDetail} />
              {csvAction && <div className="configure"><div className="button-row">{csvAction}
                <span className="muted">Cleaned, validated, and deduplicated patient records.</span></div></div>}
            </Panel>{duplicateTable}
            <div className="button-row"><button className="btn" onClick={() => setStep(1)}>Back</button>
              <button className="btn primary" disabled={status !== "READY"} onClick={() => setStep(3)}>Configure migration <ArrowRight size={16} /></button></div>
          </>}
          {job && activeStep === 3 && <Panel title="Ingestion settings">
            <form className="configure" onSubmit={(e) => { e.preventDefault(); void run(); }}>
              <label>Batch size<input type="number" min="1" max="100" required value={batchSize} onChange={(e) => setBatchSize(Number(e.target.value))} /></label>
              <label>Maximum retries<input type="number" min="0" max={config?.max_retries} required value={retries} onChange={(e) => setRetries(Number(e.target.value))} /></label>
              {config?.demo_mode && <label>Mock scenario<select value={scenario} onChange={(e) => setScenario(e.target.value)}>
                {config.scenarios.map((key) => <option key={key} value={key}>{scenarioLabels[key]}</option>)}</select></label>}
              <label className="checkbox"><input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />Dry run</label>
              <p className="muted">{config?.target} · Up to {config?.rate_limit} requests per second, including retries.</p>
              <div className="button-row"><button className="btn" type="button" onClick={() => setStep(2)}>Back</button>
                <button className="btn primary" disabled={busy}>{dryRun ? "Run dry run" : "Start migration"}<ArrowRight size={16} /></button></div>
            </form></Panel>}
          {job && activeStep === 4 && <Panel title="Execution in progress" action={<Status job={job} />}>
            <div className="configure" aria-live="polite">
              <progress max={Math.max(1, job.summary.normalized)} value={job.summary.accepted + job.summary.rejected + job.summary.uncertain} />
              <p>Batch {job.current_batch ?? "queued"} · {job.summary.accepted + job.summary.rejected + job.summary.uncertain} processed · {job.summary.retries} retries · {job.summary.duration_seconds.toFixed(1)}s reported</p>
              <p>{job.current_events.map((event) => event === null ? "Connection error" : `HTTP ${event}`).join(" → ") || "Waiting for the first response."}</p>
            </div></Panel>}
          {job && activeStep === 5 && <>{renderReport(job, report, artifactButtons)}
            {!!recordsTable.length && <Panel title="Patient outcomes"><DataTable rows={recordsTable}
              columns={["patient_id", "first_name", "last_name", "delivery_status"]} onSelect={setDetail} /></Panel>}</>}
        </>}
        {page === "records" && <>
          <div className="intro"><div><h1>Patient records</h1><p>Inspect clinical identity and contact fields after validation.</p></div>{job && selectJob}</div>
          <Panel title="Records" action={job && <div className="button-row">{csvAction}
            <select aria-label="Filter validation status" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="all">All statuses</option><option value="valid">Valid</option><option value="invalid">Invalid</option>
            </select></div>}>
            {job ? <DataTable rows={visibleRecords} columns={[...fields, "validation_status"]} onSelect={setDetail}
              scrollLabel="Patient records table" /> : <p className="empty">Create a migration to see patient records here.</p>}
          </Panel></>}
        {page === "quality" && <>
          <div className="intro"><div><h1>Data quality</h1><p>Review repaired values, optional missing fields, and duplicate decisions.</p></div>{job && selectJob}</div>
          <Panel title="Findings by category"><Quality anomalies={anomalies} duplicateRows={duplicates} /></Panel>
          <Panel title="Before and after"><DataTable rows={anomalies.filter((item) =>
            item.category !== "invalid_record" && item.category !== "invalid_latest_conflict")}
            columns={["row", "category", "before", "after", "reason"]} /></Panel>
          {rejectedRows.length > 0 && <Panel title="Validation failures"><DataTable rows={rejectedRows}
            columns={["row", "patient_id", "reason"]} /></Panel>}{duplicateTable}
        </>}
        {page === "reports" && <>
          <div className="intro"><div><h1>Migration reports</h1><p>Review batch outcomes, retry events, and downloadable artifacts.</p></div>{job && selectJob}</div>
          {job && isFinal(job) ? renderReport(job, report, artifactButtons) :
            <Panel title="Results"><div className="configure"><p className="muted">Run a migration to generate a report.</p>
              <div><Link className="btn primary" href={job ? `/migrations?job=${job.id}` : "/migrations"}>
                {job ? "Continue migration" : "Start migration"} <ArrowRight size={16} />
              </Link></div></div></Panel>}
        </>}
        {page === "documentation" && <Documentation base={config ? apiUrl("/docs") : undefined} />}
        {detail && <div className="detail" role="region" aria-label="Record details"><Panel title={`Record ${detail.patient_id ?? detail.row ?? "details"}`}
          action={<button className="btn" onClick={() => setDetail(undefined)}>Close</button>}>
          <DataTable rows={changeRows(original?.fields ?? {}, detail, fields)}
            columns={["field", "original", "normalized", "change"]} search={false} />
        </Panel></div>}
      </main>
    </div>
  </div>;
}

function renderReport(job: Job, data: Report | undefined, actions: React.ReactNode) {
  const s = job.summary;
  const stats = [
    ["Source", s.raw], ["Normalized", s.normalized], ["Duplicates", s.duplicates],
    ["Validation failures", s.validation_failures], ["Submitted", s.submitted],
    ["Processed", s.accepted + s.rejected + s.uncertain], ["Accepted", s.accepted],
    ["Rejected", s.rejected], ["Uncertain", s.uncertain], ["Skipped", s.skipped],
    ["Batches", s.batches], ["Retries", s.retries], ["Duration (s)", s.duration_seconds],
  ];
  return <><Panel title="Migration summary" action={<Status job={job} />}>
    <div className="configure"><p className="muted">{job.id} · Started {time(job.started_at)} · Ended {time(job.ended_at)}</p>
      <p>{s.dry_run ? "Dry run validated the data without sending records." :
        s.uncertain ? "Delivery could not be confirmed for some records. Reconcile with the destination before retrying." :
        s.rejected || s.skipped || s.validation_failures ? "Some records were rejected, skipped, or failed validation." :
        s.accepted ? "The API acknowledged all submitted records." : "No records were submitted."}</p>
      <dl className="report-stats">{stats.map(([key, count]) => <div key={key}><dt>{key}</dt><dd>{count}</dd></div>)}</dl>
      {actions}
    </div></Panel>
    <Panel title="Batch history"><DataTable rows={data?.batches.map((batch) => ({
      ...batch, events: batch.events.map((code) => code ?? "Connection error").join(" → "),
    })) ?? []} columns={["batch_id", "records", "events", "outcome"]} search={false} /></Panel>
    <Panel title="Failed and unresolved records"><DataTable rows={data?.failures ?? []}
      columns={["patient_id", "row", "batch_id", "status_code", "outcome", "reason"]} /></Panel></>;
}

function Documentation({ base }: { base?: string }) {
  return <><div className="intro"><div><h1>Documentation</h1><p>Implementation and operating notes for the assessment.</p></div>
    {base && <a className="btn" href={base}>Open Swagger API <ArrowRight size={16} /></a>}</div>
    <div className="overview-grid">
      <Panel title="Architecture and assessment"><div className="configure">
        <p>Legacy CSV → Python ETL → SHC REST client → SHC API or simulator.</p>
        <p>The Docker CLI and FastAPI console share extraction, normalization, duplicate resolution, ingestion, and reporting.</p>
        <p>Core assessment deliverables include the CLI, tests, Docker image definition, and client handoff. The web console adds interactive preview and execution.</p>
      </div></Panel>
      <Panel title="Normalization rules"><div className="configure">
        <p>Dates accept ISO, MM/DD/YYYY, and DD-MM-YYYY. Timestamps are compared in UTC. Equal timestamps use the later source row.</p>
        <p>Missing email and phone become null. Grouped currency values are parsed without exchange conversion. Extra CSV fields are repaired only when the amount and timestamp match the expected schema.</p>
      </div></Panel>
      <Panel title="Delivery policy"><div className="configure">
        <p>Requests contain up to 100 records and share a five-per-second ceiling. 429 and 5xx responses can retry. Authentication failures stop subsequent requests.</p>
        <p>Timeouts and server errors can leave delivery uncertain. The simulator accepts stable idempotency keys.</p>
      </div></Panel>
      <Panel title="Deployment and demo limits"><div className="configure">
        <p>Run the standalone CLI in a non-root container using read-only input and writable output mounts. Docker Compose starts the optional console and mock.</p>
        <p>The public demo uses synthetic data and session-owned, expiring jobs stored in one backend process.</p>
      </div></Panel>
    </div></>;
}
