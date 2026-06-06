FROM python:3.10-slim

WORKDIR /app

# Install system dependencies if needed (like build-essential for ChromaDB or others)
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Set python path
ENV PYTHONPATH=/app

CMD ["python", "episim_standalone.py", "--demo"]
