# Video Downloader — Docker image (Python + ffmpeg + yt-dlp + PO token provider)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# ffmpeg is required by yt-dlp for merging formats and converting to MP3/AVI/WEBM.
# Node.js 22 + git are required to build/run the YouTube PO token provider
# server (bgutil-ytdlp-pot-provider), which lets yt-dlp pass YouTube's
# "Sign in to confirm you're not a bot" check on servers.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg git curl ca-certificates \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Build the PO token provider server (v2.0.2 — must match the pip plugin
# version in requirements.txt). It runs on 127.0.0.1:4416; see start.sh.
RUN git clone --single-branch --branch 2.0.2 \
        https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git /opt/bgutil \
    && cd /opt/bgutil/server && npm ci && npx tsc \
    && rm -rf /root/.npm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x start.sh

EXPOSE 5000

# Render sets $PORT; default to 5000 for local docker runs.
# Long timeout: video downloads + conversion can take minutes.
# start.sh launches the PO token provider first, then gunicorn.
CMD ["./start.sh"]
