#!/bin/sh

set -eu

if [ -z "${GEMINI_API_KEY:-}" ]; then
    echo "ERROR: GEMINI_API_KEY is not configured" >&2
    exit 1
fi

echo "Initializing K8sGPT AI backend..."

umask 077

mkdir -p "$HOME/.config/k8sgpt"

if [ ! -s "$HOME/.config/k8sgpt/k8sgpt.yaml" ]; then
    k8sgpt auth add \
        --backend google \
        --model gemini-3.5-flash-lite \
        --password "$GEMINI_API_KEY" \
        --temperature 0.1 \
        --maxtokens 1024
fi

k8sgpt auth default --provider google

echo "K8sGPT initialization completed"

exec "$@"
