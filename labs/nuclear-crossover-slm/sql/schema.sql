CREATE DATABASE IF NOT EXISTS lab;

CREATE TABLE IF NOT EXISTS lab.counts
(
    channel UInt32,
    t       UInt32,
    y       UInt32
)
ENGINE = MergeTree
ORDER BY (channel, t);

CREATE TABLE IF NOT EXISTS lab.predictions
(
    channel  UInt32,
    model    LowCardinality(String),
    question LowCardinality(String),
    truth    UInt8,
    probs    Array(Float64)
)
ENGINE = MergeTree
ORDER BY (question, model, channel);
