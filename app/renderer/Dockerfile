# Frontend React — build multi-stage: node per la build, nginx per servire
# NB: build context = ROOT del repo (package.json sta lì)

# --- Stage 1: build ---
FROM node:20-alpine AS build
WORKDIR /build

COPY package.json package-lock.json ./
RUN npm ci

COPY tailwind.config.cjs ./
COPY app/renderer ./app/renderer

# URL del backend visto DAL BROWSER dell'utente (non dalla rete docker interna)
ARG VITE_BACKEND_URL=http://localhost:8765
ENV VITE_BACKEND_URL=${VITE_BACKEND_URL}

RUN npm run build

# --- Stage 2: serve ---
FROM nginx:1.27-alpine
COPY app/renderer/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /build/app/renderer/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD wget -q --spider http://127.0.0.1:80/ || exit 1
