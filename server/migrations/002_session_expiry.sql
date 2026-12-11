ALTER TABLE users
ADD COLUMN expires_at timestamptz NOT NULL DEFAULT now() + interval '180 days';
