import { notFound } from "next/navigation";
import { Console, type Section } from "@/components/console";
import { reviewerRequired } from "@/lib/reviewer";

const sections = ["migrations", "records", "quality", "reports", "documentation"] as const;

export const dynamic = "force-dynamic";

export default async function Page({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  if (!sections.some((item) => item === section)) notFound();
  return <Console page={section as Section} reviewer={reviewerRequired()} />;
}
