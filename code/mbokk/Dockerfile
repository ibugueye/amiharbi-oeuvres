# Image de Mbokk (chapitres 8 et 19). Construite une fois par commit, identique partout.
FROM python:3.12-slim AS construction
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 10001 mbokk
COPY --from=construction /install /usr/local
COPY migrations ./migrations
# La version de l'image est inscrite dedans : /pret la renvoie.
ARG VERSION=dev
ENV MBOKK_VERSION=$VERSION PYTHONUNBUFFERED=1
USER mbokk
EXPOSE 8000
# Arrêt propre : uvicorn finit les requêtes en cours quand il reçoit SIGTERM.
CMD ["uvicorn", "mbokk.app:creer_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--timeout-graceful-shutdown", "20"]
