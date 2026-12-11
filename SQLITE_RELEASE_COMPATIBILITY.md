# SQLite Mobile Compatibility Candidate

Status: INTERNAL PREPARATION ONLY. Not deployed, not approved for Production.

Base: XiaodingWoo/factory-mobile-cloud, main, commit
13a6bb900c853215950a317697c076cc10be0851.
Entry: factory_mobile_cloud_deploy_20260619_203542/mobile_cloud_app.py.
Local branch: release/sqlite-production-compat-20261211. Do not push to main.

## Minimal Core Changes

- Keep the existing machine/product/quantity/confirmation workflow and renderers.
- Submit through mobile_create_stock_request_v33 with the existing employee session.
  The server derives employee, plan, operator and status. No direct INSERT fallback.
- Keep ClientRequestID on failed or uncertain submission. Only the server's matching
  duplicate response is success; a generic unique violation is not success.
- Read products/machines/plans and optional mould snapshots through
  mobile_read_snapshot_v33. No cross-user cached authorization or anonymous schema probes.
- Preserve existing ordinary usernames, password verification and eight-hour sessions.
  Server logout must succeed before local credentials are cleared. Password changes
  require a new login; stale per-employee stock state is cleared.
- Reject fractional, nonfinite, boolean, nonpositive and oversized quantities.

## Deliberate Restrictions Requiring Release Acceptance

Cloud Production Change, mould changes/maintenance/issue submission and parameter-photo
submission are disabled in this candidate. The existing source ties these to legacy
Excel-worker workflows that are not certified for the SQLite writer boundary.
Mould snapshot viewing remains subject to employee and technical capability checks.
Do not re-enable the constant without a separate reviewed, versioned integration.
Local Loose/Warehouse workflows do not acquire invented cloud RPCs.

Existing handover RPC calls and browser session transport remain unchanged. They were
not newly audited or migrated here. Their real cloud UI integration is not proven by
the local synthetic tests. Existing URL/localStorage session transport still requires
trusted HTTPS; never share URLs containing employee_session or store them in reports.

## Required Deployment Order

1. Obtain independent approval for exact SQL, client and Worker versions and the
   restricted feature scope. No approval is implied by this branch or a SHA.
2. Prepare the owner-controlled original function/ACL backup and pending-request
   boundary. Do not copy account hashes or secrets into this repository or package.
3. Freeze old writers/phone submissions in an independently approved maintenance
   window, capture a consistent snapshot and reconcile before enabling SQLite.
4. Install only the separately validated SQL package. Grant existing employee IDs
   explicit stock_in:create and machine:read capabilities as approved; never seed
   default users or grant all employees all capabilities.
5. Configure only the anon key on Streamlit Cloud; the service key stays with the
   unique Worker. Deploy this candidate only by a separately approved action.
6. Run startup/health and synthetic checks in TEST first. Missing RPC or permissions
   must block operation, not revert to direct table writes or old Excel processing.

## Evidence and Recovery

Local critical tests exercise real entry-file functions and actual Streamlit forms
with a synthetic transport. They do not execute Production calls, browser JavaScript,
trusted HTTPS or the complete live cloud deployment.
The mobile_security helper is byte-identical to the helper already used by the real
TEST auth/Worker combination. Other UI evidence is not silently inherited.

Before any new SQLite transaction, a verified rollback may restore the exact prior
code/configuration and SQL definitions/ACL. After new transactions, freeze writers,
preserve current core/Forecast/Memos, request and authorization ledgers, inbox/outbox
and ACK evidence; restore the latest verified state or reconcile forward. Never
restore stale Excel and discard new stock movements. Do not run the bundled legacy
run_sync_worker.bat or sync_supabase_requests.py as the new SQLite Worker.

This repository reference and the owner's deployment statement identify the intended
source. A GitHub branch head alone cannot prove which commit a running Streamlit
instance has loaded; a successful deployment record/runtime binding is still needed.
