import { Suspense } from "react";
import { getDict } from "@/lib/i18n/server";
import { Studio } from "@/components/studio/studio";

export async function generateMetadata() {
  return { title: `${(await getDict()).meta.threeD} · HF Studio` };
}

export default function ThreeDPage() {
  return (
    <Suspense>
      <Studio output="3d" />
    </Suspense>
  );
}
