#!/usr/bin/env bash
# Run the nginx reverse proxy without root, on 8080 (HTTP redirect) and 8443 (HTTPS).
# Usage: nginx/run-local.sh start | stop | test
set -euo pipefail
cd "$(dirname "$0")"
sed -e 's/listen 80;/listen 8080;/' \
    -e 's/listen 443 ssl;/listen 8443 ssl;/' \
    -e 's#return 301 https://$host$request_uri;#return 301 https://$host:8443$request_uri;#' \
    inference_service.conf > inference_service.local.conf
case "${1:-start}" in
  start) nginx -c "$PWD/inference_service.local.conf" -p "$PWD" && echo "nginx listening on http://localhost:8080 and https://localhost:8443" ;;
  stop)  nginx -c "$PWD/inference_service.local.conf" -p "$PWD" -s stop && echo "nginx stopped" ;;
  test)  nginx -t -c "$PWD/inference_service.local.conf" -p "$PWD" ;;
  *) echo "usage: $0 start|stop|test"; exit 1 ;;
esac
