import { lazy, Suspense } from "react";
import {
  createBrowserRouter,
  Navigate,
  type RouteObject,
} from "react-router-dom";

import { LoginPage } from "@/auth/LoginPage";
import { FullPageLoading, ProtectedRoute } from "@/auth/ProtectedRoute";

import { AppShell } from "./AppShell";
import { NotFound } from "./NotFound";

const DashboardPage = lazy(() =>
  import("@/dashboard/DashboardPage").then((m) => ({
    default: m.DashboardPage,
  })),
);
const TicketsPage = lazy(() =>
  import("@/tickets/TicketsPage").then((m) => ({ default: m.TicketsPage })),
);
const ConversationPage = lazy(() =>
  import("@/conversations/ConversationPage").then((m) => ({
    default: m.ConversationPage,
  })),
);
const EscalationsPage = lazy(() =>
  import("@/escalations/EscalationsPage").then((m) => ({
    default: m.EscalationsPage,
  })),
);
const AutomationPage = lazy(() =>
  import("@/automation/AutomationPage").then((m) => ({
    default: m.AutomationPage,
  })),
);

function Page({ children }: { children: React.ReactNode }) {
  return <Suspense fallback={<FullPageLoading />}>{children}</Suspense>;
}

/** Authenticated admin workspace. Backend independently authorizes every request. */
const appChildren: RouteObject[] = [
  { index: true, element: <Navigate to="/dashboard" replace /> },
  {
    path: "dashboard",
    element: (
      <Page>
        <DashboardPage />
      </Page>
    ),
  },
  {
    path: "tickets",
    element: (
      <Page>
        <TicketsPage />
      </Page>
    ),
  },
  {
    path: "tickets/:ticketId",
    element: (
      <Page>
        <ConversationPage />
      </Page>
    ),
  },
  {
    path: "escalations",
    element: (
      <Page>
        <EscalationsPage />
      </Page>
    ),
  },
  {
    path: "automation",
    element: (
      <Page>
        <AutomationPage />
      </Page>
    ),
  },
];

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  {
    path: "/",
    element: (
      <ProtectedRoute>
        <AppShell />
      </ProtectedRoute>
    ),
    children: appChildren,
  },
  { path: "*", element: <NotFound /> },
]);
