-- Normalized power per lap (Dec 20 2026): a 20-minute bike test whose NP is far above its average
-- power had dropouts (Dec 16: NP 136 W vs 101 W). Used when the FIT file can't be read.
alter table laps add column if not exists norm_power_w real;
