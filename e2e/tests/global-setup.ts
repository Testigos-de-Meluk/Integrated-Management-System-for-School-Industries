import { readFileSync, writeFileSync } from "node:fs";

import { call, secret, TOKEN_FILE, totp } from "./support.ts";

/** Signs in the account that prepares the data (created by seed.py), once per run. */
export default async function globalSetup(): Promise<void> {
  const account = JSON.parse(readFileSync("/run-data/account.json", "utf8")) as { email: string; password: string };
  secret(account.password);
  const login = await call<{ step: string; pre_auth_token: string }>("POST", "/auth/login/", account);
  if (login.step !== "ENROLL_AUTHENTICATOR") {
    throw new Error("This environment was already used. First run: docker compose -f docker-compose.e2e.yml down -v");
  }
  const preAuth = { pre_auth_token: secret(login.pre_auth_token) };
  const { secret: key } = await call<{ secret: string }>("POST", "/auth/enrollment/", preAuth);
  const session = await call<{ access_token: string }>("POST", "/auth/enrollment/confirm/", {
    ...preAuth,
    code: totp(secret(key)),
  });
  writeFileSync(TOKEN_FILE, secret(session.access_token));
}
