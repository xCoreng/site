-- ledger.sql: one transfer, all four guarantees (PostgreSQL 19)
CREATE TABLE account (
  id      int PRIMARY KEY,
  balance numeric(18,2) NOT NULL CHECK (balance >= 0)      -- consistency: a declared rule
);
CREATE TABLE transfer (
  idem_key uuid PRIMARY KEY,                               -- one request, one transfer
  debit    int NOT NULL REFERENCES account,
  credit   int NOT NULL REFERENCES account,
  amount   numeric(18,2) NOT NULL CHECK (amount > 0),
  CHECK (debit <> credit)
);
CREATE TABLE entry (                                       -- append-only journal
  idem_key uuid NOT NULL REFERENCES transfer,
  account  int  NOT NULL REFERENCES account,
  amount   numeric(18,2) NOT NULL,                         -- negative = debit (customer accounts)
  PRIMARY KEY (idem_key, account)
);

CREATE FUNCTION post_transfer(k uuid, d int, c int, amt numeric) RETURNS text
LANGUAGE plpgsql AS $$
BEGIN
  IF amt = 'NaN' OR amt <> round(amt, 2) THEN              -- never let a column round money
    RAISE EXCEPTION 'amount % is not valid', amt; END IF;
  INSERT INTO transfer VALUES (k, d, c, amt) ON CONFLICT (idem_key) DO NOTHING;
  IF NOT FOUND THEN                                        -- a retry: no new money
    PERFORM 1 FROM transfer WHERE idem_key = k AND debit = d AND credit = c AND amount = amt;
    IF NOT FOUND THEN RAISE EXCEPTION 'key % reused with different data', k; END IF;
    RETURN 'already posted';
  END IF;
  PERFORM 1 FROM account WHERE id IN (d, c) ORDER BY id FOR NO KEY UPDATE;  -- fixed order
  UPDATE account SET balance = balance - amt WHERE id = d;
  UPDATE account SET balance = balance + amt WHERE id = c;
  INSERT INTO entry VALUES (k, d, -amt), (k, c, amt);
  RETURN 'posted';
END $$;
