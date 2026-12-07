import type { Metadata } from "next";
import { reviewerRequired } from "@/lib/reviewer";
import "./globals.css";

export const metadata: Metadata = {
  title: "MigrateFlow | Migration Console",
  description: "Enterprise Legacy Data Integration Platform. Extract. Normalize. Integrate.",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" data-reviewer={reviewerRequired() ? "required" : undefined}><body>{children}</body></html>;
}
