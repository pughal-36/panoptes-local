"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import {
  LayoutDashboard,
  ScanLine,
  History,
  BookOpen,
  MessageSquareText,
  Settings,
  Menu,
  ShieldCheck,
  LogIn,
  LogOut,
  ChevronRight,
  Bell,
  UserCircle2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { getHealth } from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { HealthStatus } from "@/types/panoptes";

interface NavItem {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  matchPrefix?: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/inspections/new", label: "New Inspection", icon: ScanLine, matchPrefix: "/inspections" },
  { href: "/history", label: "Inspection History", icon: History },
  { href: "/rules", label: "PCR 2011 Rules", icon: BookOpen },
  { href: "/advisor", label: "Rule Advisor", icon: MessageSquareText },
  { href: "/settings", label: "Workspace & API", icon: Settings },
];

function getBreadcrumbs(pathname: string): { label: string; href: string }[] {
  const segments = pathname.split("/").filter(Boolean);
  if (segments.length === 0) return [{ label: "Dashboard", href: "/dashboard" }];

  const map: Record<string, string> = {
    dashboard: "Dashboard",
    inspections: "Inspections",
    new: "New Inspection",
    history: "History",
    reports: "Evidence Report",
    rules: "PCR 2011 Rules",
    advisor: "Rule Advisor",
    settings: "Workspace & API",
    login: "Sign In",
  };

  return segments.map((seg, idx) => {
    const href = "/" + segments.slice(0, idx + 1).join("/");
    const label = map[seg] ?? (seg.match(/^\d+$/) ? `Case #${seg}` : seg);
    return { label, href };
  });
}

function SidebarNav({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex items-center gap-2.5 border-b border-sidebar-border px-4 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <div className="text-sm font-semibold tracking-tight text-sidebar-foreground">
            Panoptes
          </div>
          <div className="truncate text-[11px] text-sidebar-foreground/70">
            Label Inspection Suite
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 p-3" aria-label="Main navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active =
            pathname === item.href ||
            (item.matchPrefix &&
              pathname.startsWith(item.matchPrefix) &&
              pathname !== "/history");

          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring",
                active
                  ? "border border-sidebar-primary bg-sidebar-accent text-sidebar-accent-foreground"
                  : "border border-transparent text-sidebar-foreground/85 hover:border-sidebar-border hover:text-sidebar-foreground"
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  active ? "text-sidebar-primary" : "text-sidebar-foreground/75"
                )}
                aria-hidden="true"
              />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-sidebar-border p-3 text-xs text-sidebar-foreground/70">
        <p className="font-medium text-sidebar-foreground/90">Screening Notice</p>
        <p className="mt-1 leading-relaxed">
          Panoptes provides automated OCR and rule screening against PCR 2011. It
          is not an official government certification.
        </p>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { user, signOut } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const res = await getHealth();
        if (active) {
          setHealth(res);
          setHealthError(false);
        }
      } catch {
        if (active) setHealthError(true);
      }
    };
    void check();
    const id = setInterval(check, 30000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, []);

  const breadcrumbs = getBreadcrumbs(pathname);

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-border lg:block">
        <div className="sticky top-0 h-screen">
          <SidebarNav pathname={pathname} />
        </div>
      </aside>

      {/* Main content area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card px-4 lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            {/* Mobile menu trigger */}
            <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
              <SheetTrigger asChild>
                <Button
                  variant="outline"
                  size="icon"
                  className="lg:hidden"
                  aria-label="Open navigation menu"
                >
                  <Menu className="h-4 w-4" />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-64 p-0">
                <SheetHeader className="sr-only">
                  <SheetTitle>Panoptes Navigation</SheetTitle>
                </SheetHeader>
                <SidebarNav
                  pathname={pathname}
                  onNavigate={() => setMobileOpen(false)}
                />
              </SheetContent>
            </Sheet>

            {/* Breadcrumbs */}
            <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
              <Link
                href="/dashboard"
                className="hidden font-medium text-muted-foreground hover:text-foreground sm:inline"
              >
                Panoptes
              </Link>
              {breadcrumbs.map((crumb, idx) => (
                <span key={crumb.href} className="flex min-w-0 items-center gap-1.5">
                  <ChevronRight
                    className="hidden h-3.5 w-3.5 shrink-0 text-muted-foreground sm:inline"
                    aria-hidden="true"
                  />
                  <Link
                    href={crumb.href}
                    className={cn(
                      "truncate",
                      idx === breadcrumbs.length - 1
                        ? "font-semibold text-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {crumb.label}
                  </Link>
                </span>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Gateway connectivity indicator */}
            <Badge
              variant="outline"
              className={cn(
                "hidden items-center gap-1.5 text-xs font-medium sm:inline-flex",
                healthError
                  ? "border-[var(--status-fail-border)] bg-[var(--status-fail-surface)] text-[var(--status-fail)]"
                  : health
                  ? "border-[var(--status-pass-border)] bg-[var(--status-pass-surface)] text-[var(--status-pass)]"
                  : "text-muted-foreground"
              )}
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  healthError
                    ? "bg-[var(--status-fail)]"
                    : health
                    ? "bg-[var(--status-pass)]"
                    : "bg-muted-foreground"
                )}
              />
              <span>
                {healthError
                  ? "API Offline"
                  : health
                  ? "API Online"
                  : "Checking API"}
              </span>
            </Badge>

            {/* Quick notification / system info */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" aria-label="System notices">
                  <Bell className="h-4 w-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-72">
                <DropdownMenuLabel>System Telemetry</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <div className="space-y-1.5 px-2 py-1.5 text-xs text-muted-foreground">
                  <p>
                    <strong className="text-foreground">OCR Engine:</strong>{" "}
                    {health?.ocr_engine ?? "Not connected"}
                  </p>
                  <p>
                    <strong className="text-foreground">Database:</strong>{" "}
                    {health?.database ?? "Unavailable"}
                  </p>
                  <p>
                    <strong className="text-foreground">Rule Standard:</strong>{" "}
                    {health?.pcr_rules_version ?? "PCR 2011"}
                  </p>
                </div>
              </DropdownMenuContent>
            </DropdownMenu>

            {/* User account area */}
            {user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" size="sm" className="gap-2">
                    <UserCircle2 className="h-4 w-4 text-muted-foreground" />
                    <span className="max-w-[120px] truncate">{user.display_name}</span>
                    <Badge variant="secondary" className="hidden text-[10px] sm:inline-flex">
                      {user.role}
                    </Badge>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuLabel>
                    <div className="text-sm font-medium">{user.display_name}</div>
                    <div className="text-xs font-normal text-muted-foreground">
                      @{user.username} · {user.role}
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild>
                    <Link href="/settings">Workspace &amp; Settings</Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/history">My Inspections</Link>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={signOut} className="text-destructive">
                    <LogOut className="mr-2 h-4 w-4" />
                    Sign out
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <Button asChild size="sm" variant="default">
                <Link href="/login">
                  <LogIn className="mr-1.5 h-3.5 w-3.5" />
                  Sign In
                </Link>
              </Button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <div className="mx-auto w-full max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
