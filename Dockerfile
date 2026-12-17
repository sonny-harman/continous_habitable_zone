FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt
COPY hzplot ./hzplot
COPY webapp ./webapp
ENV PORT=8000
EXPOSE 8000
# Matplotlib is not thread-safe, so each worker renders one plot at a time (a lock in app.py); scale with workers.
CMD ["sh", "-c", "gunicorn --workers 2 --timeout 90 --bind 0.0.0.0:${PORT} webapp.app:app"]
