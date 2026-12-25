FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV PYTHONUNBUFFERED=1 NO_BROWSER=1 DATA_DIR=/data PORT=8000
RUN mkdir -p /data
VOLUME /data
EXPOSE 8000
# Set ADMIN_PIN and PUBLIC_URL when you run it.
CMD ["python", "server.py"]
