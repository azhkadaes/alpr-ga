FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV NITRO_PRESET=node-server VITE_API_BASE_URL=/api/v1
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=5173
COPY --from=build --chown=node:node /app/.output ./.output
USER node
EXPOSE 5173
CMD ["node", ".output/server/index.mjs"]
