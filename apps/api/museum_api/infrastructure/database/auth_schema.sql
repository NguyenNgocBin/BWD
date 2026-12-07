alter table users alter column password_hash drop not null;
alter table users add column if not exists email_verified_at timestamptz;
alter table users add column if not exists email_verification_required boolean not null default false;

create table if not exists auth_sessions (
    id uuid primary key,
    user_id integer not null references users(id) on delete cascade,
    refresh_hash text not null,
    remember boolean not null,
    expires_at timestamptz not null,
    revoked_at timestamptz
);

create index if not exists idx_auth_sessions_user on auth_sessions(user_id);
create index if not exists idx_auth_sessions_expiry on auth_sessions(expires_at);

create table if not exists auth_spent_refresh_tokens (
    session_id uuid not null references auth_sessions(id) on delete cascade,
    token_hash text not null,
    used_at timestamptz not null,
    primary key (session_id, token_hash)
);

-- Upgrade the earlier Google-only identity table in place if it was already installed.
do $$
begin
    if to_regclass('auth_google_accounts') is not null and to_regclass('auth_identities') is null then
        alter table auth_google_accounts rename to auth_identities;
        alter table auth_identities rename column google_sub to subject;
        alter table auth_identities add column provider text not null default 'google';
        alter table auth_identities alter column provider drop default;
        alter table auth_identities drop constraint auth_google_accounts_pkey;
        alter table auth_identities drop constraint auth_google_accounts_user_id_key;
        alter table auth_identities add primary key (provider, subject), add unique (user_id, provider);
    end if;
end
$$;

create table if not exists auth_identities (
    provider text not null,
    subject varchar(255) not null,
    user_id integer not null references users(id) on delete cascade,
    primary key (provider, subject),
    unique (user_id, provider)
);

create table if not exists auth_google_flows (
    state_hash text primary key,
    browser_hash text not null,
    code_verifier text not null,
    nonce text not null,
    remember boolean not null,
    link_session_id uuid references auth_sessions(id) on delete cascade,
    expires_at timestamptz not null
);

create index if not exists idx_auth_google_flows_expiry on auth_google_flows(expires_at);

alter table auth_google_flows add column if not exists purpose text not null default 'login';
update auth_google_flows set purpose = 'link' where purpose = 'login' and link_session_id is not null;
alter table auth_google_flows drop constraint if exists auth_google_flow_purpose;
alter table auth_google_flows add constraint auth_google_flow_purpose check (
    (purpose = 'login' and link_session_id is null)
    or (purpose = 'link' and link_session_id is not null)
);

create table if not exists auth_rate_windows (
    action text not null,
    actor text not null,
    bucket bigint not null,
    hits integer not null,
    expires_at timestamptz not null,
    primary key (action, actor, bucket)
);

create index if not exists idx_auth_rate_windows_expiry on auth_rate_windows(expires_at);

create table if not exists auth_account_tokens (
    token_hash text primary key,
    purpose text not null check (purpose in ('verify_email', 'reset_password', 'enroll_password')),
    user_id integer not null references users(id) on delete cascade,
    email varchar(255) not null,
    session_id uuid references auth_sessions(id) on delete cascade,
    expires_at timestamptz not null,
    consumed_at timestamptz,
    check ((purpose = 'enroll_password') = (session_id is not null))
);

create index if not exists idx_auth_account_tokens_user_purpose on auth_account_tokens(user_id, purpose);
create index if not exists idx_auth_account_tokens_expiry on auth_account_tokens(expires_at);

-- FastAPI connects through the PostgreSQL owner account. Public data APIs have no auth-table policies.
alter table users enable row level security;
alter table auth_sessions enable row level security;
alter table auth_spent_refresh_tokens enable row level security;
alter table auth_identities enable row level security;
alter table auth_google_flows enable row level security;
alter table auth_rate_windows enable row level security;
alter table auth_account_tokens enable row level security;
