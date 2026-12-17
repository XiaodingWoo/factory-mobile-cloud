-- Roll back only the heartbeat feature. Stop its observer first.
begin;
drop function public.mobile_read_worker_heartbeat_v1(text);
drop function public.mobile_report_worker_heartbeat_v1(text,timestamptz,text);
drop table factorymis_security.worker_heartbeat;
drop table factorymis_security.worker_heartbeat_credential;
commit;
