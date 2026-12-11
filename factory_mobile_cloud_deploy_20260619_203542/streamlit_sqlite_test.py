"""Separate Streamlit entrypoint. Cannot load .env or connect to Production."""
import os
import streamlit as st
import mobile_cloud_app as app
from mobile_cloud_config import MobileCloudSettings, mobile_cloud_client
from test_cloud_boundary import configuration, TestRPCClient


def settings_and_scope():
    try:
        secrets = st.secrets.to_dict()
    except FileNotFoundError:
        secrets = {}
    url, key, scope = configuration(secrets, os.environ)
    return MobileCloudSettings(url, key, '', ''), scope


def test_settings():
    return settings_and_scope()[0]


def test_client(settings):
    checked, scope = settings_and_scope()
    if settings != checked:
        raise PermissionError('TEST client settings changed after validation')
    return TestRPCClient(mobile_cloud_client(checked), checked.url, checked.anon_key, scope)


def main():
    try:
        settings_and_scope()
    except Exception:
        st.error('FactoryMIS-TEST configuration rejected. Production connections are disabled.')
        st.stop()
    app.load_cloud_environment = lambda: None
    app.load_mobile_cloud_settings = test_settings
    app.mobile_cloud_client = test_client
    st.warning('FactoryMIS-TEST | SYNTHETIC DATA')
    app.main()


if __name__ == '__main__':
    main()
