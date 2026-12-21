#!/bin/sh
# Entrypoint for the inference API container.
#
# The AES key is mounted read-only and, through Colima/virtiofs, appears inside the container as
# root-owned with mode 0600. So the container starts as root just long enough to copy the key into
# a private tmpfs owned by the unprivileged service user, then drops privileges with setpriv
# before Python starts. Nothing in the running service has root. This is the container-side
# version of the book's "ml-ops" group: the key is readable only by the api user in that group.
set -eu

SERVICE_USER=api
SERVICE_GROUP=ml-ops
PRIVATE_DIR=/run/ml-ops

if [ "$(id -u)" = "0" ]; then
    KEY_SRC="${MODEL_KEY_PATH:-/keys/service.key}"
    if [ -f "$KEY_SRC" ]; then
        install -d -m 0750 -o "$SERVICE_USER" -g "$SERVICE_GROUP" "$PRIVATE_DIR"
        install -m 0400 -o "$SERVICE_USER" -g "$SERVICE_GROUP" "$KEY_SRC" "$PRIVATE_DIR/service.key"
        export MODEL_KEY_PATH="$PRIVATE_DIR/service.key"
    fi
    exec setpriv --reuid="$SERVICE_USER" --regid="$SERVICE_GROUP" --init-groups --no-new-privs "$@"
fi

exec "$@"
