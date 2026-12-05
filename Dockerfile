# syntax=docker/dockerfile:1

FROM python:3.11-slim

# Không ghi .pyc, log ra stdout ngay, không cache pip
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Cài dependency trước để tận dụng layer cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy code sau, đổi code không phải cài lại thư viện
COPY bot.py .
COPY core ./core

# Chạy bằng user thường thay vì root
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

# Docker/compose tự gọi /health, cùng endpoint UptimeRobot dùng
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT','8080') + '/health', timeout=3)" || exit 1

CMD ["python", "bot.py"]
