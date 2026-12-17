"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

export const TABS = [
  { href: "/", label: "Latest jobs" },
  { href: "/today", label: "Today" },
  { href: "/this-week", label: "This week" },
  { href: "/roles", label: "By role" },
  { href: "/regions", label: "By region" },
  { href: "/countries", label: "By country" },
  { href: "/remote", label: "Remote" },
  { href: "/companies", label: "Companies" },
];

export function Tabs() {
  const path = usePathname();
  return (
    <nav className="tabs" aria-label="Browse jobs">
      {TABS.map((t) => (
        <Link key={t.href} href={t.href} aria-current={path === t.href ? "page" : undefined}>{t.label}</Link>
      ))}
    </nav>
  );
}
