import Image from "next/image";
import { ShieldCheck } from "lucide-react";
import { LoginForm } from "./login-form";
import "./login.css";

export default async function LoginPage({ searchParams }: {
  searchParams: Promise<{ expired?: string }>;
}) {
  const { expired } = await searchParams;
  return <main className="reviewer-login">
    <section className="login-brand" aria-labelledby="login-brand-title">
      <div className="login-wordmark"><Image src="/icon.svg" alt="" width={36} height={36} /> MigrateFlow</div>
      <div className="login-brand-content">
        <h1 id="login-brand-title">Legacy data.<br />Modern possibilities.</h1>
        <p>A unified workspace for reliable data migration, transformation and integration.</p>
        <svg className="login-pipeline" viewBox="0 0 460 162" role="img" aria-labelledby="pipeline-title">
          <title id="pipeline-title">Legacy data is extracted, normalized and integrated into modern systems</title>
          <g fill="#163e36" stroke="#82b3a4" strokeWidth="2">
            <rect x="9" y="9" width="72" height="36" rx="7" />
            <rect x="9" y="63" width="72" height="36" rx="7" />
            <rect x="9" y="117" width="72" height="36" rx="7" />
            <path fill="none" d="M24 23h42m-42 10h31M24 77h42m-42 10h31m-31 44h42m-42 10h31M81 27c54 0 66 54 120 54M81 81h120M81 135c54 0 66-54 120-54" />
            <path d="M401 49h49v58c0 9-11 16-24.5 16S401 116 401 107z" />
            <ellipse cx="425.5" cy="49" rx="24.5" ry="12" />
            <path fill="none" d="M401 78c0 9 11 16 24.5 16S450 87 450 78" />
            <path d="M279 81h122" strokeDasharray="6 6" />
          </g>
          <rect x="201" y="42" width="78" height="78" rx="15" fill="#286b59" stroke="#a9e2ce" strokeWidth="2" />
          <path d="m220 81 14 14 27-30" fill="none" stroke="#effff8" strokeWidth="4" />
        </svg>
        <p className="login-tagline">Extract. Normalize. Integrate.</p>
      </div>
      <p className="login-positioning">Enterprise Legacy Data Integration Platform</p>
    </section>
    <section className="login-access" aria-labelledby="login-title">
      <div className="login-wordmark login-mobile-brand"><Image src="/icon.svg" alt="" width={34} height={34} /> MigrateFlow</div>
      <div className="login-access-content">
        <h2 id="login-title">Welcome back</h2>
        <p>Sign in to your migration workspace.</p>
        <LoginForm expired={expired === "1"} />
      </div>
      <p className="login-footer"><ShieldCheck size={16} aria-hidden="true" /> Secure demonstration environment · Synthetic data only</p>
    </section>
  </main>;
}
