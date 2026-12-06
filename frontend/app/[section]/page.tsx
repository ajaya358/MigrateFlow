import { notFound } from "next/navigation";
import { Console, type Section } from "@/components/console";

const sections = ["migrations", "records", "quality", "reports", "documentation"] as const;

export function generateStaticParams() {
  return sections.map((section) => ({ section }));
}

export default async function Page({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  if (!sections.some((item) => item === section)) notFound();
  return <Console page={section as Section} />;
}
