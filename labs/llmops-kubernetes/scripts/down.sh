#!/usr/bin/env bash
# Delete the lab cluster (only the cluster named "llmops").
kind delete cluster --name llmops
