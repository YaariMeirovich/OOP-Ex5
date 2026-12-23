FROM python:3.14-slim

# LibreOffice converts PPTX to PDF; the fonts keep Hebrew slides readable.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libreoffice-impress fonts-dejavu fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV SMARTCLASS_DATA_DIR=/data
VOLUME /data
EXPOSE 8000
# One worker: live rooms are kept in memory.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
