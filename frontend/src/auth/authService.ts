import {
  confirmSignIn,
  fetchAuthSession,
  getCurrentUser,
  signIn as amplifySignIn,
  signOut as amplifySignOut,
  type SignInInput,
} from "aws-amplify/auth";

import { isCognitoConfigured } from "./amplify";

/** Safe, typed auth error. Never contains tokens or provider payloads. */
export type AuthFailureKind =
  | "not_configured"
  | "client_secret_required"
  | "invalid_credentials"
  | "unconfirmed"
  | "throttled"
  | "network"
  | "mfa_required"
  | "mfa_invalid"
  | "session_expired"
  | "unknown";

export class AuthError extends Error {
  readonly kind: AuthFailureKind;

  constructor(kind: AuthFailureKind, message?: string) {
    super(message ?? authFailureMessage(kind));
    this.name = "AuthError";
    this.kind = kind;
  }
}

export function authFailureMessage(kind: AuthFailureKind): string {
  switch (kind) {
    case "not_configured":
      return "Authentication is not configured for this environment. Contact your administrator.";
    case "client_secret_required":
      return "This Cognito app client has a client secret. Browser sign-in requires an app client without a secret, or a backend auth proxy.";
    case "invalid_credentials":
      return "The email or password you entered is incorrect.";
    case "unconfirmed":
      return "This account has not been confirmed. Contact your administrator.";
    case "throttled":
      return "Too many attempts. Wait a moment and try again.";
    case "network":
      return "Unable to reach the sign-in service. Check your connection and retry.";
    case "mfa_required":
      return "Additional verification is required for this account.";
    case "mfa_invalid":
      return "The verification code is incorrect or has expired.";
    case "session_expired":
      return "Your session has expired. Please sign in again.";
    case "unknown":
    default:
      return "We could not sign you in. Please try again.";
  }
}

export function toAuthError(error: unknown): AuthError {
  if (error instanceof AuthError) return error;

  const name = error instanceof Error ? error.name : "";
  const message = error instanceof Error ? error.message : "";

  if (/SECRET_HASH/i.test(message) || /configured with secret/i.test(message)) {
    return new AuthError("client_secret_required");
  }

  if (
    name === "NotAuthorizedException" ||
    name === "NotAuthorized" ||
    /incorrect/i.test(message)
  ) {
    return new AuthError("invalid_credentials");
  }
  if (name === "UserNotFoundException" || name === "UserNotFound") {
    return new AuthError("invalid_credentials");
  }
  if (name === "UserNotConfirmedException" || name === "UserNotConfirmed") {
    return new AuthError("unconfirmed");
  }
  if (
    name === "LimitExceededException" ||
    name === "TooManyRequestsException" ||
    name === "TooManyFailedAttemptsException" ||
    name === "ThrottlingException"
  ) {
    return new AuthError("throttled");
  }
  if (name === "NetworkError" || /network/i.test(message)) {
    return new AuthError("network");
  }
  if (name === "CodeMismatchException" || name === "ExpiredCodeException") {
    return new AuthError("mfa_invalid");
  }
  return new AuthError("unknown");
}

export interface AuthUser {
  id: string;
  email: string | null;
  username: string;
}

export type SignInOutcome =
  | "signed_in"
  | "mfa_required"
  | "new_password_required";

export interface SignInResult {
  outcome: SignInOutcome;
  /** MFA challenge type when outcome === 'mfa_required'. */
  challengeName: string | null;
}

function requireConfigured(): void {
  if (!isCognitoConfigured()) throw new AuthError("not_configured");
}

export async function signIn(
  username: string,
  password: string,
): Promise<SignInResult> {
  requireConfigured();
  try {
    const input: SignInInput = { username, password };
    const result = await amplifySignIn(input);
    if (result.isSignedIn) return { outcome: "signed_in", challengeName: null };

    const step = result.nextStep?.signInStep ?? "";
    if (step === "CONFIRM_SIGN_UP") throw new AuthError("unconfirmed");
    if (step === "CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED") {
      return { outcome: "new_password_required", challengeName: step };
    }
    return { outcome: "mfa_required", challengeName: step || null };
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw toAuthError(error);
  }
}

/** Complete a Cognito MFA / verification challenge with a code. */
export async function confirmMfa(code: string): Promise<SignInResult> {
  requireConfigured();
  try {
    const result = await confirmSignIn({ challengeResponse: code });
    if (result.isSignedIn) return { outcome: "signed_in", challengeName: null };
    return {
      outcome: "mfa_required",
      challengeName: result.nextStep?.signInStep ?? null,
    };
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw toAuthError(error);
  }
}

/** Complete Cognito's first-login password change challenge. */
export async function confirmNewPassword(
  password: string,
): Promise<SignInResult> {
  requireConfigured();
  try {
    const result = await confirmSignIn({ challengeResponse: password });
    if (result.isSignedIn) return { outcome: "signed_in", challengeName: null };
    return {
      outcome: "new_password_required",
      challengeName: result.nextStep?.signInStep ?? null,
    };
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw toAuthError(error);
  }
}

export async function signOut(): Promise<void> {
  try {
    await amplifySignOut();
  } catch {
    // Sign-out locally regardless; never leak provider detail.
  }
}

export async function getSession(): Promise<AuthUser | null> {
  if (!isCognitoConfigured()) return null;
  try {
    const session = await fetchAuthSession();
    if (!session.tokens) return null;
    const currentUser = await getCurrentUser();
    const attrs = currentUser.signInDetails?.loginId ?? currentUser.username;
    const email =
      session.tokens.idToken?.payload?.email &&
      typeof session.tokens.idToken.payload.email === "string"
        ? session.tokens.idToken.payload.email
        : null;
    return {
      id: currentUser.userId,
      email: email ?? (typeof attrs === "string" ? attrs : null),
      username: currentUser.username,
    };
  } catch {
    return null;
  }
}

/** Access token for authenticated FastAPI requests. */
export async function getAccessToken(): Promise<string | null> {
  if (!isCognitoConfigured()) return null;
  try {
    const session = await fetchAuthSession();
    const token = session.tokens?.accessToken?.toString();
    return token ?? null;
  } catch {
    return null;
  }
}

/** Force token refresh; returns false when the session can no longer renew. */
export async function refreshSession(): Promise<boolean> {
  if (!isCognitoConfigured()) return false;
  try {
    const session = await fetchAuthSession({ forceRefresh: true });
    return Boolean(session.tokens);
  } catch {
    return false;
  }
}

/** True when a session exists; safe to poll. */
export async function hasValidSession(): Promise<boolean> {
  const session = await getSession();
  return session !== null;
}
