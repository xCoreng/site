# EKS reference manifests: NOT EXECUTED

Nothing in this folder ran on AWS. There was no AWS account and no GPU. The files
were only checked offline against JSON schemas (`validate.sh`, result in
`../results/eks-schema-validation.txt`). A schema check proves that field names and
types are accepted. It does not prove that a cluster, an image, an IAM role or a
model works, and it does not evaluate CEL rules or admission webhooks.

Replace every `REPLACE_ME` value before use.

| File | Content | Needs |
| --- | --- | --- |
| `10-karpenter-gpu.yaml` | GPU NodePool and EC2NodeClass (self-managed Karpenter) | Karpenter 1.x |
| `11-auto-mode-gpu.yaml` | The same pool for EKS Auto Mode (use 10 or 11, not both), plus the ConfigMap that switches network policy enforcement on | EKS Auto Mode |
| `20-vllm.yaml` | vLLM Deployment, Service, ServiceAccount, PDB | NVIDIA device plugin, EKS Pod Identity |
| `30-keda.yaml` | Scale on waiting and running requests, from Amazon Managed Prometheus | KEDA 2.x |
| `40-inference-gateway.yaml` | Gateway, HTTPRoute with canary weights, InferencePool | Gateway API Inference Extension and an endpoint picker (llm-d router) |
| `50-security.yaml` | Default-deny NetworkPolicy with allow rules for vLLM, the endpoint picker and a gateway proxy; ExternalSecret | VPC CNI network policy, External Secrets Operator |
| `60-dra-alternative.yaml` | One GPU requested through Dynamic Resource Allocation | Kubernetes 1.34+ and the NVIDIA DRA driver |

## Known gaps in the network policies (never enforced in a test)

- Network policy must be switched on: `11-auto-mode-gpu.yaml` carries the ConfigMap
  for Auto Mode; on other clusters enable it in the VPC CNI add-on.
- The S3 egress range in `50-security.yaml` is a documentation placeholder. With an S3
  gateway endpoint, list the CIDRs of the S3 managed prefix list of your Region.
- The endpoint picker labels, ports and API server range are assumptions. A gateway
  proxy also needs egress to its control plane, which is not listed.
- The DNS rule carries a placeholder address for Auto Mode node DNS; replace it.
