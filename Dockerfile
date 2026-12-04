FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot ./bot
COPY docs/jumboqlar_namuna.json ./docs/
EXPOSE 8080
VOLUME ["/app/data"]
CMD ["python", "-m", "bot"]
