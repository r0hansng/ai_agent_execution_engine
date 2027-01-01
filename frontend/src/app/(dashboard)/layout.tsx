"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { logout, useCurrentUser } from "@/lib/auth";
import { Button, Spinner, cn } from "@/components/ui";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/agents", label: "Agents" },
  { href: "/run", label: "Run Agent" },
  { href: "/executions", label: "Executions" },
  { href: "/tools", label: "Tools" },
  { href: "/docs", label: "Docs" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/dashboard") return pathname === "/dashboard";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, loading } = useCurrentUser();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-white text-neutral-600">
        <Spinner />
        <p className="text-sm">Loading workspace…</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-white lg:grid lg:grid-cols-[220px_minmax(0,1fr)]">
      <aside className="border-b border-neutral-200/80 bg-white lg:sticky lg:top-0 lg:h-screen lg:border-b-0 lg:border-r">
        <div className="px-5 py-5">
          <p className="text-[15px] font-semibold tracking-[-0.02em] text-[#1d1d1f]">
            Agent Engine
          </p>
        </div>

        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
          {NAV_ITEMS.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "whitespace-nowrap rounded-lg px-3 py-1.5 text-[13px] font-medium transition-colors",
                  active
                    ? "bg-[#f5f5f7] text-[#1d1d1f]"
                    : "text-neutral-500 hover:bg-[#f5f5f7]/70 hover:text-[#1d1d1f]",
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-h-screen min-w-0 flex-col bg-white">
        <header className="sticky top-0 z-10 flex items-center justify-end gap-3 border-b border-neutral-200/80 bg-white px-4 py-3 sm:px-6 lg:px-8">
          <span className="max-w-[220px] truncate text-[13px] text-neutral-500">
            {user.email}
          </span>
          <Button
            variant="secondary"
            onClick={async () => {
              await logout();
              router.push("/login");
              router.refresh();
            }}
          >
            Log out
          </Button>
        </header>

        <main className="min-w-0 flex-1 px-4 py-8 sm:px-6 lg:px-10">
          <div className="mx-auto w-full max-w-5xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
