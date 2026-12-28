-- name: moving_averages
-- 14 and 34 sample simple moving averages of the Anscombe transformed counts,
-- and the samples where the fast average crosses the slow one.
CREATE OR REPLACE VIEW lab.crossovers AS
SELECT channel, t, y, ma14, ma34, ma14 - ma34 AS spread,
       (ma14 > ma34) != (lagInFrame(ma14 > ma34, 1, ma14 > ma34)
                         OVER (PARTITION BY channel ORDER BY t
                               ROWS BETWEEN 1 PRECEDING AND CURRENT ROW)) AS crossed
FROM
(
    SELECT channel, t, y,
           avg(2 * sqrt(y + 0.375)) OVER w14 AS ma14,
           avg(2 * sqrt(y + 0.375)) OVER w34 AS ma34
    FROM lab.counts
    WINDOW w14 AS (PARTITION BY channel ORDER BY t ROWS BETWEEN 13 PRECEDING AND CURRENT ROW),
           w34 AS (PARTITION BY channel ORDER BY t ROWS BETWEEN 33 PRECEDING AND CURRENT ROW)
);

-- name: proper_scores
SELECT question, model,
       round(avg(-log(probs[truth + 1] + 1e-12)), 4) AS log_loss,
       round(avg(arraySum(arrayMap((p, i) -> pow(p - (i = truth + 1), 2),
                                   probs, arrayEnumerate(probs)))), 4) AS brier,
       round(avg(arrayMax(probs) = probs[truth + 1]), 4) AS accuracy,
       count() AS n
FROM lab.predictions
GROUP BY question, model
ORDER BY question, log_loss;

-- name: reliability
SELECT question, model, least(floor(arrayMax(probs) * 10), 9) AS bin,
       round(avg(arrayMax(probs)), 4) AS confidence,
       round(avg(arrayMax(probs) = probs[truth + 1]), 4) AS accuracy,
       count() AS n
FROM lab.predictions
GROUP BY question, model, bin
ORDER BY question, model, bin;
