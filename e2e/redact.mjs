// The repository is public and so are its reports. Every secret the tests used (passwords,
// authenticator keys, codes, tokens) is recorded by tests/support.ts and removed here, plus
// anything that looks like a JWT.
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const secrets = existsSync("/tmp/e2e-secrets.txt")
  ? [...new Set(readFileSync("/tmp/e2e-secrets.txt", "utf8").split("\n").filter(Boolean))]
  : [];
// XML escapes some characters of the generated passwords.
const escapeXml = (s) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
let removed = 0;
const replaceAll = (text, secret) => {
  const parts = text.split(secret);
  removed += parts.length - 1;
  return parts.join("[REDACTED]");
};

for (const name of readdirSync("/reports")) {
  if (!/\.(xml|json|md)$/.test(name)) continue;
  const path = join("/reports", name);
  let text = readFileSync(path, "utf8");
  for (const secret of secrets) {
    text = replaceAll(text, secret);
    const escaped = escapeXml(secret);
    if (escaped !== secret) text = replaceAll(text, escaped);
  }
  text = text.replace(/eyJ[\w-]+\.[\w-]+\.[\w-]+/g, () => {
    removed += 1;
    return "[REDACTED]";
  });
  writeFileSync(path, text);
}
console.log(`Reports checked: ${removed} secret(s) removed.`);
