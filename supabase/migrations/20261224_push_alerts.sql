-- Phone alerts for followers of JC and Hau's tips
create extension if not exists pg_net;
create extension if not exists pg_cron;

create table public.push_subs (
  endpoint text primary key check (length(endpoint) < 1000 and endpoint ~ '^https://([a-z0-9-]+\.)*(googleapis\.com|push\.apple\.com|push\.services\.mozilla\.com|notify\.windows\.com)/'),
  p256dh text not null check (length(p256dh) between 80 and 100),
  auth text not null check (length(auth) between 16 and 40),
  topics text[] not null default '{tips}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table public.push_config (
  id int primary key default 1 check (id = 1),
  secret text not null default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''),
  vapid_public text, vapid_private text,
  tips_at timestamptz not null default now()
);
create table public.push_log (id bigint generated always as identity primary key, at timestamptz not null default now(), topic text, title text, sent int, fails jsonb, removed int);
insert into public.push_config default values;

-- nobody using the app can read or write these directly
alter table public.push_subs enable row level security;
alter table public.push_config enable row level security;
alter table public.push_log enable row level security;
revoke all on public.push_subs, public.push_config, public.push_log from anon, authenticated;
grant all on public.push_subs, public.push_config, public.push_log to service_role;

create function public.push_save(p_endpoint text, p_p256dh text, p_auth text) returns void language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.push_subs) >= 2000 and not exists (select 1 from public.push_subs where endpoint = p_endpoint) then raise exception 'full'; end if;
  insert into public.push_subs (endpoint, p256dh, auth) values (p_endpoint, p_p256dh, p_auth)
  on conflict (endpoint) do update set p256dh = excluded.p256dh, auth = excluded.auth, updated_at = now();
end $$;
create function public.push_drop(p_endpoint text) returns void language sql security definer set search_path = '' as $$ delete from public.push_subs where endpoint = p_endpoint $$;

create function public.push_send(p_topic text, p_title text, p_body text, p_url text default './') returns bigint language sql security definer set search_path = '' as $$
  select net.http_post(
    url := 'https://lbyhyuyuczfxgburvfre.supabase.co/functions/v1/push',
    body := jsonb_build_object('topic', p_topic, 'title', p_title, 'body', p_body, 'url', p_url),
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', c.secret),
    timeout_milliseconds := 30000)
  from public.push_config c where c.id = 1 $$;

-- One alert per batch: waits until nothing new has been posted for 3 minutes (10 at most)
create function public.push_tick() returns void language plpgsql security definer set search_path = '' as $$
declare w timestamptz; lo timestamptz; hi timestamptz; n int; who text; L text[]; one record;
begin
  select tips_at into w from public.push_config where id = 1 for update skip locked;
  if w is null then return; end if;
  select min(created_at), max(created_at) into lo, hi from public.tips where created_at > w;
  if hi is null or (hi > now() - interval '3 minutes' and lo > now() - interval '10 minutes') then return; end if;
  select count(*), array_agg(s order by t) into n, L from (select min(selection) s, min(created_at) t from public.tips where created_at > w and created_at <= hi group by day, lower(trim(selection))) q;
  select string_agg(case k when 'jc' then 'JC' else 'Hau' end, ' & ' order by k desc) into who from (select distinct author_key k from public.tips where created_at > w and created_at <= hi) a;
  update public.push_config set tips_at = hi where id = 1;
  if n = 1 then
    select * into one from public.tips where created_at > w and created_at <= hi order by created_at limit 1;
    perform public.push_send('tips', case when who like '%&%' then who || ': ' else who || '''s tip: ' end || one.selection,
      '$' || to_char(one.price, 'FM9990.00') || ' at ' || one.bookmaker || ', ' || trim(trailing '.' from to_char(one.units, 'FM990.9')) || case when one.units = 1 then ' unit' else ' units' end, './?go=tips');
  else
    perform public.push_send('tips', n || ' new tips from ' || who, array_to_string(L[1:3], ', ') || case when n > 3 then ' +' || (n - 3) || ' more' else '' end, './?go=tips');
  end if;
end $$;

revoke all on function public.push_send(text, text, text, text), public.push_tick() from public, anon, authenticated;
revoke all on function public.push_save(text, text, text), public.push_drop(text) from public;
grant execute on function public.push_save(text, text, text), public.push_drop(text) to anon, authenticated;

select cron.schedule('push-tick', '* * * * *', 'select public.push_tick()');
select cron.schedule('push-tidy', '17 3 * * *', 'delete from cron.job_run_details where end_time < now() - interval ''2 days''');
