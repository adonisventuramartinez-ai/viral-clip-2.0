FROM python:3.11-slim

# Node 22 (imagen oficial) para HyperFrames: tarjetas animadas HTML+GSAP -> MP4
COPY --from=node:22-slim /usr/local /usr/local

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg espeak-ng fonts-dejavu-core fonts-montserrat ca-certificates git curl \
 && apt-get install -y --no-install-recommends \
      libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 \
      libatspi2.0-0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 \
      libpango-1.0-0 libcairo2 \
 && (apt-get install -y --no-install-recommends libasound2t64 || apt-get install -y --no-install-recommends libasound2) \
 && rm -rf /var/lib/apt/lists/*

# yt-dlp necesita un runtime de JavaScript (Deno) para resolver YouTube
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno

# HyperFrames (Apache-2.0): Chrome headless renderiza las tarjetas al MP4. Solo CPU.
# El navegador se baja en la construcción para que el primer trabajo no espere.
ARG HYPERFRAMES_VERSION=0.10.10
RUN npm install -g --prefix /opt/hf "hyperframes@${HYPERFRAMES_VERSION}" --no-fund --no-audit \
 && ln -sf /opt/hf/bin/hyperframes /usr/local/bin/hyperframes \
 && hyperframes telemetry disable >/dev/null 2>&1 || true
RUN hyperframes browser ensure || echo "aviso: Chrome se bajará en el primer render"

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Complementos livianos: el modelo de rembg (recorte) y la voz offline de kokoro
# quedan horneados para que el primer trabajo no espere una descarga.
RUN python -c "from rembg import new_session; new_session('u2netp')" \
 && echo "aviso: rembg listo" || echo "aviso: rembg se bajará en el primer uso"
ENV KOKORO_MODEL=/opt/kokoro/kokoro-v1.0.onnx \
    KOKORO_VOICES=/opt/kokoro/voices-v1.0.bin
RUN mkdir -p /opt/kokoro \
 && (curl -fL --retry 3 -o /opt/kokoro/kokoro-v1.0.onnx \
       https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx \
     && curl -fL --retry 3 -o /opt/kokoro/voices-v1.0.bin \
       https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin) \
     || echo "aviso: kokoro se bajará en el primer uso"

# Pesados (demucs + moondream): piden torch y ~4 GB de RAM. Apagados por defecto.
# Para prenderlos: docker build --build-arg AI_PESADO=1 ...
ARG AI_PESADO=0
RUN if [ "$AI_PESADO" = "1" ]; then \
      pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchaudio \
      && pip install --no-cache-dir demucs transformers accelerate sentencepiece; \
    fi

# yt-dlp se actualiza en CADA reconstrucción: INICIAR-WORKER pasa la fecha/hora en YTDLP_BUST, así Docker
# no reutiliza una versión vieja guardada en caché (YouTube cambia casi cada semana).
ARG YTDLP_BUST=0
RUN echo "actualizando yt-dlp ($YTDLP_BUST)" \
 && pip install --no-cache-dir -U "yt-dlp[default]" \
 && yt-dlp --version

COPY . .

# El arranque corre con saltos de línea de Linux aunque el archivo venga de Windows
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

# Docker marca el contenedor como "unhealthy" si el worker deja de dar señales de vida (healthcheck.py)
HEALTHCHECK --interval=60s --timeout=10s --start-period=180s --retries=3 CMD ["python", "healthcheck.py"]

ENTRYPOINT ["./docker-entrypoint.sh"]
