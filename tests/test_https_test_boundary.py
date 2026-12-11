import base64
import importlib.util
import json
from pathlib import Path
import pytest

MODULE = Path(__file__).resolve().parents[1] / 'factory_mobile_cloud_deploy_20260619_203542/test_cloud_boundary.py'
spec = importlib.util.spec_from_file_location('https_test_policy', MODULE)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)
SCOPE = 'fmis_final_123456abcd'


def token(role='anon', ref=policy.TEST_REF):
    body = base64.urlsafe_b64encode(json.dumps({'role': role, 'ref': ref}).encode()).decode().rstrip('=')
    return 'SYNTHETIC.' + body + '.SYNTHETIC'


@pytest.mark.parametrize('url', ['https://nxplbiukxhtuqbfekoyp.supabase.co',
    'http://yiflsvyiexxvnnrxzpcj.supabase.co', 'https://yiflsvyiexxvnnrxzpcj.supabase.co.evil.invalid',
    'https://someone:password@yiflsvyiexxvnnrxzpcj.supabase.co',
    'https://yiflsvyiexxvnnrxzpcj.supabase.co?project=other'])
def test_non_TEST_targets_are_rejected(url):
    with pytest.raises(PermissionError):
        policy.validate(url, token(), SCOPE)


@pytest.mark.parametrize('key', [token('service_role'), token('anon', 'nxplbiukxhtuqbfekoyp'),
                               'sb_secret_SYNTHETIC_ONLY', 'malformed'])
def test_service_or_wrong_project_keys_are_rejected(key):
    with pytest.raises(PermissionError):
        policy.validate(policy.TEST_URL, key, SCOPE)


def test_conflicting_configuration_never_falls_back():
    secrets = {'SUPABASE_URL': policy.TEST_URL, 'SUPABASE_ANON_KEY': token(), 'FACTORYMIS_TEST_SCOPE': SCOPE}
    assert policy.configuration(secrets, {}) == (policy.TEST_URL, token(), SCOPE)
    with pytest.raises(PermissionError):
        policy.configuration(secrets, {'SUPABASE_URL': 'https://nxplbiukxhtuqbfekoyp.supabase.co'})


def test_rpc_mapping_is_exact_and_direct_access_is_denied():
    class Raw:
        def rpc(self, name, params):
            return name, params
    client = policy.TestRPCClient(Raw(), policy.TEST_URL, token(), SCOPE)
    assert client.rpc('mobile_employee_session', {'p_session_token': 'SYNTHETIC'})[0] == SCOPE + '_employee_session'
    for call in [lambda: client.table('stock_in_requests'), lambda: client.rpc('unreviewed', {})]:
        with pytest.raises(PermissionError):
            call()
