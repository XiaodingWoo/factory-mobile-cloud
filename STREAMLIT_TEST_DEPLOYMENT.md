# FactoryMIS-TEST HTTPS application

Owner-authorized TEST branch only. Never deploy this branch over the formal app.

- Repository: XiaodingWoo/factory-mobile-cloud
- Branch: test/sqlite-https-factorymis-test-20261211
- Entry: factory_mobile_cloud_deploy_20260619_203542/streamlit_sqlite_test.py
- Python: 3.13
- Requirements: the entry directory requirements.txt includes the locked dependency file.

Create a NEW Streamlit application, with a distinct app URL. Do not open or save the
Production app's settings or secrets. The TEST app requires exactly these settings:

```toml
SUPABASE_URL = "https://yiflsvyiexxvnnrxzpcj.supabase.co"
SUPABASE_ANON_KEY = "TEST_ANON_KEY_FROM_OWNER_PRIVATE_OUTPUT"
FACTORYMIS_TEST_SCOPE = "FRESH_SCOPE_FROM_OWNER_PRIVATE_OUTPUT"
```

Never enter a service-role key, database password, production key or real employee
credential. The runtime rejects Production URLs, service-role JWTs, conflicting
environment/secrets, unscoped RPCs and direct table access. It does not load .env.
Only current synthetic TEST accounts and a fresh run-owned RPC scope are accepted.
Machine handover acknowledgement uses an empty synthetic board, not production data
or a claim of complete production handover workflow acceptance.

Test login, trusted HTTPS, full refresh, a second tab, server logout/session revocation,
WebSocket reconnect, Running/Queue and one synthetic stock request through the isolated
SQLite Worker. Reconcile the actual request/stock/completion/ACK, then retire only this
TEST scope and stop only the recorded TEST Worker. Never alter the production Connector.

No production deployment or GO-LIVE approval is implied by a pushed TEST branch.
