"""Catalog-only Compose validation. Requires the final local image and existing Kafka.
Creates a new private PG volume; never deletes volumes or touches partner services.
Leaves the new Catalog/PG healthy for review. All fixture messages use a unique topic.
"""
from pathlib import Path
import base64,hashlib,hmac,json,os,secrets,socket,subprocess,time,uuid
from urllib.request import Request,urlopen
from urllib.error import HTTPError
W=Path(__file__).resolve().parents[2];D=W/'LAB8_CATALOG/FINALISATION';S=W/'services/catalog-service'
ident=uuid.uuid4().hex[:8];project='catalog-lab8-final-'+ident;topic='catalog-final-'+ident
runtime=W/'runtime-data'/project;runtime.mkdir(parents=True,exist_ok=False)
for name in ('admin_password','app_password'):(runtime/name).write_text(secrets.token_urlsafe(36),encoding='utf-8')
raw=secrets.token_urlsafe(48);key=base64.b64encode(raw.encode()).decode()
with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
env=os.environ.copy();env.update(AUTH_SECRET_KEY='configuration-placeholder',SHIPPING_SECRET_KEY='configuration-placeholder',LAB8_POSTGRES_PASSWORD='configuration-placeholder',RABBITMQ_USER='placeholder',RABBITMQ_PASSWORD='configuration-placeholder',MSOA_JWT_SECRET=key,CATALOG_POSTGRES_ADMIN_PASSWORD_FILE=str(runtime/'admin_password'),CATALOG_POSTGRES_APP_PASSWORD_FILE=str(runtime/'app_password'),CATALOG_HTTP_PORT=str(port),CATALOG_VALIDATION_TOPIC=topic)
# Store only the private runtime settings needed to inspect this isolated project.
(runtime/'.env').write_text('\n'.join(k+'='+v for k,v in env.items() if k in ['AUTH_SECRET_KEY','SHIPPING_SECRET_KEY','LAB8_POSTGRES_PASSWORD','RABBITMQ_USER','RABBITMQ_PASSWORD','MSOA_JWT_SECRET','CATALOG_POSTGRES_ADMIN_PASSWORD_FILE','CATALOG_POSTGRES_APP_PASSWORD_FILE','CATALOG_HTTP_PORT','CATALOG_VALIDATION_TOPIC']),encoding='utf-8')
proof={'project':project,'topic':topic,'url':f'http://127.0.0.1:{port}','private_environment':str(runtime/'.env')}
def run(cmd,check=True,timeout=120):
 r=subprocess.run(cmd,cwd=W,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
 if check and r.returncode:raise RuntimeError(r.stderr[-1600:])
 return r
compose=['docker','compose','-p',project,'-f',str(W/'compose.lab8.yaml'),'-f',str(D/'compose.validation.yaml')]
def cid(service):return run(compose+['ps','-q',service]).stdout.strip()
def health(container):return run(['docker','inspect',container,'--format','{{.State.Health.Status}}']).stdout.strip()
def wait(service):
 end=time.monotonic()+100
 while time.monotonic()<end:
  container=cid(service)
  if container and health(container)=='healthy':return container
  time.sleep(1)
 raise RuntimeError(service+' did not become healthy; inspect only this project')
def sql(query):
 shell='export PGPASSWORD="$(cat /run/secrets/catalog_app_password)"; exec psql -X -w -h 127.0.0.1 -U catalog_app -d catalog_db -v ON_ERROR_STOP=1 -At'
 r=subprocess.run(['docker','exec','-i',cid('catalog-postgres'),'sh','-ec',shell],input=query,capture_output=True,text=True,encoding='utf-8',timeout=30)
 if r.returncode:raise RuntimeError(r.stderr)
 return r.stdout.strip()
def request(path,method='GET',body=None,token=None,base=None):
 headers={}
 if body is not None:headers['Content-Type']='application/json'
 if token:headers['Authorization']='Bearer '+token
 req=Request((base or proof['url'])+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
 try:
  with urlopen(req,timeout=20) as res:return res.status,json.loads(res.read() or b'null')
 except HTTPError as e:return e.code,json.loads(e.read() or b'null')
def token(role):
 b64=lambda b:base64.urlsafe_b64encode(b).rstrip(b'=')
 data=b64(b'{"alg":"HS256","typ":"JWT"}')+b'.'+b64(json.dumps({'sub':'isolated-c07','role':role,'exp':int(time.time())+600}).encode())
 return (data+b'.'+b64(hmac.new(raw.encode(),data,hashlib.sha256).digest())).decode()
try:
 current=json.loads(run(['docker','compose','-f','compose.lab8.yaml','config','--format','json']).stdout)
 baseline=json.loads((D/'compose-partners-before.json').read_text(encoding='utf-8'))
 proof['partner_services_unchanged']=all(current['services'][name]==value for name,value in baseline['services'].items())
 assert proof['partner_services_unchanged']
 proof['compose_config_exit_code']=run(compose+['config','--quiet']).returncode
 run(['docker','exec','lab6-catalog-it-20131415-kafka-1','/opt/kafka/bin/kafka-topics.sh','--bootstrap-server','kafka:9092','--create','--topic',topic,'--partitions','1','--replication-factor','1','--config','retention.ms=3600000'])
 proof['up_stdout']=run(compose+['up','-d','--no-deps','--no-build','catalog-postgres','catalog-service']).stdout
 pg=wait('catalog-postgres');app=wait('catalog-service')
 # Connect only our new app, using no conflicting catalog-service DNS alias on the historical network.
 run(['docker','network','connect','--alias','catalog-validation-'+ident,'lab6-catalog-it-20131415_dsbd-network',app])
 inspect=json.loads(run(['docker','inspect',app]).stdout)[0]
 proof['kafka_network_aliases']=inspect['NetworkSettings']['Networks']['lab6-catalog-it-20131415_dsbd-network']['Aliases']
 assert 'catalog-service' not in proof['kafka_network_aliases']
 code,rows=request('/products');assert code==200 and len(rows)==6
 source=json.loads((D/'PREUVES_FINALES.json').read_text(encoding='utf-8'))['migrated_before']
 assert rows==source
 proof['seed_comparison']='MATCH six C03 products, all attributes and IDs'
 proof['database_version']=sql('SELECT version();');proof['app_privileges']=sql("SELECT current_user,rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user;")
 assert proof['app_privileges']=='catalog_app|f|f|f'
 proof['sequence_initial']=sql('SELECT last_value,is_called FROM catalog.products_id_seq;');assert proof['sequence_initial']=='7|f'
 admin=token('ADMIN');user=token('USER');fixture={'name':'C07 fixture','category':'Recipe','price':12.3456}
 assert request('/products','POST',fixture)[0]==401
 assert request('/products','POST',fixture,user)[0]==403
 code,created=request('/products','POST',fixture,admin);assert code==201 and created['id']==7
 fixture['name']='C07 updated'
 code,updated=request('/products/7','PUT',fixture,admin);assert code==200
 assert request('/products/7','DELETE',None,admin)[0]==204
 consumer=run(['docker','exec','lab6-catalog-it-20131415-kafka-1','/opt/kafka/bin/kafka-console-consumer.sh','--bootstrap-server','kafka:9092','--topic',topic,'--from-beginning','--max-messages','3','--timeout-ms','15000','--property','print.key=true','--property','key.separator=\t'],timeout=35)
 records=[line.split('\t',1) for line in consumer.stdout.splitlines() if '\t' in line]
 assert len(records)==3 and all(k=='7' for k,v in records)
 events=[json.loads(v) for k,v in records];assert [e['eventType'] for e in events]==['ProductCreated','ProductUpdated','ProductDeleted']
 assert len({e['eventId'] for e in events})==3
 assert events[0]['data']=={'before':None,'after':created}
 assert events[1]['data']=={'before':created,'after':updated}
 assert events[2]['data']=={'before':updated,'after':None}
 proof['events']=events;proof['expected_events']=3;proof['consumed_events']=3
 assert request('/products')[1]==source
 sql("CREATE TABLE catalog.c07_persistence_probe(id integer PRIMARY KEY); INSERT INTO catalog.c07_persistence_probe VALUES(707);")
 run(compose+['restart','catalog-postgres']);wait('catalog-postgres')
 assert sql('SELECT id FROM catalog.c07_persistence_probe;')=='707'
 run(compose+['up','-d','--no-deps','--no-build','--force-recreate','catalog-service']);app=wait('catalog-service')
 run(['docker','network','connect','--alias','catalog-validation-'+ident,'lab6-catalog-it-20131415_dsbd-network',app])
 assert request('/products')[1]==source
 sql('DROP TABLE catalog.c07_persistence_probe;')
 proof['persistence']='Witness preserved after own PostgreSQL restart; six products intact after own Catalog container recreation; only witness table removed.'
 proof['sequence_final']=sql('SELECT last_value,is_called FROM catalog.products_id_seq;')
 proof['gateway_read']=dict(zip(['status','body'],request('/catalog/products',base='http://127.0.0.1:18190')))
 proof['gateway_registry']=dict(zip(['status','body'],request('/registry/services',base='http://127.0.0.1:18190')))
 proof['auth_runtime']='NOT TESTED: no Auth service running; no partner started or modified.'
 proof['containers']={'catalog':app,'postgres':cid('catalog-postgres')}
 proof['health']={name:health(value) for name,value in proof['containers'].items()}
 proof['volume']=next(m['Name'] for m in json.loads(run(['docker','inspect',cid('catalog-postgres')]).stdout)[0]['Mounts'] if m['Type']=='volume' and m['Destination']=='/var/lib/postgresql/data')
 proof['image']=run(['docker','image','inspect','catalog-service:lab8-postgresql','--format','{{.Id}}']).stdout.strip()
 proof['status']='SUCCESS'
finally:
 # Delete only the newly created recipe topic, never historical topics/volumes.
 result=run(['docker','exec','lab6-catalog-it-20131415-kafka-1','/opt/kafka/bin/kafka-topics.sh','--bootstrap-server','kafka:9092','--delete','--topic',topic],False)
 proof['topic_cleanup_exit_code']=result.returncode
 (D/'PREUVES_COMPOSE.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:proof[k] for k in ['status','url','image','health','volume','persistence','gateway_read','auth_runtime']},ensure_ascii=False,indent=2))
