FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ASKAI_CLOUD_MODE=true \
    PORT=7860

# System libraries for OpenCV headless, soundfile, ffmpeg audio, and git (Silero VAD)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libsndfile1 \
    libgl1 \
    libglib2.0-0 \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

# Use UID 1000 for Hugging Face Spaces & non-root cloud container compatibility
RUN useradd -m -u 1000 user
WORKDIR /app

# Install CPU-only PyTorch & torchaudio first to keep the cloud image small & fast
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu

COPY --chown=user:user requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=user:user . /app
RUN mkdir -p /app/database && chown -R user:user /app

USER user
ENV HOME=/home/user \
    PATH="/home/user/.local/bin:${PATH}" \
    TORCH_HOME=/home/user/.cache/torch

# Pre-cache Silero VAD model so startup is instant
RUN python -c "import torch; torch.hub.load('snakers4/silero-vad', 'silero_vad', trust_repo=True)"

EXPOSE 7860

CMD ["sh", "-c", "uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
