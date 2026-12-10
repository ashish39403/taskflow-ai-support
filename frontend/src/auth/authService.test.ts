import { describe, expect, it } from "vitest";

import { toAuthError } from "./authService";

describe("toAuthError", () => {
  it("distinguishes Cognito app clients configured with a secret", () => {
    const cognitoError = new Error(
      "Client example is configured with secret but SECRET_HASH was not received",
    );
    cognitoError.name = "NotAuthorizedException";

    const result = toAuthError(cognitoError);
    expect(result.kind).toBe("client_secret_required");
    expect(result.message).toMatch(/client secret/i);
    expect(result.message).toMatch(/without a secret/i);
  });

  it("still maps ordinary not-authorized failures to invalid credentials", () => {
    const cognitoError = new Error("Incorrect username or password.");
    cognitoError.name = "NotAuthorizedException";

    expect(toAuthError(cognitoError).kind).toBe("invalid_credentials");
  });
});
