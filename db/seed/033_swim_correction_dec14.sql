-- Mon Dec 14 2026 swim (T02, 1,500 yd): Garmin counted 375 yd in 16 min. Patrick (Dec 15): done in full at
-- an average of 1:58 per 100 yd. 1,500 yd = 1,371.6 m; moving 15 x 118 s = 1,770 s; elapsed adds the
-- 7 x 20 s rests in the 8 x 100 (1,910 s), or Garmin's elapsed time if that is longer.
insert into activity_corrections (provider, external_id, distance_m, moving_s, duration_s, note)
select provider, external_id, 1371.6, 1770, greatest(1910, coalesce(duration_s, 0)),
       'T02 done in full: 1,500 yd at 1:58/100 yd (Patrick, Dec 15 2026); Garmin counted 375 yd'
from activities where provider = 'garmin' and sport = 'swim' and local_date = '2026-12-14'
on conflict (provider, external_id) do update set distance_m = excluded.distance_m,
  moving_s = excluded.moving_s, duration_s = excluded.duration_s, note = excluded.note;

update activities a set distance_m = c.distance_m, moving_s = c.moving_s, duration_s = c.duration_s
from activity_corrections c
where c.provider = a.provider and c.external_id = a.external_id and a.local_date = '2026-12-14';
