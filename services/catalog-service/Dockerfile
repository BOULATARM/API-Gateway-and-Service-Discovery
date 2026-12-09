# syntax=docker/dockerfile:1
FROM maven:3.10.0-eclipse-temurin-17@sha256:7d92f4b97ceca94699c70dfe41e186115de1a9e34dd50413ab3f96ce32bc60ec AS build
WORKDIR /build
COPY pom.xml ./
# Separate dependency layer; cache is not part of the delivered runtime image.
RUN --mount=type=cache,target=/root/.m2 mvn --batch-mode --no-transfer-progress dependency:go-offline
COPY src ./src
# Full isolated Maven suite is run separately before release, with an ephemeral test key.
RUN --mount=type=cache,target=/root/.m2 mvn --batch-mode --no-transfer-progress -DskipTests package

FROM eclipse-temurin:17-jre-jammy@sha256:fd8fcfc0a08450cb9989b780d5c2d4e62d10d94bb7a0624e41d5431dc09fbaf9
RUN apt-get update && apt-get install -y --no-install-recommends sqlite3 curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 catalog \
    && useradd --uid 10001 --gid catalog --no-create-home --shell /usr/sbin/nologin catalog \
    && mkdir -p /app/data /app/docker && chown -R catalog:catalog /app
WORKDIR /app
COPY --from=build --chown=catalog:catalog /build/target/catalog-service-0.0.1-SNAPSHOT.jar /app/catalog-service.jar
COPY --chown=catalog:catalog data/schema.sql /app/docker/schema.sql
COPY --chown=catalog:catalog docker/demo-seed.sql docker/entrypoint.sh docker/register-catalog.sh /app/docker/
RUN sed -i 's/\r$//' /app/docker/*.sh /app/docker/*.sql \
    && chmod 0555 /app/docker/entrypoint.sh /app/docker/register-catalog.sh
ENV CATALOG_DATABASE_URL=jdbc:sqlite:/app/data/catalog.db \
    CATALOG_BIND_ADDRESS=0.0.0.0 CATALOG_PORT=8082 CATALOG_INIT_DEMO=true
USER 10001:10001
EXPOSE 8082
HEALTHCHECK --start-period=40s --interval=10s --timeout=3s --retries=6 \
    CMD curl --fail --silent --show-error "http://127.0.0.1:${SERVER_PORT:-${CATALOG_PORT:-8082}}/products" > /dev/null || exit 1
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["java", "-jar", "/app/catalog-service.jar"]
