FROM node:24-alpine AS build
WORKDIR /app
COPY package.json ./
COPY scripts/build.mjs scripts/build.mjs
COPY src src
COPY public public
RUN node scripts/build.mjs
FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=8080
COPY --from=build --chown=node:node /app/dist dist
COPY --chown=node:node server.mjs ./
COPY --chown=node:node src src
USER node
EXPOSE 8080
CMD ["node", "server.mjs"]
