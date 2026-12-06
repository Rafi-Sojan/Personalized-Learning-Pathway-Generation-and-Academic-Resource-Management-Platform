FROM node:24.22.1-alpine3.24@sha256:06d7adf3e0ef61a13f1d28682726366f97a15aa1888c934d3ecec86c33918b53 AS build
WORKDIR /app

ARG VITE_API_URL=http://localhost:8000/api/v1
ENV VITE_API_URL=${VITE_API_URL}

COPY package*.json ./
RUN npm install --global npm@11.21.1 && npm ci

COPY . .
RUN npm run build

# Production Nginx image
FROM nginx:1.31.0-alpine@sha256:2f07d83bf561b506400dc183b1b2003803e39efbd22451f848adaba14d28c7c7

ARG API_CONNECT_SRC="http://localhost:8000 http://127.0.0.1:8000"
ENV API_CONNECT_SRC=${API_CONNECT_SRC}

# Apply Alpine security updates to the installed shell, TLS, and XML packages.
RUN apk upgrade --no-cache busybox busybox-binsh ssl_client libcrypto3 libssl3 libxml2 libxslt

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/templates/default.conf.template

EXPOSE 5173

CMD ["nginx", "-g", "daemon off;"]
