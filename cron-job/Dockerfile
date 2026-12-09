FROM python:3.12-alpine AS broken
WORKDIR /app
FROM broken AS fixed
COPY daily_report.py .
