# Data-only image that carries one model file and its checksum.
# It stands in for "pull a versioned artifact from S3 / a model registry".
FROM public.ecr.aws/docker/library/busybox:1.37
ARG SHA
COPY model.gguf /model/model.gguf
RUN echo "$SHA  /model/model.gguf" > /model/model.sha256
