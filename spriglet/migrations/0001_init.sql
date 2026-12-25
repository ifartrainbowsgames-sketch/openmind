-- Spriglet authoritative store. src/migrate.ts creates the schema itself.
revoke all on schema spriglet from public;

-- Allele IDs are never renamed or reused, so they need no version. A new allele is
-- a new migration. test/schema.test.ts fails if this drifts from contracts/genetics.
create table spriglet.alleles (
  gene   text not null,
  allele text not null,
  primary key (gene, allele)
);
insert into spriglet.alleles (gene, allele) values
  ('BC', 'BC01'),
  ('BC', 'BC02'),
  ('BC', 'BC03'),
  ('BC', 'BC04'),
  ('PT', 'PT01'),
  ('PT', 'PT02'),
  ('PT', 'PT03'),
  ('PT', 'PT04'),
  ('ES', 'ES01'),
  ('ES', 'ES02'),
  ('ES', 'ES03'),
  ('EC', 'EC01'),
  ('EC', 'EC02'),
  ('EC', 'EC03'),
  ('EC', 'EC04'),
  ('CR', 'CR01'),
  ('CR', 'CR02'),
  ('CR', 'CR03'),
  ('TL', 'TL01'),
  ('TL', 'TL02'),
  ('TL', 'TL03');

-- Founders exist only as members of a batch listed here. Adding a batch takes a
-- Producer decision and a new migration; no API can do it (D-009).
create table spriglet.founder_batches (
  id          text primary key,
  size        integer not null check (size > 0),
  approval    text not null unique check (approval ~ '^D-[0-9]{3,}$'), -- its own decision-log entry
  -- Set once, when the batch is minted.
  seed        text, -- repeats the deal: founders.dealFounders(seed)
  owner_id    uuid,
  released_at timestamptz,
  check (num_nulls(seed, owner_id, released_at) in (0, 3))
);
insert into spriglet.founder_batches (id, size, approval) values ('launch', 600, 'D-009');

create table spriglet.animals (
  id                 uuid primary key,
  -- The public name is "Spriglet #<serial>". Rolled-back inserts leave gaps.
  serial             integer generated always as identity unique,
  origin             text not null check (origin in ('founder', 'bred')),
  founder_batch      text references spriglet.founder_batches (id),
  founder_number     integer, -- 1 to the batch size
  parent_a_id        uuid references spriglet.animals (id),
  parent_b_id        uuid references spriglet.animals (id),
  generation         integer not null check (generation >= 0),
  born_at            timestamptz not null,
  owner_id           uuid not null,
  status             text not null check (status in ('pending_delivery', 'active', 'quarantined')),
  -- Bumped on every (re)delivery, which invalidates every key issued before it.
  key_version        integer not null default 0 check (key_version >= 0),
  -- Fencing token. Exactly one in-world object may hold the current epoch.
  epoch              integer not null default 0 check (epoch >= 0),
  -- Anything holding an epoch below this was revoked by an operator or redelivery.
  floor_epoch        integer not null default 0 check (floor_epoch >= 0),
  breeds_used        integer not null default 0 check (breeds_used >= 0),
  matures_at         timestamptz not null,
  cooldown_until     timestamptz not null,
  unique (founder_batch, founder_number),
  check (floor_epoch <= epoch),
  check (
    (origin = 'founder' and founder_batch is not null and founder_number is not null
      and parent_a_id is null and parent_b_id is null and generation = 0)
    or
    (origin = 'bred' and founder_batch is null and founder_number is null
      and parent_a_id is not null and parent_b_id is not null
      and parent_a_id <> parent_b_id and generation > 0)
  )
);

create table spriglet.animal_genes (
  animal_id uuid not null references spriglet.animals (id),
  gene      text not null,
  allele_a  text not null, -- inherited from parent_a
  allele_b  text not null, -- inherited from parent_b
  primary key (animal_id, gene),
  foreign key (gene, allele_a) references spriglet.alleles (gene, allele),
  foreign key (gene, allele_b) references spriglet.alleles (gene, allele)
);

-- One row per in-world object that has ever spoken for an animal.
create table spriglet.instances (
  animal_id     uuid not null references spriglet.animals (id),
  object_key    uuid not null,
  epoch         integer not null, -- epoch granted to this object
  held_epoch    integer not null, -- last epoch it proved it had stored
  status        text not null check (status in ('active', 'superseded', 'quarantined', 'revoked')),
  owner_id      uuid not null,
  region        text not null,
  first_seen_at timestamptz not null,
  last_seen_at  timestamptz not null,
  last_sent_at  timestamptz, -- newest sent_at it signed, so a late request is recognised
  superseded_at timestamptz,
  primary key (animal_id, object_key)
);
create unique index instances_one_active_per_animal on spriglet.instances (animal_id) where status = 'active';
create unique index instances_one_animal_per_object on spriglet.instances (object_key) where status = 'active';

create table spriglet.breedings (
  id               uuid primary key,
  initiator_id     uuid not null references spriglet.animals (id),
  partner_id       uuid not null references spriglet.animals (id),
  request_id       uuid not null,
  child_id         uuid not null unique references spriglet.animals (id),
  owner_id         uuid not null,
  seed             text not null, -- repeats the draw: genetics.picksFrom(seed)
  ruleset_version  text not null, -- also fixes the registry and dominance versions
  bred_at          timestamptz not null,
  cooldown_until   timestamptz not null,
  unique (initiator_id, request_id),
  check (initiator_id <> partner_id)
);

create table spriglet.bind_tokens (
  token_hash  text primary key, -- sha256 hex; the token itself is never stored
  animal_id   uuid not null references spriglet.animals (id),
  status      text not null check (status in ('open', 'voided', 'redeemed')),
  issued_at   timestamptz not null,
  expires_at  timestamptz not null,
  redeemed_by uuid,
  check ((status = 'redeemed') = (redeemed_by is not null))
);
create unique index bind_tokens_one_open_per_animal on spriglet.bind_tokens (animal_id) where status = 'open';

create table spriglet.quarantine_incidents (
  id          bigint generated always as identity primary key,
  animal_id   uuid not null references spriglet.animals (id),
  opened_at   timestamptz not null,
  reason      text not null,
  evidence    jsonb not null,
  resolved_at timestamptz,
  resolution  text,
  check ((resolved_at is null) = (resolution is null))
);
create unique index quarantine_one_open_per_animal on spriglet.quarantine_incidents (animal_id) where resolved_at is null;

create table spriglet.audit_events (
  id         bigint generated always as identity primary key,
  at         timestamptz not null,
  type       text not null,
  animal_id  uuid not null references spriglet.animals (id),
  actor_type text not null check (actor_type in ('object', 'operator')),
  actor_id   text not null,
  detail     jsonb not null
);
create index audit_events_by_animal on spriglet.audit_events (animal_id, id);

create function spriglet.reject_change() returns trigger
language plpgsql as $$
begin
  raise exception 'spriglet.% is append-only', tg_table_name using errcode = 'restrict_violation';
end $$;

create trigger audit_events_append_only before update or delete on spriglet.audit_events
  for each row execute function spriglet.reject_change();
create trigger audit_events_no_truncate before truncate on spriglet.audit_events
  for each statement execute function spriglet.reject_change();
create trigger breedings_append_only before update or delete on spriglet.breedings
  for each row execute function spriglet.reject_change();
create trigger animal_genes_append_only before update or delete on spriglet.animal_genes
  for each row execute function spriglet.reject_change();
create trigger animals_no_delete before delete on spriglet.animals
  for each row execute function spriglet.reject_change();

create function spriglet.check_founder_supply() returns trigger
language plpgsql as $$
declare
  batch_size integer;
begin
  select size into batch_size from spriglet.founder_batches where id = new.founder_batch and released_at is not null;
  if batch_size is null then
    raise exception 'founder batch % is not released', new.founder_batch using errcode = 'restrict_violation';
  elsif new.founder_number not between 1 and batch_size then
    raise exception 'founder batch % is full', new.founder_batch using errcode = 'restrict_violation';
  end if;
  return new;
end $$;
create trigger animals_founder_supply before insert on spriglet.animals
  for each row when (new.origin = 'founder') execute function spriglet.check_founder_supply();

-- D-009's limits on every batch after the launch. Null means it may be released.
-- "Live data" starts when the first animal is bound to an in-world object. Hours
-- are used because a day's length depends on the session time zone.
create function spriglet.founder_release_blocker(batch_id text, release_at timestamptz) returns text
language sql stable as $$
  select case
    when b.id = 'launch' then null
    when coalesce(release_at < (select min(e.at) from spriglet.audit_events e where e.type = 'bound') + interval '2160 hours', true)
      then 'NEEDS_90_DAYS_OF_LIVE_DATA'
    when (b.size + (select coalesce(sum(r.size), 0) from spriglet.founder_batches r
                    where r.id <> 'launch' and r.released_at > release_at - interval '2160 hours')) * 10
         > (select l.size from spriglet.founder_batches l where l.id = 'launch')
      then 'OVER_10_PERCENT_IN_90_DAYS'
  end
  from spriglet.founder_batches b where b.id = batch_id
$$;

create function spriglet.check_founder_batch() returns trigger
language plpgsql as $$
declare
  blocker text;
begin
  if tg_op = 'INSERT' then
    if new.released_at is not null then
      raise exception 'a founder batch starts unreleased' using errcode = 'restrict_violation';
    end if;
    return new;
  end if;
  if old.released_at is not null or (new.id, new.size, new.approval) is distinct from (old.id, old.size, old.approval) then
    raise exception 'a founder batch is minted once and never changes' using errcode = 'restrict_violation';
  end if;
  -- Releases take turns, so two batches cannot both fit under the same limit.
  perform 1 from spriglet.founder_batches where id = 'launch' for update;
  blocker := spriglet.founder_release_blocker(new.id, new.released_at);
  if blocker is not null then
    raise exception 'founder batch % may not be released: %', new.id, blocker using errcode = 'restrict_violation';
  end if;
  return new;
end $$;
create trigger founder_batches_released_once before insert or update on spriglet.founder_batches
  for each row execute function spriglet.check_founder_batch();
create trigger founder_batches_no_delete before delete on spriglet.founder_batches
  for each row execute function spriglet.reject_change();

-- A child allele that neither side's parent carries is a release blocker (D-007),
-- so the database refuses it even if the service has a bug.
create function spriglet.check_inheritance() returns trigger
language plpgsql as $$
declare
  child spriglet.animals;
begin
  select * into child from spriglet.animals where id = new.animal_id;
  if child.origin = 'bred' and not (
    exists (select 1 from spriglet.animal_genes g where g.animal_id = child.parent_a_id and g.gene = new.gene
            and new.allele_a in (g.allele_a, g.allele_b))
    and
    exists (select 1 from spriglet.animal_genes g where g.animal_id = child.parent_b_id and g.gene = new.gene
            and new.allele_b in (g.allele_a, g.allele_b))
  ) then
    raise exception 'allele was not contributed by a parent' using errcode = 'restrict_violation';
  end if;
  return new;
end $$;
create trigger animal_genes_inherited before insert on spriglet.animal_genes
  for each row execute function spriglet.check_inheritance();

create function spriglet.reject_lineage_change() returns trigger
language plpgsql as $$
begin
  if (new.id, new.serial, new.origin, new.founder_batch, new.founder_number, new.parent_a_id, new.parent_b_id, new.generation, new.born_at, new.matures_at)
     is distinct from
     (old.id, old.serial, old.origin, old.founder_batch, old.founder_number, old.parent_a_id, old.parent_b_id, old.generation, old.born_at, old.matures_at)
  then
    raise exception 'identity and pedigree are immutable' using errcode = 'restrict_violation';
  end if;
  if new.epoch < old.epoch or new.floor_epoch < old.floor_epoch
     or new.key_version < old.key_version or new.breeds_used < old.breeds_used
  then
    raise exception 'epoch, floor_epoch, key_version and breeds_used never go down' using errcode = 'restrict_violation';
  end if;
  return new;
end $$;

create trigger animals_lineage_immutable before update on spriglet.animals
  for each row execute function spriglet.reject_lineage_change();

-- Defence in depth if this ever shares a database with a REST layer such as
-- PostgREST: no policies means no rows for any role but the owning service.
alter table spriglet.alleles enable row level security;
alter table spriglet.founder_batches enable row level security;
alter table spriglet.animals enable row level security;
alter table spriglet.animal_genes enable row level security;
alter table spriglet.instances enable row level security;
alter table spriglet.breedings enable row level security;
alter table spriglet.bind_tokens enable row level security;
alter table spriglet.quarantine_incidents enable row level security;
alter table spriglet.audit_events enable row level security;
