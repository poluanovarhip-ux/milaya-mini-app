FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MILAYA_CLOUD=1
COPY bot.py webapp.py catalogue.json index.html ./
CMD ["python", "-u", "bot.py"]
