"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState, type FormEvent } from "react";

export function LoginForm({ expired }: { expired: boolean }) {
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const result = await fetch("/api/reviewer/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: fields.get("username"), password: fields.get("password") }),
      });
      if (result.ok) {
        sessionStorage.removeItem("shc-session");
        window.location.replace("/");
        return;
      }
      const message = result.status === 429 ? "Too many sign-in attempts. Try again in one minute." :
        result.status === 401 || result.status === 422 ? "Invalid username or password." :
          "Sign-in is temporarily unavailable. Please try again.";
      setError(message);
    } catch {
      setError("Sign-in is temporarily unavailable. Please try again.");
    }
    setBusy(false);
  }

  return <form className="login-form" method="post" onSubmit={signIn} aria-busy={busy}>
    {expired && !error && <p className="login-message" role="status">Your session expired. Sign in again to continue.</p>}
    {error && <p className="login-message login-error" id="login-error" role="alert">{error}</p>}
    <label htmlFor="reviewer-username">Username</label>
    <input id="reviewer-username" name="username" autoComplete="username" autoCapitalize="none"
      placeholder="Enter username" required maxLength={128} aria-describedby={error ? "login-error" : undefined} />
    <label htmlFor="reviewer-password">Password</label>
    <div className="login-password">
      <input id="reviewer-password" name="password" type={visible ? "text" : "password"}
        autoComplete="current-password" placeholder="Enter password" required maxLength={256}
        aria-describedby={error ? "login-error" : undefined} />
      <button type="button" onClick={() => setVisible(!visible)} aria-label={visible ? "Hide password" : "Show password"}>
        {visible ? <EyeOff size={19} /> : <Eye size={19} />}
      </button>
    </div>
    <button className="login-submit" type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
  </form>;
}
