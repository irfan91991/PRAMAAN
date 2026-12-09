FROM python:3.13-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libseccomp2 make && rm -rf /var/lib/apt/lists/*
COPY requirements-postgres.txt requirements-pdf.txt Makefile ./
COPY scripts/install_ocr_data.py scripts/
RUN pip install --no-cache-dir -r requirements-postgres.txt && make pdf-reader
COPY desk desk
COPY research research
COPY sources sources
COPY fixtures fixtures
COPY migrations migrations
COPY ui ui
RUN useradd --system --uid 10001 --home-dir /app desk && chown desk:desk /app/.state
USER desk
ENV DESK_HOST=0.0.0.0 PORT=8787 DESK_WORKERS=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8787
CMD ["python", "-m", "desk", "serve"]
