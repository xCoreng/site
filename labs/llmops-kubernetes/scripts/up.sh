#!/usr/bin/env bash
# Create the cluster and install everything. Run from anywhere.
# Needs: docker, kind, kubectl, helm, curl, openssl, sha256sum (versions in versions.env).
set -euo pipefail
LAB=$(cd "$(dirname "$0")/.." && pwd)
source "$LAB/versions.env"
MODELS=${MODELS:-$HOME/.cache/llmops-lab/models}
mkdir -p "$MODELS"

# 1. Model files, pinned to one revision of the Hugging Face repository.
for q in q4 q8; do
  f=qwen2.5-0.5b-instruct-$([ $q = q4 ] && echo q4_k_m || echo q8_0).gguf
  [ -f "$MODELS/qwen-$q.gguf" ] || curl -sSfL -o "$MODELS/qwen-$q.gguf" \
    "https://huggingface.co/$MODEL_REPO/resolve/$MODEL_REVISION/$f"
  d=$(mktemp -d)
  ln "$MODELS/qwen-$q.gguf" "$d/model.gguf" 2>/dev/null || cp "$MODELS/qwen-$q.gguf" "$d/model.gguf"
  docker build -q --build-arg SHA="$(sha256sum "$d/model.gguf" | cut -c1-64)" \
    -t llm-model:qwen2.5-0.5b-$q -f "$LAB/model/Dockerfile" "$d" >/dev/null
  rm -rf "$d"
done

# 2. Cluster.
kind get clusters | grep -qx llmops || kind create cluster --config "$LAB/kind/cluster.yaml" --image "$NODE_IMAGE"
kubectl config use-context kind-llmops

# 3. Images: pulled by the host and loaded into the nodes (no pulls from inside kind).
docker pull -q --platform linux/amd64 "$LLAMA_IMAGE" && docker tag "$LLAMA_IMAGE" ghcr.io/ggml-org/llama.cpp:server
IMAGES=(registry.k8s.io/metrics-server/metrics-server:v0.9.0
  ghcr.io/kedacore/keda:2.21.2 ghcr.io/kedacore/keda-metrics-apiserver:2.21.2
  ghcr.io/kedacore/keda-admission-webhooks:2.21.2 envoyproxy/gateway:v1.10.1 envoyproxy/envoy:distroless-v1.40.2
  quay.io/argoproj/argocd:v3.6.7 ecr-public.aws.com/docker/library/redis:8.6.4-alpine "$PROMETHEUS_IMAGE")
for i in "${IMAGES[@]}"; do docker pull -q --platform linux/amd64 "$i" >/dev/null; done
tar=$(mktemp)
for i in "${IMAGES[@]}" ghcr.io/ggml-org/llama.cpp:server llm-model:qwen2.5-0.5b-q4 llm-model:qwen2.5-0.5b-q8; do
  docker save --platform linux/amd64 "$i" -o "$tar"
  kind load image-archive "$tar" --name llmops >/dev/null
done
rm -f "$tar"

# 4. Add-ons.
helm repo add kedacore https://kedacore.github.io/charts >/dev/null
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ >/dev/null
helm repo update >/dev/null
helm upgrade -i metrics-server metrics-server/metrics-server --version "$METRICS_SERVER_CHART" -n kube-system \
  --set 'args={--kubelet-insecure-tls}' --set metrics.enabled=false   # kind kubelets use self-signed certificates
helm upgrade -i keda kedacore/keda --version "$KEDA_CHART" -n keda --create-namespace \
  --set image.pullPolicy=IfNotPresent
helm upgrade -i eg oci://docker.io/envoyproxy/gateway-helm --version "$ENVOY_GATEWAY_CHART" -n envoy-gateway-system --create-namespace
kubectl -n envoy-gateway-system rollout status deploy/envoy-gateway --timeout=180s

helm repo add argo https://argoproj.github.io/argo-helm >/dev/null
helm upgrade -i argocd argo/argo-cd --version "$ARGOCD_CHART" -n argocd --create-namespace -f "$LAB/gitops/values.yaml"

# 5. Application. The API key is random and exists only in the cluster.
kubectl apply -f "$LAB/manifests/00-namespace.yaml"
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
KEY=$(kubectl -n llm get secret llm-api -o jsonpath='{.data.api-key}' 2>/dev/null | base64 -d || true)
KEY=${KEY:-$(openssl rand -hex 24)}
for ns in llm monitoring; do
  kubectl -n $ns create secret generic llm-api --from-literal=api-key="$KEY" --dry-run=client -o yaml | kubectl apply -f -
done
for f in 10-config 20-deployment 21-deployment-canary 30-service 40-gateway 70-prometheus; do
  kubectl apply -f "$LAB/manifests/$f.yaml"
done
kubectl -n llm rollout status deploy/llm --timeout=300s
kubectl -n monitoring rollout status deploy/prometheus --timeout=180s
echo "Gateway: http://127.0.0.1:30080  (key: kubectl -n llm get secret llm-api -o jsonpath='{.data.api-key}' | base64 -d)"
