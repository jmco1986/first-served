-- Multis: each leg is {k: match key, a: [player, player], p: player backed or null, s: selection, o: leg price or null}
alter table public.tips add column if not exists legs jsonb;
alter table public.tips add constraint tips_legs_check check (legs is null or (jsonb_typeof(legs) = 'array' and jsonb_array_length(legs) between 2 and 15 and pg_column_size(legs) < 6000));
alter table public.tips drop constraint tips_price_check, add constraint tips_price_check check (price > 1 and price < 100000);
