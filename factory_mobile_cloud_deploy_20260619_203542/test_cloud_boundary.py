"""Fail-closed boundary for the separately deployed synthetic HTTPS test app."""
import base64
import json
import re
from urllib.parse import urlsplit

TEST_REF = 'yiflsvyiexxvnnrxzpcj'
TEST_URL = 'https://' + TEST_REF + '.supabase.co'
RPC_NAMES = {
    'mobile_employee_login', 'mobile_employee_session', 'mobile_employee_change_password',
    'mobile_employee_logout', 'mobile_create_stock_request_v33', 'mobile_read_snapshot_v33',
    'mobile_handover_feed', 'mobile_handover_acknowledge'}


def read_value(name, secrets, environment):
    secret = str(secrets.get(name, '') or '').strip()
    env = str(environment.get(name, '') or '').strip()
    if secret and env and secret != env:
        raise PermissionError('TEST environment and Secrets conflict')
    value = secret or env
    if not value:
        raise PermissionError('Required TEST configuration is missing')
    return value


def validate(url, key, scope):
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.hostname != TEST_REF + '.supabase.co'
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise PermissionError('Only the pinned FactoryMIS-TEST project is permitted')
    if not re.fullmatch(r'fmis_final_[a-f0-9]{10}', scope):
        raise PermissionError('A fresh TEST-only RPC scope is required')
    if key.startswith('sb_publishable_') and len(key) > 30:
        return
    try:
        parts = key.split('.')
        if len(parts) != 3:
            raise ValueError()
        claims = json.loads(base64.urlsafe_b64decode(parts[1] + '=' * (-len(parts[1]) % 4)))
        if claims.get('role') != 'anon' or claims.get('ref') != TEST_REF:
            raise ValueError()
    except Exception:
        raise PermissionError('Only a TEST anon/publishable key is permitted; never service-role') from None


def configuration(secrets, environment):
    values = [read_value(name, secrets, environment) for name in
              ('SUPABASE_URL', 'SUPABASE_ANON_KEY', 'FACTORYMIS_TEST_SCOPE')]
    validate(*values)
    return tuple(values)


class TestRPCClient:
    __test__ = False

    def __init__(self, raw, url, key, scope):
        validate(url, key, scope)
        self.raw = raw
        self.scope = scope
        self.supabase_url = TEST_URL

    def table(self, name):
        raise PermissionError('Direct table access is disabled in the HTTPS TEST app')

    def rpc(self, name, params):
        if name not in RPC_NAMES:
            raise PermissionError('RPC is outside the HTTPS TEST acceptance scope')
        return self.raw.rpc(self.scope + '_' + name.removeprefix('mobile_'), params)
