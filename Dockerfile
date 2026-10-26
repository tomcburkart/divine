# Divine in one image: start it and the game is served to every device on your network.
#
#   docker run --rm -p 8000:8000 -e DIVINE_PUBLIC_URL=http://192.168.1.20:8000 ghcr.io/tomcburkart/divine
#
# DIVINE_PUBLIC_URL is this computer's address on the network (optional); the lobby shows it
# so the others know where to go. A container can't find it out by itself.
FROM python:3.12-slim

# Install the package (engine, server, theme artwork and web client), then drop the sources.
COPY . /tmp/divine
RUN pip install --no-cache-dir /tmp/divine \
    && rm -rf /tmp/divine \
    && useradd --create-home --uid 1000 divine

USER divine
EXPOSE 8000
CMD ["divine", "server", "--host", "0.0.0.0", "--port", "8000"]
