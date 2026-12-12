FROM node:22-bookworm-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 COMPASS_ENV=production
WORKDIR /srv
COPY backend/requirements.lock /srv/backend/requirements.lock
RUN python -m pip install --no-cache-dir -r /srv/backend/requirements.lock
COPY backend/ /srv/backend/
COPY --from=frontend /src/frontend/dist/ /srv/frontend/dist/
COPY scripts/start-production.sh /srv/scripts/start-production.sh
RUN chmod +x /srv/scripts/start-production.sh && useradd --system --create-home compass && chown -R compass:compass /srv
USER compass
EXPOSE 8000
CMD ["/srv/scripts/start-production.sh"]
