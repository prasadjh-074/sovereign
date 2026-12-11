CREATE TABLE users (
    id text PRIMARY KEY, name varchar(40) NOT NULL,
    token_hash char(64) UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE game_rooms (
    code char(6) PRIMARY KEY, name varchar(50) NOT NULL, host text NOT NULL REFERENCES users(id),
    version bigint NOT NULL DEFAULT 1, status text NOT NULL, turn integer NOT NULL,
    deadline double precision, state json NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX active_room_deadlines ON game_rooms(deadline) WHERE status='active' AND deadline IS NOT NULL;
CREATE TABLE countries (
    room char(6) REFERENCES game_rooms(code) ON DELETE CASCADE,
    id text NOT NULL, name text NOT NULL, capital text NOT NULL,
    map_id text NOT NULL, PRIMARY KEY(room,id)
);
CREATE TABLE game_players (
    room char(6) REFERENCES game_rooms(code) ON DELETE CASCADE, user_id text REFERENCES users(id),
    country text, ready boolean NOT NULL, spectator boolean NOT NULL, PRIMARY KEY(room,user_id),
    UNIQUE(room,country), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE INDEX games_by_user ON game_players(user_id);
CREATE TABLE resources (id text PRIMARY KEY, name text NOT NULL, base_price numeric NOT NULL CHECK(base_price>0));
CREATE TABLE production_chains (
    output text REFERENCES resources(id), input text REFERENCES resources(id),
    ratio numeric NOT NULL CHECK(ratio>0), PRIMARY KEY(output,input)
);
CREATE TABLE country_state (
    room char(6), country text, turn integer, private_data jsonb NOT NULL,
    PRIMARY KEY(room,country,turn), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE resource_inventories (
    room char(6), country text, turn integer, resource text REFERENCES resources(id),
    stock numeric NOT NULL CHECK(stock>=0), production numeric NOT NULL, consumption numeric NOT NULL,
    imports numeric NOT NULL, exports numeric NOT NULL, capacity numeric NOT NULL, shortage numeric NOT NULL,
    PRIMARY KEY(room,country,turn,resource), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE market_prices (
    room char(6) REFERENCES game_rooms(code), turn integer, resource text REFERENCES resources(id),
    price numeric NOT NULL CHECK(price>0), PRIMARY KEY(room,turn,resource)
);
CREATE TABLE economic_indicators (
    room char(6), country text, turn integer, gdp numeric NOT NULL, inflation numeric NOT NULL,
    unemployment numeric NOT NULL, debt numeric NOT NULL, approval numeric NOT NULL,
    PRIMARY KEY(room,country,turn), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE laws (id text PRIMARY KEY, label text NOT NULL, category text NOT NULL, rules jsonb NOT NULL);
CREATE TABLE policy_actions (
    room char(6), country text, law text REFERENCES laws(id), due integer NOT NULL, status text NOT NULL,
    PRIMARY KEY(room,country,law), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE population_groups (
    room char(6), country text, turn integer, name text, satisfaction numeric NOT NULL,
    PRIMARY KEY(room,country,turn,name), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE diplomatic_relations (
    room char(6), country text, partner text, standing numeric NOT NULL,
    PRIMARY KEY(room,country,partner), FOREIGN KEY(room,country) REFERENCES countries(room,id),
    FOREIGN KEY(room,partner) REFERENCES countries(room,id), CHECK(country<>partner)
);
CREATE TABLE treaties (
    room char(6) REFERENCES game_rooms(code), id text, proposer text NOT NULL, status text NOT NULL, terms jsonb NOT NULL,
    PRIMARY KEY(room,id), FOREIGN KEY(room,proposer) REFERENCES countries(room,id)
);
CREATE TABLE treaty_obligations (
    room char(6), treaty text, sequence integer, debtor text NOT NULL, creditor text NOT NULL,
    unit text NOT NULL, quantity numeric NOT NULL CHECK(quantity>0),
    PRIMARY KEY(room,treaty,sequence), FOREIGN KEY(room,treaty) REFERENCES treaties(room,id)
);
CREATE TABLE negotiations (
    room char(6) REFERENCES game_rooms(code), id text, parties jsonb NOT NULL, PRIMARY KEY(room,id)
);
CREATE TABLE messages (
    room char(6), id text, negotiation text NOT NULL, sender text NOT NULL, turn integer NOT NULL, body text NOT NULL,
    PRIMARY KEY(room,id), FOREIGN KEY(room,negotiation) REFERENCES negotiations(room,id)
);
CREATE INDEX negotiation_messages ON messages(room,negotiation,turn);
CREATE TABLE world_events (room char(6) REFERENCES game_rooms(code), id text, turn integer NOT NULL, data jsonb NOT NULL, PRIMARY KEY(room,id));
CREATE TABLE news_articles (
    room char(6) REFERENCES game_rooms(code), id text, turn integer NOT NULL,
    reference text NOT NULL, data jsonb NOT NULL, PRIMARY KEY(room,id)
);
CREATE TABLE research_projects (
    room char(6), country text, technology text, due integer NOT NULL, status text NOT NULL,
    PRIMARY KEY(room,country,technology), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE assembly_resolutions (
    room char(6) REFERENCES game_rooms(code), id text, author text NOT NULL, data jsonb NOT NULL,
    PRIMARY KEY(room,id), FOREIGN KEY(room,author) REFERENCES countries(room,id)
);
CREATE TABLE votes (
    room char(6), resolution text, country text, position text NOT NULL, PRIMARY KEY(room,resolution,country),
    FOREIGN KEY(room,resolution) REFERENCES assembly_resolutions(room,id), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE turn_actions (
    room char(6), turn integer, country text, actions jsonb NOT NULL,
    PRIMARY KEY(room,turn,country), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE turn_snapshots (
    room char(6) REFERENCES game_rooms(code), turn integer, snapshot jsonb NOT NULL,
    PRIMARY KEY(room,turn)
);
CREATE TABLE audit_logs (
    room char(6) REFERENCES game_rooms(code), version bigint, actor text REFERENCES users(id),
    action text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(room,version)
);
CREATE TABLE ai_state (
    room char(6), country text, memory jsonb NOT NULL,
    PRIMARY KEY(room,country), FOREIGN KEY(room,country) REFERENCES countries(room,id)
);
CREATE TABLE command_keys (
    room char(6) REFERENCES game_rooms(code), actor text REFERENCES users(id), id text, version bigint NOT NULL,
    PRIMARY KEY(room,actor,id)
);
CREATE TABLE postings (
    room char(6) REFERENCES game_rooms(code), turn integer, sequence integer,
    from_account text NOT NULL, to_account text NOT NULL, unit text NOT NULL,
    amount numeric NOT NULL CHECK(amount>0), reference text NOT NULL,
    PRIMARY KEY(room,turn,sequence), CHECK(from_account<>to_account)
);
