"""Critical boundary regression using the real entry-file functions, synthetic transport only."""
import ast
from contextlib import nullcontext
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace
import hashlib
import importlib.util
import json
import subprocess
import uuid
import pytest

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'factory_mobile_cloud_deploy_20260619_203542/mobile_cloud_app.py'
HELPER = APP.with_name('mobile_security.py')
BASE = '13a6bb900c853215950a317697c076cc10be0851'
TREE = ast.parse(APP.read_text(encoding='utf-8'))
FUNCTIONS = {node.name: node for node in TREE.body if isinstance(node, ast.FunctionDef)}
spec = importlib.util.spec_from_file_location('github_mobile_security_test', HELPER)
security = importlib.util.module_from_spec(spec)
spec.loader.exec_module(security)


class Rerun(BaseException):
    pass


class FakeST:
    def __init__(self):
        self.session_state = {'handover_session_token': 'SYNTHETIC-TOKEN'}
        self.query_params = {}
        self.messages = []
        self.buttons = {}
        self.inputs = []
        self.submit = True
        self.widget_keys = set()

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.messages.append((name, args))

    def rerun(self):
        raise Rerun()

    def form(self, *args, **kwargs):
        return nullcontext()

    def form_submit_button(self, *args, **kwargs):
        return self.submit

    def text_input(self, *args, **kwargs):
        return self.inputs.pop(0)

    def button(self, label, key=None, **kwargs):
        if key is not None:
            if key in self.widget_keys:
                raise AssertionError('Duplicate widget key')
            self.widget_keys.add(key)
        return self.buttons.get(key or label, False)


class Transport:
    def __init__(self):
        self.calls = []
        self.results = {}

    def table(self, name):
        raise AssertionError('A protected path attempted direct table access')

    def rpc(self, name, params):
        self.calls.append((name, dict(params)))

        def execute():
            result = self.results.get(name)
            if callable(result):
                result = result(params)
            if isinstance(result, Exception):
                raise result
            return SimpleNamespace(data=result)
        return SimpleNamespace(execute=execute)


@pytest.fixture
def harness():
    st = FakeST()
    client = Transport()
    namespace = {'st': st, 'json': json, 'uuid4': uuid.uuid4, 'Decimal': Decimal,
                 'InvalidOperation': InvalidOperation, 'create_stock_request': security.create_stock_request,
                 'read_snapshot': security.read_snapshot, 'mobile_cloud_client': lambda settings: client,
                 't': lambda key, **kwargs: key, 'now_display': lambda: 'SYNTHETIC-TIME',
                 'HANDOVER_SESSION_PARAM': 'employee_session', 'SQLITE_RELEASE_NONCORE_WRITES_ENABLED': False}
    selected = ['query_value', 'current_handover_token', 'handover_clear_query_token',
                'clear_handover_login_state', 'cloud_rpc', 'rpc_ok', 'logout_employee',
                'handover_current_session', 'reset_stock_request', 'current_request_id',
                'int_quantity', 'stock_item_label', 'status_display', 'normalized_queue_status', 'request_type_label',
                '_submit_stock_in_request', 'load_products', 'load_machines', 'load_production_items',
                'load_public_moulds', 'load_public_mould_machine_settings', 'render_handover_password_reset',
                'submit_mould_change_request', 'report_production_change_form', 'parameter_photo_upload_page',
                'machine_status_page', 'handover_auth_gate']
    module = ast.Module(body=[ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0),
                             *[FUNCTIONS[name] for name in selected]], type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), str(APP), 'exec'), namespace)
    namespace['handover_sync_browser_session'] = lambda **kwargs: None
    return st, client, namespace


def submit(namespace, **overrides):
    values = {'settings': None, 'selected_product': {'product_code': 'SYN-P', 'product_name': 'Synthetic',
               'schedule_id': 'SYN-S', 'status': 'Running'}, 'machine_id': '800', 'pallet_qty': 500,
              'mode': 'custom', 'qty': 1, 'operator_name': 'Untrusted display input', 'note': ''}
    values.update(overrides)
    return namespace['_submit_stock_in_request'](**values)


def test_stock_uses_exact_rpc_and_server_operator(harness):
    st, client, namespace = harness
    client.results['mobile_create_stock_request_v33'] = {'ok': True, 'request_id': 'SYN-SERVER-ID',
                                                       'operator_name': 'Server employee'}
    with pytest.raises(Rerun):
        submit(namespace)
    assert client.calls[0][0] == 'mobile_create_stock_request_v33'
    payload = client.calls[0][1]['p_payload']
    assert 'status' not in payload and 'source' not in payload
    assert st.session_state['stock_request_success']['operator'] == 'Server employee'
    submit(namespace)
    assert len(client.calls) == 1


def test_timeout_retry_keeps_request_identity_and_only_one_server_transaction(harness):
    st, client, namespace = harness
    ledger = {}

    def response(params):
        payload = params['p_payload']
        key = payload['client_request_id']
        if key not in ledger:
            ledger[key] = payload['qty']
            raise TimeoutError('SYNTHETIC response loss after commit')
        return {'ok': True, 'request_id': 'SYN-ID', 'duplicate': True}

    client.results['mobile_create_stock_request_v33'] = response
    submit(namespace)
    assert not st.session_state.get('stock_request_success')
    with pytest.raises(Rerun):
        submit(namespace)
    assert len(ledger) == 1 and sum(ledger.values()) == 1
    assert client.calls[0][1]['p_payload']['client_request_id'] == client.calls[1][1]['p_payload']['client_request_id']


@pytest.mark.parametrize('error', [PermissionError('42501'), RuntimeError('23505'), ValueError('22023')])
def test_rpc_rejection_never_falls_back_or_claims_success(harness, error):
    st, client, namespace = harness
    client.results['mobile_create_stock_request_v33'] = error
    submit(namespace)
    assert not st.session_state.get('stock_request_success')
    assert st.session_state['stock_last_submitted_id'] == ''
    assert len(client.calls) == 1


@pytest.mark.parametrize('quantity', [True, 0, -1, 1.5, 'NaN', 'Infinity', '2147483648'])
def test_invalid_quantity_never_reaches_transport(harness, quantity):
    st, client, namespace = harness
    submit(namespace, qty=quantity)
    assert client.calls == []
    assert not st.session_state.get('stock_request_success')


@pytest.mark.parametrize('loader,dataset', [('load_products', 'products'), ('load_machines', 'machines'),
    ('load_production_items', 'production_items'), ('load_public_moulds', 'moulds'),
    ('load_public_mould_machine_settings', 'mould_machine_settings')])
def test_read_reauthorizes_each_session_without_shared_cache(harness, loader, dataset):
    st, client, namespace = harness
    client.results['mobile_read_snapshot_v33'] = {'ok': True, 'rows': [{'synthetic': True}]}
    assert namespace[loader](None) == [{'synthetic': True}]
    st.session_state['handover_session_token'] = 'OTHER-SYNTHETIC-TOKEN'
    client.results['mobile_read_snapshot_v33'] = PermissionError('revoked')
    with pytest.raises(PermissionError):
        namespace[loader](None)
    assert [call[1]['p_session_token'] for call in client.calls] == ['SYNTHETIC-TOKEN', 'OTHER-SYNTHETIC-TOKEN']
    assert all(call[1]['p_dataset'] == dataset for call in client.calls)
    assert not FUNCTIONS[loader].decorator_list


def test_logout_requires_server_confirmation_and_clears_stock_state(harness):
    st, client, namespace = harness
    st.session_state['stock_request_success'] = {'employee': 'SYNTHETIC'}
    client.results['mobile_employee_logout'] = TimeoutError('SYNTHETIC timeout')
    assert namespace['logout_employee'](None) is False
    assert 'handover_session_token' in st.session_state
    client.results['mobile_employee_logout'] = {'ok': True}
    assert namespace['logout_employee'](None) is True
    assert 'handover_session_token' not in st.session_state
    assert 'stock_request_success' not in st.session_state


def test_password_change_reauthenticates_instead_of_accepting_empty_session(harness):
    st, client, namespace = harness
    st.inputs = ['SYNTHETIC-NEW-PASSWORD', 'SYNTHETIC-NEW-PASSWORD']
    client.results['mobile_employee_change_password'] = {'ok': True, 'password_changed': True, 'reauthenticate': True}
    with pytest.raises(Rerun):
        namespace['render_handover_password_reset'](None, {'session_token': 'SYNTHETIC-TOKEN'})
    assert 'handover_session_token' not in st.session_state and 'handover_user' not in st.session_state


def test_machine_does_not_load_data_before_login(harness):
    _, client, namespace = harness
    client.results['mobile_employee_session'] = {'ok': False}
    shown = []
    namespace['render_handover_login'] = lambda settings: shown.append(True)
    namespace['machine_status_page'](None)
    assert shown == [True]
    assert [call[0] for call in client.calls] == ['mobile_employee_session']


def test_machine_running_queue_path_uses_one_auth_widget(harness):
    st, client, namespace = harness
    namespace['escape'] = str
    st.query_params['machine_id'] = '800'
    client.results['mobile_employee_session'] = {'ok': True, 'session_token': 'SYNTHETIC-TOKEN',
        'display_name': 'Synthetic', 'handover_acknowledged': True}
    data = {'machines': [{'machine_id': '800', 'completed_qty': 2}], 'moulds': [], 'mould_machine_settings': [],
            'production_items': [{'machine_id': '800', 'schedule_id': 'SYN-R', 'status': 'Running'},
                                 {'machine_id': '800', 'schedule_id': 'SYN-Q', 'status': 'Queued'}]}
    client.results['mobile_read_snapshot_v33'] = lambda params: {'ok': True, 'rows': data[params['p_dataset']]}
    namespace['mould_snapshot_lookup'] = lambda rows: {}
    namespace['mould_setting_lookup'] = lambda rows: {}
    namespace['url_with_handover_session'] = lambda *args, **kwargs: '/synthetic'
    namespace['url_with_lang'] = lambda *args, **kwargs: '/synthetic'
    namespace['show_supabase_diagnostic'] = lambda *args: pytest.fail('Unexpected session/read failure')
    namespace['SupabaseMachineSchemaError'] = type('SyntheticSchemaError', (Exception,), {})
    for name in ['render_running_change_alert_once', 'render_readonly_mould_info']:
        namespace[name] = lambda *args: None
    shown = []
    namespace['machine_card_record'] = lambda settings, row: row
    namespace['machine_status_text'] = lambda key: key
    namespace['machine_card'] = lambda row, *args: shown.append(('running', row['completed_qty']))
    namespace['production_item_card'] = lambda row, *args: shown.append(('queue', row['schedule_id']))
    namespace['stock_selectable_status'] = lambda value: value in {'Running', 'Queued'}
    namespace['machine_status_page'](None)
    assert shown == [('running', 2), ('queue', 'SYN-Q')]
    assert st.widget_keys == {'mobile_employee_sign_out'}


@pytest.mark.parametrize('function,args', [('submit_mould_change_request', (None, {})),
    ('report_production_change_form', (None, {})), ('parameter_photo_upload_page', (None,))])
def test_unverified_excel_worker_writes_are_blocked_before_transport(harness, function, args):
    _, client, namespace = harness
    namespace[function](*args)
    assert client.calls == []


def test_core_four_steps_and_handover_are_preserved_from_confirmed_commit():
    original = subprocess.check_output(['git', 'show', BASE + ':' + APP.relative_to(REPO).as_posix()], cwd=REPO)
    old = {node.name: node for node in ast.parse(original).body if isinstance(node, ast.FunctionDef)}
    for name in ['_stock_step_machine', '_stock_step_product', '_stock_step_quantity', '_stock_step_confirm',
                 'stock_in_request_page', 'handover_entries']:
        assert ast.dump(old[name], include_attributes=False) == ast.dump(FUNCTIONS[name], include_attributes=False)
    compile(APP.read_text(encoding='utf-8'), str(APP), 'exec')


APPROVED_MOBILE_BASE = 'b49669cff214be487056ca8e206f5e4bb4d8c081'


def test_theme_update_touches_presentation_only():
    original = subprocess.check_output(['git', 'show', APPROVED_MOBILE_BASE + ':' + APP.relative_to(REPO).as_posix()],
                                       cwd=REPO)
    display = {'inject_css', 'status_class', 'machine_card', 'production_item_card', 'card_progress_html',
               'machine_status_page', 'machine_card_record', 'machine_status_text', 'stale_minutes', 'load_worker_sync_state'}

    def unchanged(tree):
        return [ast.dump(node, include_attributes=False) for node in tree.body
                if getattr(node, 'name', None) not in display]

    previous = ast.parse(original)
    assert unchanged(previous) == unchanged(TREE)

    def gate_calls(tree):
        page = next(node for node in tree.body if getattr(node, 'name', None) == 'machine_status_page')
        protected = {'handover_current_session', 'handover_auth_gate', 'load_machines',
                     'load_public_moulds', 'load_public_mould_machine_settings',
                     'load_production_items', 'stock_selectable_status', 'report_production_change_form'}
        return [ast.dump(node, include_attributes=False) for node in ast.walk(page)
                if isinstance(node, ast.Call) and getattr(node.func, 'id', '') in protected]

    assert gate_calls(previous) == gate_calls(TREE)


def test_security_helper_is_identical_to_approved_production():
    approved = subprocess.check_output(['git', 'show', APPROVED_MOBILE_BASE + ':' + HELPER.relative_to(REPO).as_posix()],
                                       cwd=REPO)
    assert HELPER.read_text(encoding='utf-8').splitlines() == approved.decode('utf-8').splitlines()


def test_mobile_card_label_retains_entire_suffix():
    from runpy import run_path
    cards = run_path(str(APP.with_name('mis_machine_cards.py')))
    row = {'notes': 'Label: IM LABEL -CROM 4L BUCKET DAM C <full suffix>', 'status': 'Running'}
    rendered = cards['details_html'](row, cards['EN'].__getitem__)
    assert 'DAM C &lt;full suffix&gt;' in rendered
    assert 'IM LABEL' not in rendered
    assert row['notes'].startswith('Label: IM LABEL')
    assert cards['display_label']('IM LABEL -WESTBUILD 10L BUCKET') == 'IM LABEL -WESTBUILD 10L BUCKET'
    assert cards['display_label']('IM LABEL -CROM 4L BUCKET') == 'IM LABEL -CROM 4L BUCKET'
