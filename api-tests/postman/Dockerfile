# Newman (Postman's command-line runner), with its exact dependencies from package-lock.json.
FROM node:22-alpine
WORKDIR /newman
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
# Only the JUnit report is kept: Newman's JSON report would include the tokens of the run.
CMD ["node_modules/.bin/newman", "run", "/collection/IMSI.postman_collection.json", \
     "--environment", "/run-data/newman-environment.json", \
     "--reporters", "cli,junit", "--reporter-junit-export", "/reports/newman-junit.xml"]
