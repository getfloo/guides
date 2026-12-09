FROM python:3.12-alpine
WORKDIR /app
COPY packages/shared/message.py ./message.py
COPY apps/web/main.py ./main.py
CMD ["python", "main.py"]
