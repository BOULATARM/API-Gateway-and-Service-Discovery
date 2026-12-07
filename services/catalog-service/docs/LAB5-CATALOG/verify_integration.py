"""LAB5 Catalog: real HTTP on owned processes and a temporary SQLite copy only.
Run with the collective .venv Python after Maven packaging. No real signing key.
"""
from pathlib import Path
import argparse,base64,hashlib,hmac,json,os,secrets,shutil,socket,subprocess,tempfile,time,uuid
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[4])
    parser.add_argument('--gateway-port',type=int,default=8080)
    parser.add_argument('--relocated-port',type=int,default=9192)
    args=parser.parse_args()
    repo=args.repo.resolve(); service=repo/'services/catalog-service'
    evidence=service/'docs/LAB5-CATALOG/evidence'; evidence.mkdir(parents=True,exist_ok=True)
    gp=args.gateway_port; rp=args.relocated_port
    assert len({gp,rp,8082})==3
    for port in [gp,rp,8082]:
        with socket.socket() as s:
            s.bind(('127.0.0.1',port))
    result={'gateway_port':gp,'initial_port':8082,'relocated_port':rp,'observations':[]}
    children=[]; logs=[]
    def request(base,path,method='GET',body=None,token=None,headers=None):
        hs={'Accept':'application/json',**(headers or {})}
        if body is not None: hs['Content-Type']='application/json'
        if token: hs['Authorization']='Bearer '+token
        req=Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=hs,method=method)
        try: response=urlopen(req,timeout=20)
        except HTTPError as exc: response=exc
        with response:
            raw=response.read().decode('utf-8')
            try: data=json.loads(raw)
            except ValueError: data=raw
            return {'status':response.status,'json':data,'content_type':response.headers.get('Content-Type'),'allow_origin':response.headers.get('Access-Control-Allow-Origin')}
    def wait(base,path,process):
        end=time.monotonic()+60
        while time.monotonic()<end:
            if process.poll() is not None: raise RuntimeError('Owned service exited: consult startup logs')
            try:
                if request(base,path)['status']==200: return
            except (URLError,TimeoutError,ConnectionError): pass
            time.sleep(.3)
        raise RuntimeError('Owned service startup timeout')
    def start(cmd,cwd,env,name):
        log=(evidence/name).open('w',encoding='utf-8'); logs.append(log)
        p=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        children.append(p); return p
    def stop(p):
        if p.poll() is None:
            p.terminate()
            try: p.wait(timeout=20)
            except subprocess.TimeoutExpired: p.kill();p.wait(timeout=10)
    def record(name,data):
        result['observations'].append({'name':name,**data})
    def pair(name,path,status=200,method='GET',body=None,token=None,headers=None):
        direct=request('http://127.0.0.1:8082',path,method,body,token,headers)
        proxied=request(gateway,'/catalog'+path,method,body,token,headers)
        assert direct['status']==proxied['status']==status,(name,direct,proxied)
        # Spring generates different timestamps per request; the proxy preserves
        # the upstream path, which remains /products (not /catalog/products).
        def stable(value):
            return {k:v for k,v in value.items() if k!='timestamp'} if isinstance(value,dict) else value
        assert stable(direct['json'])==stable(proxied['json']),(name,direct,proxied)
        assert direct['content_type']==proxied['content_type']
        if headers and 'Origin' in headers: assert direct['allow_origin']==proxied['allow_origin']==headers['Origin']
        record(name,{'path':path,'method':method,'direct':direct,'gateway':proxied,'equal_except_timestamp':True})
        return direct['json']
    gateway=f'http://127.0.0.1:{gp}'
    key=secrets.token_bytes(64)
    def jwt(role):
        enc=lambda v:base64.urlsafe_b64encode(v).rstrip(b'=')
        msg=enc(b'{"alg":"HS256","typ":"JWT"}')+b'.'+enc(json.dumps({'sub':'lab5-isolated-test','role':role,'iat':int(time.time()),'exp':int(time.time())+600}).encode())
        return (msg+b'.'+enc(hmac.new(key,msg,hashlib.sha256).digest())).decode()
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1',MSOA_JWT_SECRET=base64.b64encode(key).decode(),MSOA_JWT_ROLE_CLAIM='role',MSOA_JWT_ISSUER='',MSOA_JWT_AUDIENCE='',SPRING_SQL_INIT_MODE='never',SERVER_ADDRESS='127.0.0.1',CATALOG_EVENTS_TOPIC='lab5-http-unused-'+str(uuid.uuid4()))
    java=Path(env['JAVA_HOME'])/'bin/java.exe' if os.name=='nt' and env.get('JAVA_HOME') else 'java'
    py=repo/('.venv/Scripts/python.exe' if os.name=='nt' else '.venv/bin/python')
    jar=service/'target/catalog-service-0.0.1-SNAPSHOT.jar'
    assert jar.is_file()
    try:
        with tempfile.TemporaryDirectory(prefix='lab5-catalog-') as temp:
            db=Path(temp)/'catalog.db'; shutil.copy2(service/'data/demo/catalog-demo.db',db)
            dbhash=hashlib.sha256(db.read_bytes()).hexdigest()
            env['SPRING_DATASOURCE_URL']='jdbc:sqlite:'+str(db)
            gw=start([str(py),'-B','-m','uvicorn','main:app','--host','127.0.0.1','--port',str(gp)],repo/'api-gateway',env,'gateway-startup.log')
            wait(gateway,'/health',gw); result['gateway_pid']=gw.pid
            before=request(gateway,'/catalog/products');assert before['status']==503
            record('unregistered_503',before)
            env['SERVER_PORT']='8082'
            cat=start([str(java),'-jar',str(jar)],service,env,'catalog-8082-startup.log')
            wait('http://127.0.0.1:8082','/products',cat)
            registration=request(gateway,'/registry/register','POST',{'name':'catalog-service','address':'http://127.0.0.1:8082'})
            assert registration['status']==200;record('register_8082',registration)
            record('registry_8082',request(gateway,'/registry/services'))
            products=pair('all_products','/products');result['product_count']=len(products)
            assert len(products)>0
            pair('product_by_id','/products/'+str(products[0]['id']))
            for name,params in [('search_name',{'search':'Laptop'}),('search_description',{'search':products[0]['description'].split()[0]}),('category',{'category':products[0]['category']}),('min_price',{'minPrice':100}),('max_price',{'maxPrice':9000}),('bounds',{'minPrice':100,'maxPrice':9000}),('sort_name_asc',{'sort':'name','direction':'asc'}),('sort_name_desc',{'sort':'name','direction':'desc'}),('sort_price_asc',{'sort':'price','direction':'asc'}),('sort_price_desc',{'sort':'price','direction':'desc'}),('combined',{'search':'Laptop','category':products[0]['category'],'minPrice':0,'maxPrice':999999,'sort':'price','direction':'desc'}),('empty',{'search':'lab5_no_such_product_943'}),('escaped_like',{'search':'%_!'})]:
                rows=pair(name,'/products?'+urlencode(params))
                expected=products[:]
                if 'search' in params: expected=[p for p in expected if str(params['search']).lower() in p['name'].lower() or str(params['search']).lower() in p['description'].lower()]
                if 'category' in params: expected=[p for p in expected if p['category']==params['category']]
                if 'minPrice' in params: expected=[p for p in expected if p['price']>=params['minPrice']]
                if 'maxPrice' in params: expected=[p for p in expected if p['price']<=params['maxPrice']]
                if 'sort' in params: expected.sort(key=lambda p:p[params['sort']].lower() if params['sort']=='name' else p['price'],reverse=params['direction']=='desc')
                assert rows==expected,name
            for name,query in [('negative_price','minPrice=-1'),('inverted_bounds','minPrice=9&maxPrice=2'),('invalid_sort','sort=id'),('invalid_direction','direction=sideways'),('invalid_price','minPrice=nope')]: pair(name,'/products?'+query,400)
            pair('missing_product','/products/999999999',404)
            pair('admin_bearer_forwarded','/products',token=jwt('ADMIN'))
            pair('invalid_bearer_forwarded','/products',401,token='lab5-invalid-test')
            pair('write_without_token','/products',401,'POST',{'name':'refused'})
            pair('user_write_refused','/products',403,'POST',{'name':'refused'},jwt('USER'))
            for origin in ['http://localhost:5173','http://localhost:5174']: pair('cors_'+origin[-4:],'/products',headers={'Origin':origin})
            stop(cat)
            stale=request(gateway,'/catalog/products');assert stale['status']==503;record('old_address_503',stale)
            env['SERVER_PORT']=str(rp)
            relocated=start([str(java),'-jar',str(jar)],service,env,'catalog-relocated-startup.log')
            wait(f'http://127.0.0.1:{rp}','/products',relocated)
            assert gw.poll() is None and gw.pid==result['gateway_pid']
            registration=request(gateway,'/registry/register','POST',{'name':'catalog-service','address':f'http://127.0.0.1:{rp}'})
            assert registration['status']==200;record('register_relocated',registration)
            record('registry_relocated',request(gateway,'/registry/services'))
            final=request(gateway,'/catalog/products');assert final['status']==200 and final['json']==products
            record('relocated_products',final)
            result['gateway_unchanged_pid']=True
            stop(relocated)
            assert hashlib.sha256(db.read_bytes()).hexdigest()==dbhash
            result['temporary_db_unchanged']=True
            result['status']='PASS'
    except Exception as exc:
        result['status']='FAIL';result['error']=str(exc);raise
    finally:
        for p in reversed(children): stop(p)
        for log in logs: log.close()
        result['owned_processes_stopped']=all(p.poll() is not None for p in children)
        (evidence/'http-integration.json').write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding='utf-8')
        print(json.dumps({k:v for k,v in result.items() if k!='observations'},indent=2))

if __name__=='__main__': main()
