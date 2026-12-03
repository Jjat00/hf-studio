import { EditingRoomEditor } from "@/components/editing-room/editor";
import { getDict } from "@/lib/i18n/server";

export async function generateMetadata() {
  return { title: `${(await getDict()).meta.editingRoom} · HF Studio` };
}

export default async function EditingRoomProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <EditingRoomEditor id={id} />;
}
