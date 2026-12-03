import { EditingRoomHome } from "@/components/editing-room/home";
import { getDict } from "@/lib/i18n/server";

export async function generateMetadata() {
  return { title: `${(await getDict()).meta.editingRoom} · HF Studio` };
}

export default function EditingRoomPage() {
  return <EditingRoomHome />;
}
