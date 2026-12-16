# Stage 1: Base build stage
ARG PYTHON_VERSION=3.15.2
FROM --platform=$BUILDPLATFORM ghcr.io/astral-sh/uv:0.13.12 AS native-uv
FROM --platform=$BUILDPLATFORM python:$PYTHON_VERSION-slim-bookworm AS builder

WORKDIR /app
COPY --from=native-uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock README.md ./

# Run uv natively even when Kamal builds amd64 on ARM. Never compile host
# extensions into the target venv. Both stages use the same Python path.
ARG TARGETARCH
RUN case "$TARGETARCH" in \
        amd64) target=x86_64-unknown-linux-gnu ;; \
        arm64) target=aarch64-unknown-linux-gnu ;; \
        *) echo "Unsupported architecture: $TARGETARCH" && exit 1 ;; \
    esac && \
    uv sync --frozen --extra prod --no-cache --no-install-project --no-build \
        --python-platform "$target"

# Download the target binary using the build host's Python.
ARG SUPERCRONIC_VERSION=v0.2.49
RUN case "$TARGETARCH" in \
    amd64) SUPERCRONIC_SHA1SUM=e63c11a9726b775a6a11801e81af4f3fb926aa68 ;; \
    arm64) SUPERCRONIC_SHA1SUM=0b6c5bb743e0b0dafed1132198c81807927ac413 ;; \
    *) echo "Unsupported architecture: $TARGETARCH" && exit 1 ;; \
    esac && \
    python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], '/usr/local/bin/supercronic')" \
    "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${TARGETARCH}" && \
    echo "${SUPERCRONIC_SHA1SUM}  /usr/local/bin/supercronic" | sha1sum -c - && \
    chmod +x /usr/local/bin/supercronic


# Stage 2: Production stage
FROM python:$PYTHON_VERSION-slim-bookworm

# Copy the Python dependencies from the builder stage
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /usr/local/bin/supercronic /usr/local/bin/supercronic

# Copy uv binary
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv

# Make the virtual environment the default Python environment
ENV PATH="/app/.venv/bin:$PATH"

# Install locale dependencies
# Also system deps for WeasyPrint (Cairo, Pango, GDK-Pixbuf, GObject, etc.)
RUN export DEBIAN_FRONTEND=noninteractive && \
    apt-get update && \
    apt-get clean && \
    # apt-get upgrade -y && \
    apt-get install -y --no-install-recommends --no-install-suggests \
    gettext \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    gir1.2-pango-1.0 \
    gir1.2-gdkpixbuf-2.0 \
    fonts-liberation \
    fonts-dejavu \
    locales && \
    apt-get autoremove -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# SQLite needs both locales. A successful locale-gen under emulation
# does not guarantee that the resulting locale archive is usable.
RUN localedef --no-archive -i cs_CZ -f UTF-8 cs_CZ.utf8 && \
    localedef --no-archive -i en_US -f UTF-8 en_US.utf8 && \
    python -c "import locale; locale.setlocale(locale.LC_COLLATE, 'cs_CZ.utf8'); locale.setlocale(locale.LC_COLLATE, 'en_US.utf8')"

ENV LANG=cs_CZ.UTF-8
ENV LC_ALL=cs_CZ.UTF-8
ENV LANGUAGE=en_US.UTF-8

# Set environment variables
ENV WEB_CONCURRENCY=3
ENV PYTHONHASHSEED=random
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1 

# Set Django environment variables
ENV DJANGO_ALLOWED_HOSTS=kicoma.eu
ENV DJANGO_SETTINGS_MODULE=config.settings.production
ENV DJANGO_DEBUG=False
ENV DATABASE_URL=sqlite:////storage/kicoma.sqlite3

# Set the working directory
WORKDIR /app

# Copy the application code
COPY . .

# Create /storage folder
RUN mkdir -p /storage && chmod 777 /storage

# Generate and compile messages at build time
# RUN python ./manage.py makemessages -l cs --ignore=.venv
# RUN python ./manage.py makemessages -l en --ignore=.venv
# RUN python manage.py compilemessages --ignore=.venv

# Collect static files at build time
RUN SENTRY_DSN="" DJANGO_SECRET_KEY=dummy-build-key-not-used-in-production \
    DJANGO_ADMIN_URL=admin/ RESEND_API_KEY=dummy-build-key-not-used-in-production \
    python manage.py collectstatic --noinput

# Expose the application port
EXPOSE 8000 

# Simple entrypoint that just runs migrations and starts the server
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

CMD ["/entrypoint.sh"]
