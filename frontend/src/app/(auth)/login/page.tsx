import { AuthForm } from "@/components/AuthForm";

export const metadata = { title: "Sign in · Agent Engine" };

export default function LoginPage() {
  return <AuthForm mode="login" />;
}
