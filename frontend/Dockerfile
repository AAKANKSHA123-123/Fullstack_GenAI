FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
# Nginx reverse proxy to backend
RUN sed -i 's#location / {#location / { try_files $uri $uri/ /index.html; }#' /etc/nginx/conf.d/default.conf && \
    printf "\nserver {\n  listen 80;\n  server_name _;\n  location /api/ {\n    proxy_pass http://backend:8000/;\n  }\n}\n" > /etc/nginx/conf.d/api.conf
EXPOSE 80
