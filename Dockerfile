FROM python:3.14-slim

# LibreOffice converts PPTX to PDF; the fonts keep Hebrew slides readable.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libreoffice-impress fonts-dejavu fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Mount a volume at /data to keep the data. tools/serve.py starts as root only to hand /data to "app", then gives root up.
RUN useradd --create-home app && mkdir /data
ENV SMARTCLASS_DATA_DIR=/data PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["python", "manage.py", "serve"]
