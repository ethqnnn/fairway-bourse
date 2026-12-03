-- Fairway Bourse: security hardening. Safe to run more than once.
-- Paste into Supabase: SQL Editor, New query, Run.
--
-- What it does:
--   1. The public key can only ADD rows to the four form tables. It can't read, change or delete
--      anything, and gets no access to any table created later unless you grant it.
--   2. Every field has a size limit, so nobody can fill the database with huge rows.
--   3. A visitor can't mark their own report or broker claim as "verified".
--   4. A flood brake: each form accepts at most 40 rows in 10 minutes and 500 a day, and the
--      same email at most 5 times a day. Past that, the form says it didn't go through.
--   5. Fixes the contact form for the Malay, Indonesian, Thai, Vietnamese and Tagalog pages,
--      which the old language check rejected.

begin;

-- 1. Permissions: nothing for the public roles except INSERT on the four forms
revoke all on all tables in schema public from anon, authenticated;
revoke all on all functions in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;
alter default privileges in schema public revoke all on functions from anon, authenticated;
alter default privileges in schema public revoke all on sequences from anon, authenticated;
grant usage on schema public to anon;
grant insert on owner_signups, sale_reports, broker_claims, contact_messages to anon;
grant usage on all sequences in schema public to anon;

alter table owner_signups    enable row level security;
alter table sale_reports     enable row level security;
alter table broker_claims    enable row level security;
alter table contact_messages enable row level security;
alter table memberships      enable row level security;

drop policy if exists "public can insert" on owner_signups;
drop policy if exists "public can insert" on sale_reports;
drop policy if exists "public can insert" on broker_claims;
drop policy if exists "public can insert" on contact_messages;
create policy "public can insert" on owner_signups    for insert to anon with check (true);
create policy "public can insert" on sale_reports     for insert to anon with check (verified = false);
create policy "public can insert" on broker_claims    for insert to anon with check (verified = false);
create policy "public can insert" on contact_messages for insert to anon with check (handled = false);

-- 2. Size limits (NOT VALID: checks new rows only, so older rows can't block this script)
alter table owner_signups drop constraint if exists fb_sizes;
alter table owner_signups add constraint fb_sizes check (
  char_length(email) <= 200 and char_length(class_uid) <= 80 and coalesce(char_length(page), 0) <= 200
) not valid;

alter table sale_reports drop constraint if exists fb_sizes;
alter table sale_reports add constraint fb_sizes check (
  char_length(club_id) <= 60 and char_length(class_uid) <= 80 and sold_month ~ '^\d{4}-\d{2}$'
  and coalesce(char_length(email), 0) <= 200 and coalesce(char_length(page), 0) <= 200
) not valid;

alter table broker_claims drop constraint if exists fb_sizes;
alter table broker_claims add constraint fb_sizes check (
  char_length(name) between 1 and 120 and char_length(firm) between 1 and 160 and char_length(email) <= 200
  and position('@' in email) > 1 and coalesce(char_length(phone), 0) <= 40
  and coalesce(cardinality(clubs), 0) <= 60 and coalesce(char_length(array_to_string(clubs, ',')), 0) <= 2000
  and coalesce(char_length(page), 0) <= 200
) not valid;

alter table contact_messages drop constraint if exists fb_sizes;
alter table contact_messages add constraint fb_sizes check (coalesce(char_length(page), 0) <= 200) not valid;

-- 5. All nine site languages
alter table contact_messages drop constraint if exists contact_messages_lang_check;
alter table contact_messages add constraint contact_messages_lang_check
  check (lang is null or lang in ('en','zh','ja','ko','ms','id','th','vi','fil'));

-- 4. Flood brake
create index if not exists owner_signups_created_idx    on owner_signups (created_at);
create index if not exists sale_reports_created_idx     on sale_reports (created_at);
create index if not exists broker_claims_created_idx    on broker_claims (created_at);
create index if not exists contact_messages_created_idx on contact_messages (created_at);

create or replace function public.fb_flood_brake() returns trigger
language plpgsql security definer set search_path = public, pg_temp as $$
declare
  recent int; today int; same int; mail text := lower(coalesce(to_jsonb(new) ->> 'email', ''));
begin
  execute format('select count(*) from %I where created_at > now() - interval ''10 minutes''', tg_table_name) into recent;
  if recent >= 40 then raise exception 'too many submissions, try again later' using errcode = '54000'; end if;
  execute format('select count(*) from %I where created_at > now() - interval ''1 day''', tg_table_name) into today;
  if today >= 500 then raise exception 'too many submissions today' using errcode = '54000'; end if;
  if mail <> '' then
    execute format('select count(*) from %I where created_at > now() - interval ''1 day'' and lower(email) = $1', tg_table_name)
      into same using mail;
    if same >= 5 then raise exception 'too many submissions from this email today' using errcode = '54000'; end if;
  end if;
  new.created_at := now();
  return new;
end $$;
revoke all on function public.fb_flood_brake() from public, anon, authenticated;

drop trigger if exists fb_flood_brake on owner_signups;
drop trigger if exists fb_flood_brake on sale_reports;
drop trigger if exists fb_flood_brake on broker_claims;
drop trigger if exists fb_flood_brake on contact_messages;
create trigger fb_flood_brake before insert on owner_signups    for each row execute function public.fb_flood_brake();
create trigger fb_flood_brake before insert on sale_reports     for each row execute function public.fb_flood_brake();
create trigger fb_flood_brake before insert on broker_claims    for each row execute function public.fb_flood_brake();
create trigger fb_flood_brake before insert on contact_messages for each row execute function public.fb_flood_brake();

commit;

-- Check: this should list only INSERT for anon, on the four form tables.
select table_name, grantee, privilege_type from information_schema.role_table_grants
where table_schema = 'public' and grantee in ('anon', 'authenticated') order by 1, 2, 3;
