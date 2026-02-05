FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update \
  && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Create a non-root user (Hugging Face Spaces recommends UID 1000)
RUN useradd -m -u 1000 user

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=user . /app

# Ensure static directory exists and is writable by user
RUN mkdir -p /app/static && chown -R user:user /app/static && chmod -R 755 /app/static

USER user

# Default to port 7860 for Hugging Face Spaces compatibility
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
