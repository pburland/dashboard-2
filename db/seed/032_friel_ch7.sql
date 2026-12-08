-- Friel Ch. 7 (Patrick approved Dec 8 2026): the highest-load Ironman block is Friel's Build 2, not his
-- Peak, so it's renamed; the taper weeks follow his peak-week rule (see app/planning/volume.py).
update phases set name = 'Race-specific block (Ironman)', note = 'Highest load before the taper (Friel calls this Build 2: race-specific, no recovery week). One heavy full-body session a week. Calories at maintenance, full fueling.'
 where name = 'Peak (Ironman)' and start_date = '2027-08-23';
update phases set note = 'Taper week 1 (Friel peak week 1): a race-like long ride (~4 h) with a brick, race-pace work every 3-4 days, otherwise easy. About 13 h.' where name = 'Ironman step-down';
update phases set note = 'Taper week 2 (Friel peak week 2): long ride ~2.5 h with race-pace blocks, long run under 75 min, otherwise easy. About 10 h. Last heavy lifting early in the week.' where name = 'Ironman taper';
