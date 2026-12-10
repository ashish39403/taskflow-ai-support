import { Navigate, Outlet, useLocation } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import { useAuth } from "./AuthProvider";

export function FullPageLoading({ label = "Loading…" }: { label?: string }) {
  return (
    <div
      className="flex min-h-svh items-center justify-center bg-background"
      role="status"
    >
      <div className="w-72 space-y-3" aria-label={label}>
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
      </div>
    </div>
  );
}

/** Route protection for UX; backend independently authorizes every request. */
export function ProtectedRoute({ children }: { children?: React.ReactNode }) {
  const { status, error, retry } = useAuth();
  const location = useLocation();

  if (status === "loading")
    return <FullPageLoading label="Verifying session" />;

  if (status === "unauthenticated") {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: location.pathname + location.search,
          sessionExpired: Boolean(error),
          message: error,
        }}
      />
    );
  }

  if (status === "error") {
    return (
      <div className="flex min-h-svh items-center justify-center bg-background p-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>We couldn’t verify your session</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">
              {error ??
                "Something went wrong checking your sign-in. Please retry."}
            </p>
            <div className="flex gap-2">
              <Button onClick={() => void retry()}>Retry</Button>
              <Button variant="outline" onClick={() => void retry()}>
                Back to sign in
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return children ?? <Outlet />;
}
