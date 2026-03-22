FROM python:3.12-slim

LABEL maintainer="docker-watchdog"
LABEL description="Monitors Docker container health and sends email alerts"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY watchdog.py .
COPY config.py .

# Mount Docker socket from host at runtime
# docker run -v /var/run/docker.sock:/var/run/docker.sock ...
CMD ["python", "-u", "watchdog.py"]
