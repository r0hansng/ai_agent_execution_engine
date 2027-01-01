"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { login, register } from "@/lib/auth";
import { ApiError } from "@/lib/api-client";
import { Alert, Button, Field, TextInput } from "@/components/ui";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const isRegister = mode === "register";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (isRegister) {
        await register(email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      router.push("/dashboard");
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-sm">
      <div className="mb-8 text-center">
        <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-sm bg-black text-sm font-bold text-white">
          AE
        </div>
        <h1 className="text-xl font-semibold tracking-tight text-black">
          Agent Execution Engine
        </h1>
        <p className="mt-1 text-sm text-neutral-600">
          {isRegister ? "Create an account." : "Sign in to continue."}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4 rounded-md border border-neutral-300 bg-white p-6">
        {error && <Alert tone="error">{error}</Alert>}

        <Field label="Email" htmlFor="email">
          <TextInput
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
        </Field>

        <Field
          label="Password"
          htmlFor="password"
          hint={isRegister ? "At least 8 characters." : undefined}
        >
          <TextInput
            id="password"
            type="password"
            autoComplete={isRegister ? "new-password" : "current-password"}
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
          />
        </Field>

        <Button type="submit" loading={loading} className="w-full">
          {isRegister ? "Create account" : "Sign in"}
        </Button>

        <p className="text-center text-sm text-neutral-600">
          {isRegister ? (
            <>
              Already have an account?{" "}
              <Link href="/login" className="font-medium text-black underline underline-offset-2">
                Sign in
              </Link>
            </>
          ) : (
            <>
              New here?{" "}
              <Link href="/register" className="font-medium text-black underline underline-offset-2">
                Create an account
              </Link>
            </>
          )}
        </p>
      </form>
    </div>
  );
}
