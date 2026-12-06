"use client";

import { ArrowRight, CircleAlert, FileDown, FileSpreadsheet, UploadCloud } from "lucide-react";
import { useState } from "react";
import { apiUrl } from "@/lib/api";
import type { Config } from "@/lib/types";

function fileSize(bytes: number) {
  if (bytes < 1_000) return `${bytes} bytes`;
  if (bytes < 1_000_000) return `${(bytes / 1_000).toFixed(1)} KB`;
  return `${(bytes / 1_000_000).toFixed(1)} MB`;
}

export function ImportOptions({ config, busy, onImport }: {
  config?: Config; busy: boolean; onImport: (file?: File) => Promise<void>;
}) {
  const [file, setFile] = useState<File>();
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const uploads = config?.uploads ? config : undefined;

  function select(files: FileList | null) {
    if (!uploads || busy || !files?.length) return;
    const selected = files[0];
    setFile(undefined);
    if (files.length !== 1) setError("Choose one CSV file at a time.");
    else if (!selected.name.toLowerCase().endsWith(".csv")) setError("Choose a file with a .csv extension.");
    else if (!selected.size) setError("The CSV file is empty.");
    else if (selected.size > uploads.max_upload_size) {
      setError(`The CSV exceeds the ${fileSize(uploads.max_upload_size)} upload limit.`);
    } else {
      setError("");
      setFile(selected);
    }
  }

  return <div className="import-options">
    <section className="import-option" aria-labelledby="sample-import-title">
      <div className="empty-icon"><FileSpreadsheet size={22} /></div>
      <h3 id="sample-import-title">Use sample dataset</h3>
      <p className="muted">Original legacy dataset containing intentional formatting issues, missing values, and duplicate records.</p>
      <div className="button-row">
        <button className="btn primary" disabled={busy || !config} onClick={() => void onImport()}>
          Use sample dataset <ArrowRight size={16} />
        </button>
        {config && <a className="text-link" href={apiUrl("/api/v1/sample-data")}><FileDown size={16} />Download raw sample CSV</a>}
      </div>
    </section>
    <section className={`import-option drop ${drag ? "dragging" : ""}`} aria-labelledby="custom-import-title"
      onDragOver={(event) => {
        event.preventDefault();
        if (uploads && !busy) setDrag(true);
      }}
      onDragLeave={(event) => {
        if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setDrag(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDrag(false);
        select(event.dataTransfer.files);
      }}>
      <div className="empty-icon"><UploadCloud size={22} /></div>
      <h3 id="custom-import-title">Upload CSV file</h3>
      {uploads ? <>
        <p className="muted">Drop a CSV here or browse for a file. Use UTF-8 and the patient columns in the sample CSV. Maximum {fileSize(uploads.max_upload_size)}.</p>
        {file && <p className="selected-file" role="status"><strong>{file.name}</strong><span>{fileSize(file.size)}</span></p>}
        {error && <p className="error" role="alert"><CircleAlert size={17} />{error}</p>}
        <div className="button-row">
          <label className="btn">{file ? "Replace file" : "Browse files"}
            <input type="file" accept=".csv,text/csv" disabled={busy}
              onChange={(event) => { select(event.currentTarget.files); event.currentTarget.value = ""; }} />
          </label>
          {file && <button className="text-link" disabled={busy} onClick={() => { setFile(undefined); setError(""); }}>Remove</button>}
          <button className="btn primary" disabled={!file || busy} onClick={() => { if (file) void onImport(file); }}>
            {busy && file ? "Validating…" : "Import and validate"} <ArrowRight size={16} />
          </button>
        </div>
      </> : <p className="muted">{config
        ? "This environment accepts the sample dataset only. Run MigrateFlow locally to upload a custom CSV."
        : "Checking whether custom uploads are available…"}</p>}
    </section>
  </div>;
}
