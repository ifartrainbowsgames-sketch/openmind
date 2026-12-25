/**
 * Applied in order, once each. Never edit an entry that has been deployed: add a new one.
 * The triggers are the last line of defence, for rules that must hold even if the code has a bug.
 */
export const MIGRATIONS: string[] = [
  `
-- Founders exist only as members of a batch listed here. No route can add one.
CREATE TABLE founder_batches (
  id          TEXT PRIMARY KEY,
  size        INTEGER NOT NULL CHECK (size > 0 AND size % 2 = 0),
  approval    TEXT NOT NULL UNIQUE,
  -- Set once, when the batch is minted.
  seed        TEXT,
  owner_id    TEXT,
  released_at INTEGER,
  CHECK ((seed IS NULL) = (released_at IS NULL) AND (owner_id IS NULL) = (released_at IS NULL))
) STRICT;
INSERT INTO founder_batches (id, size, approval) VALUES ('pre-alpha', 20, 'pre-alpha-spec 2026-12-24');

CREATE TABLE animals (
  serial         INTEGER PRIMARY KEY AUTOINCREMENT, -- the public name is "Spriglet #<serial>"
  id             TEXT NOT NULL UNIQUE,
  origin         TEXT NOT NULL CHECK (origin IN ('founder', 'bred', 'starter', 'wild')),
  founder_batch  TEXT REFERENCES founder_batches (id),
  founder_number INTEGER,
  parent_a_id    TEXT REFERENCES animals (id),
  parent_b_id    TEXT REFERENCES animals (id),
  generation     INTEGER NOT NULL,
  sex            TEXT NOT NULL CHECK (sex IN ('m', 'f')),
  genotype       TEXT NOT NULL CHECK (json_valid(genotype)), -- gene to [allele from A, allele from B]
  born_at        INTEGER NOT NULL,
  owner_id       TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('pending_delivery', 'active', 'quarantined', 'released')),
  key_version    INTEGER NOT NULL DEFAULT 0, -- raised on every delivery, which kills older keys
  epoch          INTEGER NOT NULL DEFAULT 0, -- exactly one object may hold the current epoch
  floor_epoch    INTEGER NOT NULL DEFAULT 0, -- anything below was revoked
  breeds_used    INTEGER NOT NULL DEFAULT 0,
  cooldown_until INTEGER NOT NULL,
  trust          INTEGER NOT NULL DEFAULT 0 CHECK (trust >= 0),
  unfed          INTEGER NOT NULL DEFAULT 0, -- hunger units, see rules.ts
  sick           INTEGER NOT NULL DEFAULT 0 CHECK (sick IN (0, 1)),
  fed_day        INTEGER, -- first day a meal helped against this sickness
  care_at        INTEGER,
  wearing        TEXT NOT NULL DEFAULT '',
  boost_until    INTEGER NOT NULL DEFAULT 0, -- of what he wears; the wardrobe has the others
  post_at        INTEGER, -- the post may list him from this time; null when no blank is needed
  release_id     TEXT, -- request_id of the release
  UNIQUE (founder_batch, founder_number),
  CHECK (floor_epoch <= epoch),
  CHECK (breeds_used BETWEEN 0 AND CASE origin WHEN 'wild' THEN 1 ELSE 3 END),
  CHECK ((origin = 'founder') = (founder_batch IS NOT NULL AND founder_number IS NOT NULL)),
  CHECK (CASE origin
    WHEN 'bred' THEN parent_a_id IS NOT NULL AND parent_b_id IS NOT NULL AND parent_a_id <> parent_b_id AND generation > 0
    ELSE parent_a_id IS NULL AND parent_b_id IS NULL AND generation = 0 END)
) STRICT;
CREATE INDEX animals_by_parent_a ON animals (parent_a_id) WHERE parent_a_id IS NOT NULL;
CREATE INDEX animals_by_parent_b ON animals (parent_b_id) WHERE parent_b_id IS NOT NULL;
CREATE INDEX animals_by_owner ON animals (owner_id);
CREATE INDEX animals_for_post ON animals (post_at) WHERE post_at IS NOT NULL;

-- One row per in-world object that has ever spoken for an animal.
CREATE TABLE instances (
  animal_id     TEXT NOT NULL REFERENCES animals (id),
  object_key    TEXT NOT NULL,
  epoch         INTEGER NOT NULL, -- epoch granted to this object
  held_epoch    INTEGER NOT NULL, -- last epoch it proved it had stored
  status        TEXT NOT NULL CHECK (status IN ('active', 'superseded', 'quarantined', 'revoked')),
  owner_id      TEXT NOT NULL,
  region        TEXT NOT NULL,
  first_seen_at INTEGER NOT NULL,
  last_seen_at  INTEGER NOT NULL,
  last_sent_at  INTEGER, -- newest sent_at it signed, so a late request is recognised
  superseded_at INTEGER,
  PRIMARY KEY (animal_id, object_key)
) STRICT, WITHOUT ROWID;
CREATE UNIQUE INDEX instances_one_active_per_animal ON instances (animal_id) WHERE status = 'active';
CREATE UNIQUE INDEX instances_one_animal_per_object ON instances (object_key) WHERE status = 'active';

CREATE TABLE breedings (
  id              TEXT PRIMARY KEY,
  initiator_id    TEXT NOT NULL REFERENCES animals (id),
  partner_id      TEXT NOT NULL REFERENCES animals (id),
  request_id      TEXT NOT NULL,
  child_id        TEXT NOT NULL UNIQUE REFERENCES animals (id),
  owner_id        TEXT NOT NULL,
  seed            TEXT NOT NULL, -- repeats the draw: genetics.inherit(a, b, seed)
  ruleset_version TEXT NOT NULL,
  bred_at         INTEGER NOT NULL,
  cooldown_until  INTEGER NOT NULL,
  UNIQUE (initiator_id, request_id)
) STRICT;

CREATE TABLE wardrobe (
  animal_id   TEXT NOT NULL REFERENCES animals (id),
  item_code   TEXT NOT NULL,
  boost_until INTEGER NOT NULL, -- runs on while he wears something else
  PRIMARY KEY (animal_id, item_code)
) STRICT, WITHOUT ROWID;

-- One row per gift or change of clothes, counted or not, so that a retry gets the same answer.
CREATE TABLE gifts (
  animal_id  TEXT NOT NULL REFERENCES animals (id),
  request_id TEXT NOT NULL,
  owner_id   TEXT NOT NULL,
  kind       TEXT NOT NULL CHECK (kind IN ('food', 'treat', 'meal', 'wear', 'change')),
  item_code  TEXT NOT NULL,
  counted    INTEGER NOT NULL CHECK (counted IN (0, 1)),
  reason     TEXT NOT NULL CHECK (reason IN ('', 'DAILY_LIMIT', 'HAVE_IT')),
  day        INTEGER NOT NULL, -- UTC day number
  given_at   INTEGER NOT NULL,
  PRIMARY KEY (animal_id, request_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX gifts_by_day ON gifts (animal_id, day);

-- Frog spots, claw machines, coin shops and frog posts.
CREATE TABLE spots (
  id           TEXT PRIMARY KEY,
  request_id   TEXT UNIQUE, -- the operator's, if they gave one
  owner_id     TEXT NOT NULL,
  status       TEXT NOT NULL CHECK (status IN ('pending', 'active', 'revoked')),
  confirmed    INTEGER NOT NULL DEFAULT 0, -- 1 once it has signed a request
  object_key   TEXT,
  region       TEXT,
  created_at   INTEGER NOT NULL,
  last_seen_at INTEGER
) STRICT;

CREATE TABLE catches (
  spot_id    TEXT NOT NULL REFERENCES spots (id),
  request_id TEXT NOT NULL,
  avatar_id  TEXT NOT NULL,
  got        TEXT NOT NULL CHECK (got IN ('frog', 'bug', 'coin')),
  period     INTEGER NOT NULL, -- frog: Monday 00:00 UTC. bug and coin: UTC day number
  slot       INTEGER NOT NULL CHECK (slot BETWEEN 1 AND CASE got WHEN 'frog' THEN 2 ELSE 3 END), -- the limits, whatever the code does
  animal_id  TEXT UNIQUE REFERENCES animals (id),
  seed       TEXT, -- repeats the draw: genetics.wild(seed), or spots.starterGenes(seed, sex) for a starter
  item_code  TEXT,
  coins      INTEGER NOT NULL,
  caught_at  INTEGER NOT NULL,
  PRIMARY KEY (spot_id, request_id),
  UNIQUE (avatar_id, got, period, slot),
  CHECK ((got = 'frog') = (animal_id IS NOT NULL) AND (got = 'frog') = (seed IS NOT NULL) AND (got = 'bug') = (item_code IS NOT NULL)),
  CHECK (CASE got WHEN 'coin' THEN coins > 0 ELSE coins = 0 END)
) STRICT, WITHOUT ROWID;

-- Coins. Only the triggers purse_* below write here.
CREATE TABLE purses (
  avatar_id TEXT PRIMARY KEY,
  coins     INTEGER NOT NULL CHECK (coins >= 0)
) STRICT, WITHOUT ROWID;

-- Games at a claw machine, which is a row in spots.
CREATE TABLE games (
  machine_id TEXT NOT NULL REFERENCES spots (id),
  request_id TEXT NOT NULL,
  avatar_id  TEXT NOT NULL,
  number     INTEGER NOT NULL CHECK (number > 0), -- 1 is this avatar's first game ever
  hit        INTEGER NOT NULL CHECK (hit IN (0, 1)),
  price      INTEGER NOT NULL CHECK (price > 0),
  refund     INTEGER NOT NULL,
  kind       TEXT NOT NULL CHECK (kind IN ('treat', 'food', 'wear', 'coins')),
  item_code  TEXT NOT NULL,
  played_at  INTEGER NOT NULL,
  PRIMARY KEY (machine_id, request_id),
  UNIQUE (avatar_id, number),
  CHECK (refund = CASE kind WHEN 'coins' THEN price ELSE 0 END)
) STRICT, WITHOUT ROWID;

-- At a coin shop, which is a row in spots.
CREATE TABLE purchases (
  shop_id    TEXT NOT NULL REFERENCES spots (id),
  request_id TEXT NOT NULL,
  avatar_id  TEXT NOT NULL,
  item_code  TEXT NOT NULL,
  price      INTEGER NOT NULL CHECK (price > 0 OR (price = 0 AND item_code = 'home')),
  bought_at  INTEGER NOT NULL,
  PRIMARY KEY (shop_id, request_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX purchases_by_avatar ON purchases (avatar_id, item_code);

-- An operator's answers to a lost home. Each granted one allows one more home for 0 coins.
CREATE TABLE home_grants (
  request_id TEXT PRIMARY KEY,
  avatar_id  TEXT NOT NULL,
  granted    INTEGER NOT NULL CHECK (granted IN (0, 1)), -- 0 if a free home was still open
  granted_at INTEGER NOT NULL
) STRICT, WITHOUT ROWID;
CREATE INDEX home_grants_by_avatar ON home_grants (avatar_id);

-- One row per owner: tries in the current hour.
CREATE TABLE claim_tries (
  owner_id TEXT PRIMARY KEY,
  hour     INTEGER NOT NULL,
  tries    INTEGER NOT NULL
) STRICT, WITHOUT ROWID;

CREATE TABLE bind_tokens (
  token_hash  TEXT PRIMARY KEY, -- sha256 hex; the token itself is never stored
  animal_id   TEXT REFERENCES animals (id),
  spot_id     TEXT REFERENCES spots (id),
  status      TEXT NOT NULL CHECK (status IN ('open', 'voided', 'redeemed')),
  issued_at   INTEGER NOT NULL,
  expires_at  INTEGER NOT NULL,
  redeemed_by TEXT,
  CHECK ((animal_id IS NULL) <> (spot_id IS NULL)),
  CHECK ((status = 'redeemed') = (redeemed_by IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX bind_tokens_one_open_per_animal ON bind_tokens (animal_id) WHERE status = 'open' AND animal_id IS NOT NULL;
CREATE UNIQUE INDEX bind_tokens_one_open_per_spot ON bind_tokens (spot_id) WHERE status = 'open' AND spot_id IS NOT NULL;

CREATE TABLE quarantine_incidents (
  id          INTEGER PRIMARY KEY,
  animal_id   TEXT NOT NULL REFERENCES animals (id),
  opened_at   INTEGER NOT NULL,
  reason      TEXT NOT NULL,
  evidence    TEXT NOT NULL,
  resolved_at INTEGER,
  resolution  TEXT,
  CHECK ((resolved_at IS NULL) = (resolution IS NULL))
) STRICT;
CREATE UNIQUE INDEX quarantine_one_open_per_animal ON quarantine_incidents (animal_id) WHERE resolved_at IS NULL;

CREATE TABLE audit_events (
  id         INTEGER PRIMARY KEY,
  at         INTEGER NOT NULL,
  type       TEXT NOT NULL,
  subject_id TEXT NOT NULL, -- an animal, a spot or an avatar
  actor_type TEXT NOT NULL CHECK (actor_type IN ('object', 'operator')),
  actor_id   TEXT NOT NULL,
  detail     TEXT NOT NULL
) STRICT;
CREATE INDEX audit_events_by_subject ON audit_events (subject_id, id);
CREATE INDEX audit_events_first_bound ON audit_events (at) WHERE type = 'bound';

CREATE TRIGGER audit_events_no_update BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER audit_events_no_delete BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER breedings_no_update BEFORE UPDATE ON breedings BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER breedings_no_delete BEFORE DELETE ON breedings BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER catches_no_update BEFORE UPDATE ON catches BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER catches_no_delete BEFORE DELETE ON catches BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER games_no_update BEFORE UPDATE ON games BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER games_no_delete BEFORE DELETE ON games BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER purchases_no_update BEFORE UPDATE ON purchases BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER purchases_no_delete BEFORE DELETE ON purchases BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER home_grants_no_update BEFORE UPDATE ON home_grants BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER home_grants_no_delete BEFORE DELETE ON home_grants BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER purses_no_delete BEFORE DELETE ON purses BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER gifts_no_update BEFORE UPDATE ON gifts BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER gifts_no_delete BEFORE DELETE ON gifts BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER animals_no_delete BEFORE DELETE ON animals BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER founder_batches_no_delete BEFORE DELETE ON founder_batches BEGIN SELECT RAISE(ABORT, 'append-only'); END;

CREATE TRIGGER founder_batches_released_once BEFORE UPDATE ON founder_batches
WHEN OLD.released_at IS NOT NULL OR NEW.id <> OLD.id OR NEW.size <> OLD.size OR NEW.approval <> OLD.approval
BEGIN SELECT RAISE(ABORT, 'a founder batch is minted once and never changes'); END;

CREATE TRIGGER purse_earns AFTER INSERT ON catches WHEN NEW.got = 'coin'
BEGIN
  INSERT INTO purses (avatar_id, coins) VALUES (NEW.avatar_id, NEW.coins) ON CONFLICT (avatar_id) DO UPDATE SET coins = coins + NEW.coins;
END;

CREATE TRIGGER purse_plays AFTER INSERT ON games
BEGIN
  SELECT RAISE(ABORT, 'not enough coins') WHERE coalesce((SELECT coins FROM purses WHERE avatar_id = NEW.avatar_id), 0) < NEW.price;
  UPDATE purses SET coins = coins - NEW.price + NEW.refund WHERE avatar_id = NEW.avatar_id;
END;

CREATE TRIGGER purchases_free_homes BEFORE INSERT ON purchases WHEN NEW.price = 0
BEGIN
  SELECT RAISE(ABORT, 'no free home left')
    WHERE (SELECT count(*) FROM purchases WHERE avatar_id = NEW.avatar_id AND price = 0)
       >= 1 + (SELECT count(*) FROM home_grants WHERE avatar_id = NEW.avatar_id AND granted = 1);
END;

CREATE TRIGGER purse_buys AFTER INSERT ON purchases WHEN NEW.price > 0
BEGIN
  SELECT RAISE(ABORT, 'not enough coins') WHERE coalesce((SELECT coins FROM purses WHERE avatar_id = NEW.avatar_id), 0) < NEW.price;
  UPDATE purses SET coins = coins - NEW.price WHERE avatar_id = NEW.avatar_id;
END;

CREATE TRIGGER animals_founder_supply BEFORE INSERT ON animals WHEN NEW.origin = 'founder'
BEGIN
  SELECT RAISE(ABORT, 'no such place in a released founder batch') WHERE NOT EXISTS (
    SELECT 1 FROM founder_batches b WHERE b.id = NEW.founder_batch AND b.released_at IS NOT NULL AND NEW.founder_number BETWEEN 1 AND b.size);
END;

CREATE TRIGGER animals_inheritance BEFORE INSERT ON animals WHEN NEW.origin = 'bred'
BEGIN
  SELECT RAISE(ABORT, 'parents must be one male and one female')
    WHERE (SELECT count(DISTINCT sex) FROM animals WHERE id IN (NEW.parent_a_id, NEW.parent_b_id)) <> 2;
  SELECT RAISE(ABORT, 'allele was not contributed by a parent') WHERE EXISTS (
    SELECT 1 FROM json_each(NEW.genotype) gene
    WHERE NOT EXISTS (SELECT 1 FROM animals p, json_each(p.genotype, '$.' || gene.key) a
                      WHERE p.id = NEW.parent_a_id AND a.value = json_extract(gene.value, '$[0]'))
       OR NOT EXISTS (SELECT 1 FROM animals p, json_each(p.genotype, '$.' || gene.key) a
                      WHERE p.id = NEW.parent_b_id AND a.value = json_extract(gene.value, '$[1]')));
END;

CREATE TRIGGER animals_identity_immutable BEFORE UPDATE ON animals
WHEN NEW.id <> OLD.id OR NEW.serial <> OLD.serial OR NEW.origin <> OLD.origin OR NEW.sex <> OLD.sex OR NEW.genotype <> OLD.genotype
  OR NEW.generation <> OLD.generation OR NEW.born_at <> OLD.born_at
  OR NEW.parent_a_id IS NOT OLD.parent_a_id OR NEW.parent_b_id IS NOT OLD.parent_b_id
  OR NEW.founder_batch IS NOT OLD.founder_batch OR NEW.founder_number IS NOT OLD.founder_number
BEGIN SELECT RAISE(ABORT, 'identity and pedigree are immutable'); END;

CREATE TRIGGER animals_never_go_down BEFORE UPDATE ON animals
WHEN NEW.epoch < OLD.epoch OR NEW.floor_epoch < OLD.floor_epoch OR NEW.key_version < OLD.key_version
  OR NEW.breeds_used < OLD.breeds_used OR (NEW.trust < OLD.trust AND NEW.owner_id = OLD.owner_id)
BEGIN SELECT RAISE(ABORT, 'epoch, key_version, breeds_used and trust never go down'); END;

CREATE TRIGGER spots_stay_revoked BEFORE UPDATE ON spots WHEN OLD.status = 'revoked' AND NEW.status <> 'revoked'
BEGIN SELECT RAISE(ABORT, 'a revoked spot stays revoked'); END;
`,
]

export function migrate(storage: DurableObjectStorage, migrations = MIGRATIONS): void {
  storage.transactionSync(() => {
    storage.sql.exec('CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at INTEGER NOT NULL)')
    const { version } = storage.sql.exec<{ version: number }>('SELECT coalesce(max(version), 0) AS version FROM schema_migrations').one()
    migrations.slice(version).forEach((sql, index) => {
      storage.sql.exec(sql)
      storage.sql.exec('INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)', version + index + 1, Math.floor(Date.now() / 1000))
    })
  })
}
