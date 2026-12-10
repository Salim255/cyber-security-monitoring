import time, json
from fastapi.testclient import TestClient
from backend.tests.test_workflow import app, account
from backend.app.core.database import Session, LoginSession, Record, Metric

def test_expiration_and_payload_validation():
    with TestClient(app) as c:
        h=account(c,'validation@example.test');org=c.post('/api/v1/organizations',headers=h,json={'name':'Validation'}).json();h['X-Organization-Id']=str(org['id'])
        asset=c.post('/api/v1/assets',headers=h,json={'name':'Test','authorization':'Local authorization'}).json()['id']
        enrollment=c.post('/api/v1/agents/register',headers=h,json={'asset_id':asset}).json();ah={'Authorization':'Bearer '+enrollment['token']}
        payload={'batch_id':'invalid','samples':[{'timestamp':time.time()+1000,'values':{'cpu_percent':10}}]}
        assert c.post('/api/v1/ingestion/metrics',headers=ah,json=payload).status_code==422
        payload['samples'][0]['timestamp']=time.time();payload['samples'][0]['values']['cpu_percent']=101
        assert c.post('/api/v1/ingestion/metrics',headers=ah,json=payload).status_code==422
        assert c.post('/api/v1/ingestion/metrics',headers=ah,content=b'x'*262145).status_code==413
        assert c.get('/api/v1/metrics/series',headers=h,params={'asset_id':asset,'hours':169}).status_code==422
        assert c.post('/api/v1/notifications/recipients',headers=h,json={'email':'ops@test\r\nBcc: other@test','authorized':True}).status_code==422
        from backend.app.main import digest
        with Session() as s:
            row=s.get(LoginSession,digest(h['Authorization'][7:]));row.expires=time.time()-1;s.commit()
        assert c.get('/api/v1/auth/me',headers=h).status_code==401

def test_monitor_success_and_recovery():
    import threading
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200);self.end_headers();self.wfile.write(b'ok')
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with TestClient(app) as c:
            h=account(c,'service@example.test');org=c.post('/api/v1/organizations',headers=h,json={'name':'Service test'}).json();h['X-Organization-Id']=str(org['id'])
            asset=c.post('/api/v1/assets',headers=h,json={'name':'Service','authorization':'Controlled local service'}).json()['id']
            monitor=c.post('/api/v1/monitors',headers=h,json={'name':'Service','asset_id':asset,'url':f'http://127.0.0.1:{server.server_port}/','authorization':'Controlled local service','enabled':False}).json()
            assert c.post(f"/api/v1/monitors/{monitor['id']}/run",headers=h).json()['ok']
            rule=c.post('/api/v1/alert-policies',headers=h,json={'name':'Availability','asset_id':asset,'metric':'service_unavailable','monitor_id':monitor['id'],'threshold':0}).json()
            server.shutdown();server.server_close()
            assert not c.post(f"/api/v1/monitors/{monitor['id']}/run",headers=h).json()['ok']
            assert len(c.get('/api/v1/alerts',headers=h).json())==1
    finally:
        server.shutdown();server.server_close()
