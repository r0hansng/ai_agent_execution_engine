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
      <aside className="border-b border-neutral-200 bg-white lg:sticky lg:top-0 lg:h-screen lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-2.5 border-b border-neutral-200 px-5 py-4">
          <div className="flex h-7 w-7 items-center justify-center rounded-sm bg-black text-xs font-bold text-white">
            AE
          </div>
          <p className="text-sm font-semibold text-black">Agent Engine</p>
        </div>

        <nav className="flex gap-1 overflow-x-auto px-3 py-3 lg:flex-col lg:overflow-visible">
          {NAV_ITEMS.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                  active
                    ? "bg-black text-white"
                    : "text-neutral-700 hover:bg-neutral-100 hover:text-black",
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-h-screen min-w-0 flex-col">
        <header className="sticky top-0 z-10 flex items-center justify-end gap-3 border-b border-neutral-200 bg-white px-4 py-3 sm:px-6 lg:px-8">
          <span className="max-w-[220px] truncate text-sm text-neutral-600">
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

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto w-full max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
