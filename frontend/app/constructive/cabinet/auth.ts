import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export async function requireConstructiveSession(nextPath = "/constructive/cabinet") {
  const cookieStore = await cookies();
  if (!cookieStore.get("constructive_base_session")?.value) {
    redirect(`/constructive/login?next=${encodeURIComponent(nextPath)}`);
  }
}
