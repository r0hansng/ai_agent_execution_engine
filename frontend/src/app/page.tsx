import { redirect } from "next/navigation";

export default function HomePage() {
  // The dashboard layout performs the client-side auth check and redirects
  // to /login when there is no session.
  redirect("/dashboard");
}
