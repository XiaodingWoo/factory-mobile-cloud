-- Candidate: install only under signed Production approval.
begin;
create table factorymis_security.worker_heartbeat_credential (
    singleton boolean primary key check (singleton),
    token_sha256 bytea not null check (octet_length(token_sha256) = 32)
);
create table factorymis_security.worker_heartbeat (
    singleton boolean primary key check (singleton),
    worker_at timestamptz not null,
    received_at timestamptz not null,
    worker_state text not null check (worker_state in ('cycle_finished', 'retrying'))
);
alter table factorymis_security.worker_heartbeat_credential enable row level security;
alter table factorymis_security.worker_heartbeat enable row level security;
revoke all on factorymis_security.worker_heartbeat_credential, factorymis_security.worker_heartbeat
    from public, anon, authenticated, service_role;

create function public.mobile_report_worker_heartbeat_v1(
    p_token text, p_worker_at timestamptz, p_worker_state text
) returns boolean language plpgsql security definer set search_path = '' as $$
begin
    if p_token is null or p_token !~ '^[0-9a-f]{64}$' or not exists (
        select 1 from factorymis_security.worker_heartbeat_credential
        where singleton and token_sha256 = pg_catalog.sha256(pg_catalog.convert_to(p_token, 'UTF8'))
    ) then
        raise exception 'heartbeat_report_not_authorized' using errcode = '42501';
    end if;
    if p_worker_at is null or not pg_catalog.isfinite(p_worker_at) or
        p_worker_at > pg_catalog.now() + interval '30 seconds' or
        p_worker_at < pg_catalog.now() - interval '120 seconds' or
        p_worker_state is null or p_worker_state not in ('cycle_finished', 'retrying') then
        raise exception 'invalid_worker_heartbeat' using errcode = '22023';
    end if;
    insert into factorymis_security.worker_heartbeat as existing
        (singleton, worker_at, received_at, worker_state)
    values (true, p_worker_at, pg_catalog.now(), p_worker_state)
    on conflict (singleton) do update
        set worker_at = excluded.worker_at, received_at = excluded.received_at, worker_state = excluded.worker_state
        where excluded.worker_at > existing.worker_at;
    return found;
end;
$$;

create function public.mobile_read_worker_heartbeat_v1(p_session_token text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare signal factorymis_security.worker_heartbeat%rowtype;
begin
    perform factorymis_security.require_employee(p_session_token, 'machine:read');
    select * into signal from factorymis_security.worker_heartbeat where singleton;
    if not found then
        return pg_catalog.jsonb_build_object('state', 'unavailable');
    end if;
    return pg_catalog.jsonb_build_object('state',
        case
            when least(signal.worker_at, signal.received_at) < pg_catalog.now() - interval '120 seconds'
                then 'interrupted'
            when signal.worker_state = 'retrying' then 'sync_error'
            else 'normal'
        end);
end;
$$;

revoke all on function public.mobile_report_worker_heartbeat_v1(text,timestamptz,text),
    public.mobile_read_worker_heartbeat_v1(text) from public, anon, authenticated, service_role;
grant execute on function public.mobile_report_worker_heartbeat_v1(text,timestamptz,text),
    public.mobile_read_worker_heartbeat_v1(text) to anon, authenticated;
commit;
