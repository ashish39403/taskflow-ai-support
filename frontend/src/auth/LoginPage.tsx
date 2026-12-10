import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { CircleAlert, Loader2 } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Logo } from "@/components/shared/Logo";

import { useAuth } from "./AuthProvider";
import { AuthError, authFailureMessage } from "./authService";
import { loginSchema, type LoginFormValues } from "./loginSchema";

interface LoginLocationState {
  from?: string;
  sessionExpired?: boolean;
  message?: string | null;
}

function safeReturnTo(from: string | undefined): string {
  if (!from || !from.startsWith("/") || from.startsWith("//"))
    return "/dashboard";
  if (from.startsWith("/login")) return "/dashboard";
  return from;
}

export function LoginPage() {
  const {
    status,
    signIn,
    confirmMfa,
    confirmNewPassword,
    isConfigured,
  } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);
  const [challenge, setChallenge] = useState<"mfa" | "new_password" | null>(
    null,
  );
  const [mfaCode, setMfaCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newPasswordConfirmation, setNewPasswordConfirmation] = useState("");

  const locationState = (location.state ?? {}) as LoginLocationState;

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
    mode: "onBlur",
  });

  if (status === "authenticated") {
    return <Navigate to={safeReturnTo(locationState.from)} replace />;
  }

  const returnTo = safeReturnTo(locationState.from);

  function errorMessage(error: unknown): string {
    if (error instanceof AuthError) return error.message;
    if (error instanceof Error && error.message) return error.message;
    return authFailureMessage("unknown");
  }

  async function onSubmit(values: LoginFormValues) {
    setFormError(null);
    try {
      const result = await signIn(values.email, values.password);
      if (result.outcome === "signed_in") {
        navigate(returnTo, { replace: true });
      } else {
        setChallenge(
          result.outcome === "new_password_required" ? "new_password" : "mfa",
        );
      }
    } catch (error) {
      setFormError(errorMessage(error));
    }
  }

  async function onConfirmMfa(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    try {
      const result = await confirmMfa(mfaCode.trim());
      if (result.outcome === "signed_in") {
        navigate(returnTo, { replace: true });
      } else {
        setFormError(authFailureMessage("mfa_required"));
      }
    } catch (error) {
      setFormError(errorMessage(error));
    }
  }

  async function onConfirmNewPassword(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    if (newPassword.length < 8) {
      setFormError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== newPasswordConfirmation) {
      setFormError("New passwords do not match.");
      return;
    }
    try {
      const result = await confirmNewPassword(newPassword);
      if (result.outcome === "signed_in") {
        navigate(returnTo, { replace: true });
      } else {
        setFormError("Please complete the next sign-in step.");
      }
    } catch (error) {
      setFormError(errorMessage(error));
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-background px-4 py-10">
      <div className="w-full max-w-[380px]">
        <div className="mb-8 flex justify-center">
          <Logo />
        </div>
        <Card className="shadow-sm">
          <CardHeader className="space-y-1 pb-4">
            <h1 className="text-lg font-semibold tracking-tight">
              Sign in to Taskflow Support
            </h1>
            <p className="text-sm text-muted-foreground">
              Administrator access · single preconfigured operator
            </p>
          </CardHeader>
          <CardContent>
            {locationState.sessionExpired && !formError ? (
              <Alert className="mb-4" variant="default">
                <CircleAlert className="size-4" aria-hidden="true" />
                <AlertTitle>Session expired</AlertTitle>
                <AlertDescription>
                  {locationState.message ?? "Please sign in again to continue."}
                </AlertDescription>
              </Alert>
            ) : null}

            {!isConfigured ? (
              <Alert className="mb-4" variant="destructive">
                <CircleAlert className="size-4" aria-hidden="true" />
                <AlertTitle>Authentication not configured</AlertTitle>
                <AlertDescription>
                  Cognito environment variables are not set for this
                  environment. Sign-in will not work until an administrator
                  configures them.
                </AlertDescription>
              </Alert>
            ) : null}

            {formError ? (
              <Alert className="mb-4" variant="destructive" role="alert">
                <CircleAlert className="size-4" aria-hidden="true" />
                <AlertTitle>Sign-in failed</AlertTitle>
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            ) : null}

            {!challenge ? (
              <form
                onSubmit={(e) => void handleSubmit(onSubmit)(e)}
                noValidate
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="email">Email</Label>
                  <Input
                    id="email"
                    type="email"
                    autoComplete="username"
                    autoFocus
                    aria-invalid={Boolean(errors.email)}
                    aria-describedby={errors.email ? "email-error" : undefined}
                    placeholder="admin@example.com"
                    {...register("email")}
                  />
                  {errors.email ? (
                    <p id="email-error" className="text-xs text-destructive">
                      {errors.email.message}
                    </p>
                  ) : null}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="password">Password</Label>
                  <Input
                    id="password"
                    type="password"
                    autoComplete="current-password"
                    aria-invalid={Boolean(errors.password)}
                    aria-describedby={
                      errors.password ? "password-error" : undefined
                    }
                    {...register("password")}
                  />
                  {errors.password ? (
                    <p id="password-error" className="text-xs text-destructive">
                      {errors.password.message}
                    </p>
                  ) : null}
                </div>
                <Button
                  type="submit"
                  className="w-full"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? (
                    <>
                      <Loader2
                        className="size-4 animate-spin"
                        aria-hidden="true"
                      />
                      Signing in…
                    </>
                  ) : (
                    "Sign in"
                  )}
                </Button>
              </form>
            ) : challenge === "new_password" ? (
              <form
                onSubmit={(e) => void onConfirmNewPassword(e)}
                className="space-y-4"
              >
                <p className="text-sm text-muted-foreground">
                  Set a new permanent password before your first sign-in.
                </p>
                <div className="space-y-1.5">
                  <Label htmlFor="new-password">New password</Label>
                  <Input
                    id="new-password"
                    type="password"
                    autoComplete="new-password"
                    autoFocus
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="new-password-confirmation">
                    Confirm new password
                  </Label>
                  <Input
                    id="new-password-confirmation"
                    type="password"
                    autoComplete="new-password"
                    value={newPasswordConfirmation}
                    onChange={(e) =>
                      setNewPasswordConfirmation(e.target.value)
                    }
                    required
                  />
                </div>
                <Button
                  type="submit"
                  className="w-full"
                  disabled={!newPassword || !newPasswordConfirmation}
                >
                  Set password
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setChallenge(null);
                    setNewPassword("");
                    setNewPasswordConfirmation("");
                    setFormError(null);
                  }}
                >
                  Back
                </Button>
              </form>
            ) : (
              <form
                onSubmit={(e) => void onConfirmMfa(e)}
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="mfa-code">Verification code</Label>
                  <Input
                    id="mfa-code"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    autoFocus
                    value={mfaCode}
                    onChange={(e) => setMfaCode(e.target.value)}
                    required
                  />
                </div>
                <Button
                  type="submit"
                  className="w-full"
                  disabled={!mfaCode.trim()}
                >
                  Verify
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setChallenge(null);
                    setMfaCode("");
                    setFormError(null);
                  }}
                >
                  Back
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
        <p className="mt-4 text-center text-xs text-muted-foreground">
          Public signup is disabled. Contact your administrator for access.
        </p>
      </div>
    </div>
  );
}
