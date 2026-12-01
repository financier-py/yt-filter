FROM mitmproxy/mitmproxy:12.3.1

ARG MAASEA=2ead6ff5950d7722c4aa6658998904ef78eee531
ARG SRC=https://raw.githubusercontent.com/Maasea/sgmodule/${MAASEA}/Script/Youtube

USER root
RUN apt-get update && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
ADD ${SRC}/youtube.response.js ${SRC}/youtube.request.js ${SRC}/youtube.ump.js /app/scripts/
COPY addon.py worker.js /app/
RUN chmod 755 /app /app/scripts && chmod 644 /app/*.* /app/scripts/*
