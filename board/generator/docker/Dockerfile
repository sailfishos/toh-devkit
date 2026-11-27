# Everything board/generator/build.sh needs, in one image: KiCad 10 with its libraries and 3D
# models, Java 25, Freerouting 2.4.1 and zip. Use it through ../build-docker.sh.
# The KiCad image is amd64 only; on an Apple Silicon Mac it runs emulated (slower), or use the
# native KiCad app there instead (docs/HARDWARE.md, "Changing the board").
FROM kicad/kicad:10.0-full

USER root
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends zip curl ca-certificates >/dev/null \
 && rm -rf /var/lib/apt/lists/*

# Java 25 (Eclipse Temurin), for Freerouting
RUN mkdir -p /opt/jdk \
 && curl -sSfL "https://api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jdk/hotspot/normal/eclipse" \
    | tar xz -C /opt/jdk --strip-components=1 \
 && /opt/jdk/bin/java -version

# Freerouting 2.4.1, checked against the jar the board was routed with
RUN curl -sSfL -o /opt/freerouting-2.4.1.jar \
      https://github.com/freerouting/freerouting/releases/download/v2.4.1/freerouting-2.4.1.jar \
 && echo "251101c3eeac22d7e7dfcf6796603279e5d1000283eb82d8f093780f7afc6aa9  /opt/freerouting-2.4.1.jar" | sha256sum -c -

# KiCad's default symbol and footprint library tables. Without them, a fresh KiCad config knows no
# stock libraries, and ERC / DRC report every power symbol and footprint as a library issue.
ENV KICAD_CONFIG_HOME=/opt/kicad-config
RUN mkdir -p /opt/kicad-config/10.0 \
 && cp /usr/share/kicad/template/sym-lib-table /usr/share/kicad/template/fp-lib-table /opt/kicad-config/10.0/ \
 && chmod -R a+rwX /opt/kicad-config

ENV KICAD_SHARE=/usr/share/kicad \
    KICAD_CLI=kicad-cli \
    KICAD_PYTHON=python3 \
    JAVA=/opt/jdk/bin/java \
    FREEROUTING_JAR=/opt/freerouting-2.4.1.jar \
    HOME=/tmp
