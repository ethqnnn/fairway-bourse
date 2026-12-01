-- Fairway Bourse database (Supabase / Postgres)
-- Public forms can only INSERT. Nobody can read these tables with the public key.

-- Owners who track their membership (your future sellers)
create table owner_signups (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  email text not null check (position('@' in email) > 1),
  class_uid text not null,
  intent text check (intent in ('tracking','12m','3m')),
  page text
);

-- Sale prices reported by buyers, sellers and brokers (your moat)
create table sale_reports (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  club_id text not null,
  class_uid text not null,
  price numeric not null check (price between 100 and 10000000),
  includes_transfer_fee text check (includes_transfer_fee in ('true','false','unknown')),
  sold_month text not null,
  role text check (role in ('seller','buyer','broker')),
  email text,
  verified boolean not null default false,
  page text
);

-- Broker profile claims
create table broker_claims (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  name text not null, firm text not null, email text not null, phone text,
  clubs text[], verified boolean not null default false, page text
);

-- Contact form messages (also in 002_contact_messages.sql for existing databases)
create table contact_messages (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  topic text not null check (topic in ('general','buying','selling','correction','broker','club','data','press','partnership')),
  name text not null check (char_length(name) between 1 and 120),
  email text not null check (position('@' in email) > 1 and char_length(email) <= 200),
  phone text check (char_length(phone) <= 40),
  message text not null check (char_length(message) between 10 and 4000),
  lang text check (lang in ('en','zh','ja','ko')),
  page text,
  handled boolean not null default false
);

-- The register, ready for digital titles. One row per individual membership an owner registers.
-- membership_no_hash stores a hash of the club's membership number, never the number itself.
create table memberships (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  class_uid text not null,
  membership_no_hash text unique,
  owner_email text,
  verified_by_club boolean not null default false,
  token_chain text,          -- e.g. 'base' once titles are minted
  token_contract text,
  token_id text
);

alter table owner_signups enable row level security;
alter table sale_reports  enable row level security;
alter table broker_claims enable row level security;
alter table memberships   enable row level security;
alter table contact_messages enable row level security;

create policy "public can insert" on owner_signups for insert to anon with check (true);
create policy "public can insert" on sale_reports  for insert to anon with check (true);
create policy "public can insert" on broker_claims for insert to anon with check (true);
create policy "public can insert" on contact_messages for insert to anon with check (handled = false);
-- memberships: no public policy. Only you (service role) can write it.

grant usage on schema public to anon;
grant insert on owner_signups, sale_reports, broker_claims, contact_messages to anon;
grant usage on all sequences in schema public to anon;
