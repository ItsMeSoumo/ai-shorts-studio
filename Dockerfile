# Shorts Studio server image (ADR-0003): API + UI + worker in one image, run as a non-root user.
# Build: docker build -t shorts-studio .      Run: deploy/docker-compose.yml

# --- 1. Web UI (static files served by FastAPI)
FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# --- 2. Node runtime to copy into the app image (HyperFrames runs through npx)
FROM node:24-bookworm-slim AS node

# --- 3. App
FROM python:3.12-slim-bookworm
ARG HYPERFRAMES_VERSION=0.9.97
ARG GSAP_VERSION=3.15.0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    STUDIO_ROOT=/srv/studio HOME=/home/studio \
    HYPERFRAMES_VERSION=${HYPERFRAMES_VERSION} \
    HYPERFRAMES_CACHE_DIR=/home/studio/.cache/hyperframes \
    NODE_PATH=/opt/vendor/node_modules \
    PATH=/opt/vendor/node_modules/.bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    GSAP_JS_FILE=/opt/vendor/node_modules/gsap/dist/gsap.min.js

# ffmpeg for audio/video work; the libraries headless Chrome needs; fonts for text rendering.
RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg ca-certificates git tini \
      libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 \
      libxfixes3 libxrandr2 libgbm1 libasound2 libpango-1.0-0 libcairo2 libxshmfence1 fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# /srv/references: on Fargate there is no mount, so the task downloads the reference library there (REFERENCES_DIR
# in deploy/ecs/stack.yaml) and the non-root user must own it. On the server a bind mount covers it.
RUN useradd --create-home --uid 1000 studio \
 && mkdir -p /srv/studio /srv/references /opt/vendor /data /home/studio/.cache/hyperframes \
 && chown -R studio:studio /srv/studio /srv/references /opt/vendor /data /home/studio \
 && chmod 700 /home/studio/.cache/hyperframes

# GSAP + pinned HyperFrames CLI + Lambda adapter installed into /opt/vendor (never committed, ADR-0002).
USER studio
RUN cd /opt/vendor && npm init -y >/dev/null \
 && npm install --no-audit --no-fund \
      gsap@${GSAP_VERSION} \
      hyperframes@${HYPERFRAMES_VERSION} \
      @hyperframes/aws-lambda@${HYPERFRAMES_VERSION} \
 && npx --yes hyperframes@${HYPERFRAMES_VERSION} --version \
 && npx --yes hyperframes@${HYPERFRAMES_VERSION} browser ensure

WORKDIR /srv/studio
COPY --chown=studio:studio pyproject.toml deploy/constraints.txt ./
COPY --chown=studio:studio app ./app
USER root
RUN pip install -c constraints.txt -e . && rm -rf /root/.cache
USER studio
COPY --chown=studio:studio . .
COPY --from=web --chown=studio:studio /web/dist ./web/dist
# Mount points owned by studio, so new named volumes start writable for the non-root user.
# Our self-made SFX (assets/sfx/LICENCES.md) are generated here from a fixed seed, so no audio files live in git.
RUN mkdir -p /srv/studio/jobs /srv/studio/sources /srv/studio/library \
 && python -I assets/sfx/make_sfx.py assets/sfx

EXPOSE 8000
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["uvicorn", "--factory", "app.api.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
