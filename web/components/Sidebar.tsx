"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";

type NavItem = {
  label: string;
  href?: string;
  icon: string;
  children?: NavItem[];
};

const NAV: NavItem[] = [
  { label: "대시보드", href: "/", icon: "📊" },
  { label: "테스트케이스", href: "/testcases", icon: "📁" },
  { label: "자동화 코드", href: "/scripts", icon: "⚙️" },
  { label: "실행", href: "/run", icon: "▶️" },
  { label: "실행 결과", href: "/results", icon: "📝" },
  {
    label: "리포트",
    icon: "📈",
    children: [
      { label: "성공/실패 추이", href: "/reports/trend", icon: "" },
      { label: "커버리지", href: "/reports/coverage", icon: "" },
    ],
  },
  { label: "스케줄", href: "/schedules", icon: "🗓" },
];

function NavLink({ item, pathname }: { item: NavItem; pathname: string }) {
  const active = item.href ? pathname === item.href : false;
  return (
    <Link
      href={item.href ?? "#"}
      className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors ${
        active
          ? "bg-blue-500/10 text-blue-600 dark:text-blue-400 font-medium"
          : "text-[var(--foreground)] hover:bg-[var(--surface)]"
      }`}
    >
      {item.icon && <span>{item.icon}</span>}
      <span>{item.label}</span>
    </Link>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({ 리포트: true });
  const [email, setEmail] = useState("");

  useEffect(() => {
    createClient().auth.getUser().then(({ data }) => setEmail(data.user?.email ?? ""));
  }, []);

  if (pathname === "/login" || pathname === "/unauthorized" || pathname.startsWith("/auth/")) return null;

  async function signOut() {
    await createClient().auth.signOut();
    window.location.href = "/login";
  }

  return (
    <aside className="w-60 shrink-0 border-r border-[var(--border)] bg-[var(--background)] p-3">
      <div className="mb-4 px-2 text-lg font-semibold">Q-hub</div>
      <nav className="flex flex-col gap-1">
        {NAV.map((item) =>
          item.children ? (
            <div key={item.label}>
              <button
                onClick={() => setOpenGroups((s) => ({ ...s, [item.label]: !s[item.label] }))}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-[var(--muted)] hover:bg-[var(--surface)]"
              >
                <span>{item.icon}</span>
                <span>{item.label}</span>
                <span className="ml-auto text-xs">{openGroups[item.label] ? "▾" : "▸"}</span>
              </button>
              {openGroups[item.label] && (
                <div className="ml-4 flex flex-col gap-1 border-l border-[var(--border)] pl-2">
                  {item.children.map((child) => (
                    <NavLink key={child.href} item={child} pathname={pathname} />
                  ))}
                </div>
              )}
            </div>
          ) : (
            <NavLink key={item.href} item={item} pathname={pathname} />
          )
        )}
      </nav>
      <div className="mt-6 border-t border-[var(--border)] px-2 pt-4">
        <div className="truncate text-xs text-[var(--muted)]" title={email}>{email}</div>
        <button onClick={signOut} className="mt-2 text-xs text-[var(--muted)] hover:text-[var(--foreground)]">로그아웃</button>
      </div>
    </aside>
  );
}
