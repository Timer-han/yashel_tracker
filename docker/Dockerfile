# docker/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Копирование requirements.txt
COPY requirements.txt .

# Установка Python зависимостей
RUN pip install --no-cache-dir -r requirements.txt

# В образ входят только код бота, API и миграции.
COPY app ./app
COPY migrations ./migrations
COPY main.py ./

# Создание директорий для данных
RUN mkdir -p /app/data

# Внутренний порт веб-API (бот работает в том же процессе, без отдельного порта)
EXPOSE 8000

# Выполнение миграций при старте
CMD ["python", "main.py"]