import { Console } from "@/components/console";
import { reviewerRequired } from "@/lib/reviewer";

export const dynamic = "force-dynamic";

export default function Page() {
  return <Console page="overview" reviewer={reviewerRequired()} />;
}
