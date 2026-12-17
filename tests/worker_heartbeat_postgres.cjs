// Isolated only. The engine is passed as a local PGlite module path.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { PGlite } = require(process.argv[2]);
const sql = file => fs.readFileSync(file,'utf8').replace(/^\uFEFF/,'');
const authSource = sql(process.argv[3]);
const authorization = authSource.match(/create or replace function factorymis_security\.require_employee\([\s\S]+?\n\$\$;/i);
assert.ok(authorization);
const token = 'a'.repeat(64);
const session = '10000000-0000-0000-0000-000000000001';
const user = '20000000-0000-0000-0000-000000000001';

async function run() {
    const db = new PGlite();
    const value = async (statement, params=[]) => Object.values((await db.query(statement,params)).rows[0])[0];
    const asAnon = async action => {
        await db.exec('set role anon');
        try { return await action(); }
        finally { await db.exec('reset role'); }
    };
    const read = (login=session) => asAnon(() => value('select public.mobile_read_worker_heartbeat_v1($1)', [login]));
    const report = (sender=token, age=0, state='cycle_finished') => asAnon(() => value(
        "select public.mobile_report_worker_heartbeat_v1($1,clock_timestamp() - $2::int * interval '1 second',$3)",
        [sender, age, state],
    ));
    try {
        await db.exec("create role anon; create role authenticated; create role service_role; create schema factorymis_security;");
        await db.exec("create table public.mobile_employee_users (user_id uuid primary key, is_active bool, must_change_password bool);"
            + "create table public.mobile_employee_sessions (session_token uuid, user_id uuid, is_active bool, expires_at timestamptz);"
            + "create table factorymis_security.employee_capabilities (employee_id uuid, capability text, enabled bool);");
        await db.exec(authorization[0]);
        await db.exec(sql('worker_heartbeat/install.sql'));
        await db.query('insert into public.mobile_employee_users values ($1,true,false)',[user]);
        await db.query("insert into public.mobile_employee_sessions values ($1,$2,true,now()+interval '1 hour')",[session,user]);
        await assert.rejects(read(), {code:'42501'});
        await db.query("insert into factorymis_security.employee_capabilities values ($1,'machine:read',true)",[user]);
        await assert.rejects(read('not a session'), {code:'42501'});
        assert.deepEqual(await read(), {state:'unavailable'});
        await assert.rejects(report(), {code:'42501'});
        await db.query("insert into factorymis_security.worker_heartbeat_credential values (true,sha256(convert_to($1,'UTF8')))",[token]);
        await assert.rejects(asAnon(() => db.query('select * from factorymis_security.worker_heartbeat_credential')), {code:'42501'});
        await assert.rejects(asAnon(() => db.query('delete from factorymis_security.worker_heartbeat')), {code:'42501'});
        await assert.rejects(report('b'.repeat(64)), {code:'42501'});
        await assert.rejects(report(token,-40), {code:'22023'});
        await assert.rejects(report(token,121), {code:'22023'});
        await assert.rejects(report(token,0,'private_error_details'), {code:'22023'});
        assert.equal(await report(),true);
        assert.deepEqual(await read(),{state:'normal'});
        assert.equal(await report(token,60,'retrying'),false);
        assert.deepEqual(await read(),{state:'normal'});
        assert.equal(await report(token,0,'retrying'),true);
        assert.deepEqual(await read(),{state:'sync_error'});
        await db.exec("update factorymis_security.worker_heartbeat set worker_at=now()-interval '121 seconds'");
        assert.deepEqual(await read(),{state:'interrupted'});
        assert.equal(await report(),true);
        await db.exec("update factorymis_security.worker_heartbeat set received_at=now()-interval '121 seconds'");
        assert.deepEqual(await read(),{state:'interrupted'});
        assert.equal(await report(),true);
        assert.deepEqual(await read(),{state:'normal'});
        await db.exec('update public.mobile_employee_users set is_active=false');
        await assert.rejects(read(), {code:'42501'});
        await db.exec('update public.mobile_employee_users set is_active=true; update public.mobile_employee_sessions set expires_at=now()');
        await assert.rejects(read(), {code:'42501'});
        await db.exec(sql('worker_heartbeat/rollback.sql'));
        assert.equal(await value("select to_regprocedure('public.mobile_read_worker_heartbeat_v1(text)')"),null);
        assert.equal(await value('select count(*)::int from factorymis_security.employee_capabilities'),1);
        console.log('PASS isolated PostgreSQL telemetry authorization, normal/error/expired/recovery, replay rejection, rollback');
    } finally { await db.close(); }
}
run().catch(error => { console.error(error); process.exitCode=1; });
