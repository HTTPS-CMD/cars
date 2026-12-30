FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# No apt packages needed: psycopg[binary] ships libpq and the healthcheck uses Python (so the build works on networks without Debian access).
# Optional PyPI mirror for networks that cannot reach pypi.org (empty = official index).
ARG PIP_MIRROR=""
RUN useradd --create-home --uid 1000 app

COPY requirements/base.txt requirements/base.txt
RUN pip install --no-cache-dir ${PIP_MIRROR:+-i $PIP_MIRROR} -r requirements/base.txt

COPY . .
RUN mkdir -p /app/media /app/staticfiles && chown -R app:app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health/',timeout=4).status==200 else 1)"

# ASGI server (HTTP + WebSocket)
CMD ["sh", "-c", "python manage.py collectstatic --noinput && uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-2} --proxy-headers --forwarded-allow-ips='*'"]
