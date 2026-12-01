# Frontend development image (Vite dev server with hot reload).
FROM node:22-alpine AS dev

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# --- Built SPA -----------------------------------------------------------------------------------
FROM dev AS build
RUN npm run build

# Static files served by nginx. The configuration (proxy of /api/) is mounted by Compose.
FROM nginx:1.28-alpine AS web
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx-security-headers.conf /etc/nginx/security-headers.conf
