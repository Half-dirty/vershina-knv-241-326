FROM python:3.14.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 app
COPY --chown=app:app . .
RUN mkdir -p logs staticfiles && \
    chown -R app:app /app
USER app
EXPOSE 8000
CMD python manage.py migrate --noinput && \
    python manage.py collectstatic --noinput && \
    exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --worker-class gthread \
    --threads 4 \
    --access-logfile -
