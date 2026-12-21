FROM node:26.15.1-alpine3.24@sha256:dd6f241b9c59c6b93629e3b597f4581a834bce342b9834a68cd6cb264abe113f AS build
WORKDIR /app

ARG VITE_API_URL=http://localhost:8000/api/v1
ENV VITE_API_URL=${VITE_API_URL}

COPY package*.json ./
RUN npm install --global npm@11.21.1 && npm ci

COPY . .
RUN npm run build

# Production Nginx image
FROM nginx:1.30.8-alpine@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3

ARG API_CONNECT_SRC="http://localhost:8000 http://127.0.0.1:8000"
ENV API_CONNECT_SRC=${API_CONNECT_SRC}

# Apply Alpine security updates to the installed shell, TLS, and XML packages.
RUN apk upgrade --no-cache busybox busybox-binsh ssl_client libcrypto3 libssl3 libxml2 libxslt

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/templates/default.conf.template

EXPOSE 5173

CMD ["nginx", "-g", "daemon off;"]
