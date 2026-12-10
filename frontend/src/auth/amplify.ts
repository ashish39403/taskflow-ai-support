import { Amplify } from "aws-amplify";

/**
 * Public, browser-safe Cognito configuration (approved `VITE_*` names).
 * No client secrets. Backend independently verifies tokens; frontend
 * session state is a UX control only.
 */

const env = import.meta.env as Record<string, string | undefined>;

export interface CognitoPublicConfig {
  region: string;
  userPoolId: string;
  userPoolClientId: string;
  /** Cognito hosted-UI domain; only needed for OAuth flows. */
  domain: string;
}

export function readCognitoConfig(): CognitoPublicConfig {
  return {
    region: env.VITE_COGNITO_REGION ?? "",
    userPoolId: env.VITE_COGNITO_USER_POOL_ID ?? "",
    userPoolClientId: env.VITE_COGNITO_USER_POOL_CLIENT_ID ?? "",
    domain: env.VITE_COGNITO_DOMAIN ?? "",
  };
}

export function isCognitoConfigured(
  config: CognitoPublicConfig = readCognitoConfig(),
): boolean {
  // Amplify derives the Cognito region from the user pool ID.
  return Boolean(config.userPoolId && config.userPoolClientId);
}

let configured = false;

export function configureAmplify(): boolean {
  if (configured) return true;
  const config = readCognitoConfig();
  if (!isCognitoConfigured(config)) return false;

  Amplify.configure({
    Auth: {
      Cognito: {
        userPoolId: config.userPoolId,
        userPoolClientId: config.userPoolClientId,
        loginWith: {
          email: true,
          ...(config.domain
            ? {
                oauth: {
                  domain: config.domain,
                  scopes: ["openid", "email", "profile"],
                  redirectSignIn: [window.location.origin],
                  redirectSignOut: [window.location.origin],
                  responseType: "code" as const,
                },
              }
            : {}),
        },
      },
    },
  });
  configured = true;
  return true;
}
