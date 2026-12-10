import { useQuery } from "@tanstack/react-query";
import {
  CircleCheck,
  Inbox,
  LayoutDashboard,
  Menu,
  PauseCircle,
  PlayCircle,
  Settings2,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { queryKeys, taskflowApi, type AutomationMode } from "@/api";
import { useAuth } from "@/auth/AuthProvider";
import { Logo } from "@/components/shared/Logo";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/tickets", label: "Inbox", icon: Inbox },
  { to: "/escalations", label: "Escalations", icon: ShieldAlert },
  { to: "/automation", label: "Automation", icon: Settings2 },
] as const;

const MODE_META: Record<
  AutomationMode,
  { label: string; icon: typeof PlayCircle; className: string }
> = {
  Live: {
    label: "Live",
    icon: PlayCircle,
    className: "border-tf-danger/30 bg-tf-danger-subtle text-tf-danger",
  },
  "Dry Run": {
    label: "Dry Run",
    icon: CircleCheck,
    className: "border-tf-warning/40 bg-tf-warning-subtle text-foreground",
  },
  Pause: {
    label: "Pause",
    icon: PauseCircle,
    className: "border-border bg-muted text-muted-foreground",
  },
};

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const { data: escalations } = useQuery({
    queryKey: queryKeys.escalations.list({
      status: "pending",
      priority: "",
      page: 1,
      page_size: 1,
    }),
    queryFn: () =>
      taskflowApi.listEscalations({
        status: "pending",
        priority: "",
        page: 1,
        page_size: 1,
      }),
    staleTime: 30_000,
  });
  const pendingCount = escalations?.pending_count ?? 0;

  return (
    <nav aria-label="Main navigation" className="flex flex-col gap-0.5">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const showBadge = item.to === "/escalations" && pendingCount > 0;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground transition-colors",
                "hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isActive && "bg-muted text-foreground",
              )
            }
          >
            <Icon className="size-4 shrink-0" aria-hidden="true" />
            <span className="flex-1">{item.label}</span>
            {showBadge ? (
              <Badge
                variant="secondary"
                className="h-5 min-w-5 justify-center px-1.5 text-[11px] tabular-nums"
              >
                {pendingCount > 99 ? "99+" : pendingCount}
                <span className="sr-only"> pending escalations</span>
              </Badge>
            ) : null}
          </NavLink>
        );
      })}
    </nav>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center px-4">
        <Logo />
      </div>
      <Separator />
      <div className="flex-1 overflow-y-auto px-2 py-3">
        <NavList onNavigate={onNavigate} />
      </div>
      <Separator />
      <div className="p-3">
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          Internal support workbench
        </p>
      </div>
    </div>
  );
}

function ModeChip() {
  const { data } = useQuery({
    queryKey: queryKeys.automation.settings(),
    queryFn: () => taskflowApi.getAutomationSettings(),
    staleTime: 30_000,
  });
  if (!data) return null;
  const mode = data.mode;
  const meta = MODE_META[mode];
  const Icon = meta.icon;
  return (
    <Badge variant="outline" className={cn("gap-1.5", meta.className)}>
      <Icon className="size-3" aria-hidden="true" />
      {mode === "Live"
        ? "Live Mode"
        : mode === "Dry Run"
          ? "Dry Run"
          : "Paused"}
    </Badge>
  );
}

function UserMenu() {
  const { user, signOut } = useAuth();
  const initials = (user?.email ?? user?.username ?? "A")
    .split(/[@.\s_-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="gap-2 px-1.5"
          aria-label="Account menu"
        >
          <Avatar className="size-6">
            <AvatarFallback className="text-[10px]">
              {initials || "A"}
            </AvatarFallback>
          </Avatar>
          <span className="hidden max-w-40 truncate text-sm sm:inline">
            {user?.email ?? user?.username ?? "Administrator"}
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel className="truncate">
          {user?.email ?? user?.username ?? "Administrator"}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => void signOut()}>
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function AppShell({ children }: { children?: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="min-h-svh bg-background">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-56 border-r border-border bg-sidebar lg:block">
        <Sidebar />
      </aside>

      {/* Mobile sidebar */}
      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="fixed left-3 top-3 z-40 lg:hidden"
            aria-label="Open navigation"
          >
            <Menu className="size-4" aria-hidden="true" />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-56 p-0">
          <SheetHeader className="sr-only">
            <SheetTitle>Navigation</SheetTitle>
          </SheetHeader>
          <Sidebar onNavigate={() => setMobileOpen(false)} />
        </SheetContent>
      </Sheet>

      <div className="lg:pl-56">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-border bg-background/95 px-4 pl-14 backdrop-blur lg:px-6 lg:pl-6">
          <div className="flex min-w-0 items-center gap-3">
            <ModeChip />
            {taskflowApi.kind === "mock" ? (
              <Badge
                variant="outline"
                className="hidden border-tf-warning/40 bg-tf-warning-subtle text-foreground sm:inline-flex"
                title="Frontend scaffold with minimal sample data; no backend integration."
              >
                <TriangleAlert className="size-3" aria-hidden="true" />
                Sample data
              </Badge>
            ) : (
              <Badge
                variant="outline"
                className="hidden border-tf-warning/40 bg-tf-warning-subtle text-foreground sm:inline-flex"
                title="Dashboard, tickets, drafts, automation settings, and delivery status use the authenticated FastAPI backend. Live Mode is gated by provider and policy checks."
              >
                <TriangleAlert className="size-3" aria-hidden="true" />
                Backend connected
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-2">
            <UserMenu />
          </div>
        </header>

        <main
          id="main-content"
          className="mx-auto w-full max-w-[1400px] px-4 py-5 lg:px-6"
          key={location.pathname}
        >
          {children ?? <Outlet />}
        </main>
      </div>
    </div>
  );
}
