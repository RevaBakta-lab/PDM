FROM python:3.13-slim

WORKDIR /app
COPY . .

ENV HOST=0.0.0.0
ENV PORT=8000
ENV DATABASE_PATH=/data/agenda.db

VOLUME ["/data"]
EXPOSE 8000

CMD ["python", "server.py"]
