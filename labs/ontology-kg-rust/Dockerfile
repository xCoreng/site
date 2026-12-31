FROM rust:1.100.1-slim AS build
WORKDIR /lab
COPY . .
RUN cargo test --release --locked && cargo build --release --locked

FROM debian:trixie-slim
COPY --from=build /lab/target/release/kg-lab /usr/local/bin/kg-lab
ENTRYPOINT ["kg-lab"]
CMD ["all"]
