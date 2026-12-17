"""Actual Streamlit form workflow with a synthetic in-memory RPC transport, no network."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP_DIR = Path(__file__).resolve().parents[1] / 'factory_mobile_cloud_deploy_20260619_203542'

BOOT = '''
import sys
from types import SimpleNamespace
import streamlit as st
sys.path.insert(0, APP_DIR)
import mobile_cloud_app as app
from mobile_cloud_config import MobileCloudSettings
st.session_state.setdefault('_synthetic_active', True)
st.session_state.setdefault('_synthetic_ledger', {})
st.session_state.setdefault('_synthetic_calls', [])
class Client:
    def table(self, name):
        raise AssertionError('Unexpected direct table request')
    def rpc(self, name, params):
        st.session_state['_synthetic_calls'].append(name)
        def execute():
            session = {'ok': st.session_state['_synthetic_active'], 'session_token':'SYNTHETIC-UI-TOKEN',
                       'user_id':'SYNTHETIC-UI-USER', 'username':'synthetic_operator',
                       'display_name':'Synthetic Operator', 'handover_acknowledged':True,
                       'must_change_password':False}
            if name in {'mobile_employee_login','mobile_employee_session'}:
                result = session
            elif name == 'mobile_read_snapshot_v33':
                data = {
                    'products':[{'product_code':'SYN-P','product_name':'Synthetic Product','pallet_qty':500,'is_active':True}],
                    'machines':[{'machine_id':'800','machine_name':'800','updated_at':'2026-01-01T00:00:00+00:00','product_code':'SYN-P','product_name':'Synthetic Product','status':'Running','planned_qty':2000,'completed_qty':2,'remaining_qty':1998,'pallet_qty':500,'is_active':True}],
                    'production_items':[{'schedule_id':'SYN-R','machine_id':'800','product_code':'SYN-P','product_name':'Synthetic Product','status':'Running','planned_qty':2000,'completed_qty':2,'remaining_qty':1998,'pallet_qty':500,'sequence':1,'is_active':True},
                                        {'schedule_id':'SYN-Q','machine_id':'800','product_code':'SYN-P','product_name':'Synthetic Product','status':'Queued','planned_qty':2000,'completed_qty':0,'remaining_qty':2000,'pallet_qty':500,'sequence':2,'is_active':True}],
                    'moulds':[], 'mould_machine_settings':[]}
                result = {'ok':True, 'rows':data[params['p_dataset']]}
            elif name == 'mobile_read_worker_heartbeat_v1':
                if params != {'p_session_token': 'SYNTHETIC-UI-TOKEN'}:
                    raise AssertionError('Expected only the employee session')
                state = st.session_state.get('_synthetic_worker_state', 'unavailable')
                if state == 'rpc_missing':
                    raise RuntimeError('Synthetic telemetry endpoint unavailable')
                result = {'state': state}
            elif name == 'mobile_create_stock_request_v33':
                payload = params['p_payload']
                ledger = st.session_state['_synthetic_ledger']
                key = payload['client_request_id']
                duplicate = key in ledger
                if duplicate and ledger[key] != payload:
                    raise ValueError('SYNTHETIC same-id conflict')
                ledger[key] = dict(payload)
                result = {'ok':True,'request_id':'SYNTHETIC-SERVER-ID','duplicate':duplicate,
                          'operator_name':'Synthetic Operator','employee_id':'SYNTHETIC-UI-USER'}
            elif name == 'mobile_employee_logout':
                st.session_state['_synthetic_active'] = False
                result = {'ok':True}
            else:
                raise AssertionError('Unexpected RPC')
            return SimpleNamespace(data=result)
        return SimpleNamespace(execute=execute)
app.load_cloud_environment = lambda: None
app.load_mobile_cloud_settings = lambda: MobileCloudSettings('https://yiflsvyiexxvnnrxzpcj.supabase.co','SYNTHETIC-ANON','')
app.mobile_cloud_client = lambda settings: Client()
app.main()
'''


def boot(extra=''):
    code = 'APP_DIR=' + repr(str(APP_DIR)) + '\n' + BOOT.replace('app.main()', extra + '\napp.main()')
    return AppTest.from_string(code, default_timeout=20)


def test_real_four_step_form_submit_rerun_and_server_logout():
    at = boot().run()
    assert not at.exception
    at.text_input[0].set_value('synthetic_operator')
    at.text_input[1].set_value('SYNTHETIC-PASSWORD')
    next(button for button in at.button if 'Sign in' in button.label).click().run()
    at.run()
    assert not at.exception
    at.selectbox[0].select('800').run()
    assert not at.exception
    next(button for button in at.button if str(button.key).startswith('stock_product_select_')).click().run()
    assert not at.exception
    at.radio[0].set_value('custom').run()
    at.number_input[0].set_value(3)
    at.button[-1].click().run()
    assert not at.exception
    at.button[-1].click().run()
    assert not at.exception
    ledger = at.session_state['_synthetic_ledger']
    assert len(ledger) == 1 and next(iter(ledger.values()))['qty'] == 3
    at.run()
    assert len(at.session_state['_synthetic_ledger']) == 1
    next(button for button in at.button if button.key == 'mobile_employee_sign_out').click().run()
    assert not at.exception
    assert at.session_state['_synthetic_active'] is False
    assert any('Sign in' in button.label for button in at.button)


def test_real_machine_page_running_queue_and_single_sign_out_control():
    at = boot("st.session_state['handover_session_token']='SYNTHETIC-UI-TOKEN'\nst.query_params['page']='machine_status'\nst.query_params['machine_id']='800'").run()
    assert not at.exception
    assert len([button for button in at.button if button.key == 'mobile_employee_sign_out']) == 1
    assert 'mobile_read_snapshot_v33' in at.session_state['_synthetic_calls']
    assert not at.error
    markup = "\n".join(element.value for element in at.markdown)
    assert 'Last data publication' in markup and '2026-01-01' in markup
    assert 'Worker sync status' in markup and 'Live heartbeat unavailable on mobile' in markup
    assert 'Stale warning' not in markup


def test_worker_heartbeat_warns_only_for_verified_error_or_interruption():
    for state, expected, warning in [
        ('normal', 'Normal', False),
        ('interrupted', 'Heartbeat interrupted', True),
        ('sync_error', 'Worker reported a sync error', True),
        ('rpc_missing', 'Live heartbeat unavailable on mobile', False),
    ]:
        at = boot(
            "st.session_state['handover_session_token']='SYNTHETIC-UI-TOKEN'\n"
            "st.query_params['page']='machine_status'\n"
            "st.query_params['machine_id']='800'\n"
            f"st.session_state['_synthetic_worker_state']={state!r}"
        ).run()
        assert not at.exception
        markup = "\n".join(element.value for element in at.markdown)
        assert f'<dd>{expected}</dd>' in markup
        assert ('class="mis-sync-warning" role="alert"' in markup) == warning
        assert 'Last data publication' in markup
        assert 'Synthetic Product' in markup
