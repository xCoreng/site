#!/usr/bin/env bash
# Offline schema validation of the manifests (EKS reference and local lab).
# Needs kubeconform; downloads schemas from GitHub on first use.
set -euo pipefail
cd "$(dirname "$0")/.."
# InferencePool is not in the CRD catalog: build its schema from the upstream CRD (v1.6.2).
tmp=$(mktemp -d)
curl -sSfL -o "$tmp/crd.yaml" https://raw.githubusercontent.com/kubernetes-sigs/gateway-api-inference-extension/v1.6.2/config/crd/bases/inference.networking.k8s.io_inferencepools.yaml
python3 - "$tmp" <<'PY'
import json, sys, yaml   # PyYAML
crd = yaml.safe_load(open(sys.argv[1] + "/crd.yaml"))
schema = next(v for v in crd["spec"]["versions"] if v["name"] == "v1")["schema"]["openAPIV3Schema"]
def strict(node):
    if isinstance(node, dict):
        if "properties" in node:
            node.setdefault("additionalProperties", False)
        for child in node.values():
            strict(child)
strict(schema)
schema["properties"]["metadata"] = {"type": "object"}
json.dump(schema, open(sys.argv[1] + "/inferencepool_v1.json", "w"))
PY
kubeconform -strict -summary -output text -verbose -kubernetes-version 1.37.0 \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -schema-location "$tmp/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json" \
  eks/*.yaml manifests/*.yaml
