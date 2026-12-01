-- Contact form messages. Paste into Supabase: SQL Editor, New query, Run.
-- The public form can only add messages; nobody can read them with the public key.
create table if not exists contact_messages (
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

alter table contact_messages enable row level security;
drop policy if exists "public can insert" on contact_messages;
create policy "public can insert" on contact_messages for insert to anon with check (handled = false);
grant insert on contact_messages to anon;
grant usage on all sequences in schema public to anon;
