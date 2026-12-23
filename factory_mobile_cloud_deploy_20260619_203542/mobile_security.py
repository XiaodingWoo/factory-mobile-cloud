"""Candidate RPC boundary. Never supplies a service key or falls back on RPC failure."""
from decimal import Decimal, InvalidOperation
import os

SNAPSHOTS = {'stock_in_plans', 'products', 'machines', 'production_items', 'moulds', 'mould_machine_settings'}


def require_token(token):
    value = str(token or '').strip()
    if not value:
        raise PermissionError('employee_session_required')
    return value


def create_stock_request(client, token, payload):
    token = require_token(token)
    for field in ('client_request_id', 'product_code', 'machine_id', 'schedule_id'):
        if not str(payload.get(field) or '').strip():
            raise ValueError(field + '_required')
    try:
        qty = Decimal(str(payload['qty']))
        if not qty.is_finite() or qty <= 0 or qty != qty.to_integral_value():
            raise ValueError('invalid_quantity')
    except (KeyError, InvalidOperation):
        raise ValueError('invalid_quantity') from None
    result = client.rpc('mobile_create_stock_request_v33', {
        'p_session_token': token, 'p_payload': dict(payload)
    }).execute().data
    if not isinstance(result, dict) or result.get('ok') is not True or not result.get('request_id'):
        raise PermissionError('stock_request_not_authorized')
    return result


def read_snapshot(client, token, dataset):
    if dataset not in SNAPSHOTS:
        raise ValueError('unknown_snapshot')
    result = client.rpc('mobile_read_snapshot_v33', {
        'p_session_token': require_token(token), 'p_dataset': dataset
    }).execute().data
    if not isinstance(result, dict) or result.get('ok') is not True or not isinstance(result.get('rows'), list):
        raise PermissionError('snapshot_not_authorized')
    return result['rows']


def stock_worker_mode():
    mode = os.getenv('FACTORY_MIS_STOCK_AUTH_MODE', 'enforce').strip().casefold()
    if mode not in {'enforce', 'legacy_compat'}:
        raise ValueError('invalid_stock_auth_mode')
    return mode


def claim_authorized_stock_request(client, request_id):
    """Service-only RPC checks protected ledger and atomically claims the row.

    Never trust auth-looking columns supplied by an anonymous INSERT. A missing
    RPC or authorization failure leaves pending rows untouched for review.
    """
    result = client.rpc('mobile_claim_stock_request_v33', {'p_request_id': str(request_id)}).execute().data
    if not isinstance(result, dict) or result.get('ok') is not True:
        raise PermissionError('stock_authorization_not_verified')
    if result.get('claimed') is False:
        return None
    row = result.get('request')
    if not isinstance(row, dict) or str(row.get('id')) != str(request_id):
        raise PermissionError('invalid_authorized_request')
    return row
