#!/usr/bin/env bash
# Create the world's Kubernetes cluster from $WARREN_WORLD/kind: kind.yaml, then its up.sh for the rest
# (CNI, add-ons, apps). Recreating is also the reset.
set -eu
kind delete cluster --name warren-k8s 2>/dev/null || true
kind create cluster --name warren-k8s --config "$WARREN_WORLD/kind/kind.yaml"
cd "$WARREN_WORLD/kind" && ./up.sh
