# Same version as @playwright/test in package.json: the image brings its three browsers.
FROM mcr.microsoft.com/playwright:v1.65.0-noble
WORKDIR /e2e
COPY package.json package-lock.json tsconfig.json run.sh redact.mjs ./
RUN npm ci --no-audit --no-fund
ENTRYPOINT ["sh", "/e2e/run.sh"]
