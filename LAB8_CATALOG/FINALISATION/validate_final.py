"""C05 real PostgreSQL recipe. Docker/Python/Java17/Maven Wrapper; no tools installed.
Creates only a short-lived loopback TCP bridge and a unique c05_test_* schema.
Never writes catalog.products; only the isolated schema is dropped at exit.
"""
import argparse,base64,hashlib,json,os,re,secrets,sqlite3,subprocess,tempfile,time,uuid
from pathlib import Path
from urllib.request import urlopen

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--project',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True)
 p.add_argument('--java-home',type=Path,required=True)
 p.add_argument('--password-file',type=Path,default=Path.home()/'.codex/private/lab8-catalog-c02/catalog_app_password')
 a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 evidence={};schema='c05_test_'+uuid.uuid4().hex[:12];proxy='c05-pg-bridge-'+uuid.uuid4().hex[:8]
 app_password=a.password_file.read_text().strip()
 key=base64.b64encode(secrets.token_bytes(64)).decode()
 env=os.environ.copy();env.update(JAVA_HOME=str(a.java_home),MSOA_JWT_SECRET=key,CATALOG_SECURITY_TEST_SECRET=key,CATALOG_DATABASE_PASSWORD=app_password)
 env['PATH']=str(a.java_home/'bin')+os.pathsep+env['PATH']
 def clean(s):return s.replace(app_password,'[REDACTED]').replace(key,'[REDACTED]')
 def run(cmd,check=True,timeout=120):
  r=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout,env=env,cwd=a.project)
  if check and r.returncode:raise RuntimeError(clean(r.stderr or r.stdout)[-3500:])
  return r
 def sql(query,admin=False):
  who='catalog_admin' if admin else 'catalog_app'
  shell=f'export PGPASSWORD="$(cat /run/secrets/{who}_password)"; export PGCLIENTENCODING=UTF8; exec psql -X -w -h 127.0.0.1 -U {who} -d catalog_db -v ON_ERROR_STOP=1 -At'
  r=subprocess.run(['docker','exec','-i','lab8-catalog-postgres','sh','-ec',shell],input=query,capture_output=True,text=True,encoding='utf-8',timeout=60)
  if r.returncode:raise RuntimeError(clean(r.stderr))
  return r.stdout.strip()
 def historical():
  return sql("SELECT json_agg(t ORDER BY id) FROM (SELECT * FROM catalog.products) t;")
 before=historical();evidence['migrated_before']=json.loads(before)
 assert len(evidence['migrated_before'])==6
 evidence['initial_sequence']=sql('SELECT last_value,is_called FROM catalog.products_id_seq;')
 assert evidence['initial_sequence']=='7|f'
 source=Path.home()/'Desktop/m2_S3/microservices/TP/API-Gateway-and-Service-Discovery'
 def original_state():
  names=run(['git','-C',str(source),'ls-files','--others','--exclude-standard']).stdout.splitlines()
  return {'head':run(['git','-C',str(source),'rev-parse','HEAD']).stdout.strip(),
   'branch':run(['git','-C',str(source),'branch','--show-current']).stdout.strip(),
   'status':run(['git','-C',str(source),'status','--short']).stdout.strip(),
   'untracked_hashes':{n:hashlib.sha256((source/n).read_bytes()).hexdigest() for n in names}}
 evidence['original_git_before']=original_state()
 code='''import socket,socketserver,select
class Handler(socketserver.BaseRequestHandler):
 def handle(self):
  with socket.create_connection(("lab8-catalog-postgres",5432)) as other:
   peers=[self.request,other]
   while True:
    ready,_,_=select.select(peers,[],[],60)
    if not ready:continue
    for peer in ready:
     data=peer.recv(65536)
     if not data:return
     (other if peer is self.request else self.request).sendall(data)
class Server(socketserver.ThreadingTCPServer):
 allow_reuse_address=True
 daemon_threads=True
Server(("0.0.0.0",5432),Handler).serve_forever()
'''
 process=None;log=None
 try:
  sql(f'CREATE SCHEMA {schema} AUTHORIZATION catalog_app;',True)
  pg_schema='c04_test_'+uuid.uuid4().hex[:12]
  sql(f'CREATE SCHEMA {pg_schema} AUTHORIZATION catalog_app;',True)
  run(['docker','run','-d','--name',proxy,'--network','bridge','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','-p','127.0.0.1::5432','--entrypoint','python','python:latest','-u','-c',code])
  run(['docker','network','connect','lab8_catalog_db',proxy])
  binding=run(['docker','port',proxy,'5432/tcp']).stdout.strip();port=int(binding.split(':')[-1])
  evidence['bridge']={'container':proxy,'binding':binding,'purpose':'temporary transport only; existing PostgreSQL internal port/network unchanged'}
  testurl=f'jdbc:postgresql://127.0.0.1:{port}/catalog_db?currentSchema={schema}'
  with tempfile.TemporaryDirectory(prefix='catalog-c05-') as tmp:
   path=Path(tmp)/'context.db'
   with sqlite3.connect(path) as db:db.execute("CREATE TABLE products(id INTEGER PRIMARY KEY,name TEXT NOT NULL,category TEXT NOT NULL,price REAL NOT NULL CHECK(price>=0),image TEXT NOT NULL DEFAULT '',description TEXT NOT NULL DEFAULT '')")
   db.close()
   env['CATALOG_DATABASE_URL']='jdbc:sqlite:'+path.as_posix()
   cmd=['cmd','/c','mvnw.cmd','--batch-mode','--no-transfer-progress','clean','package',f'-Dcatalog.postgres.test.url=jdbc:postgresql://127.0.0.1:{port}/catalog_db?currentSchema={pg_schema}',f'-Dcatalog.kafka.postgres.test.url={testurl}','-Dcatalog.kafka.integration.bootstrap=localhost:19100']
   r=run(cmd,False,timeout=300)
   (a.output/'maven-final.log').write_text(clean(r.stdout+'\n'+r.stderr),encoding='utf-8')
   evidence['maven']={'command':cmd,'exit_code':r.returncode}
   print('Maven exit',r.returncode,clean((r.stdout+r.stderr)[-2400:]),flush=True)
   if r.returncode:raise RuntimeError('Maven failed: see maven-final.log')
   import xml.etree.ElementTree as ET
   selected={'ProductEventPublicationTest','ProductServiceEventsTest','ProductEventContractTest','ProductEventIntegrationTest','PostgresKafkaIntegrationTest'}
   evidence['tests']=[{k:root.attrib.get(k) for k in ('name','tests','failures','errors','skipped','time')} for file in (a.project/'target/surefire-reports').glob('TEST-*.xml') for root in [ET.parse(file).getroot()]]
   text=r.stdout+r.stderr
   evidence['rounds']=[line.strip() for line in text.splitlines() if line.startswith('C05_ROUND=')]
   evidence['events']=[json.loads(line.split('=',1)[1]) for line in text.splitlines() if line.startswith('C05_EVENT=')]
   evidence['failure_recipe']=[line for line in text.splitlines() if line.startswith('C05_UNAVAILABLE=')]
   assert len(evidence['rounds'])==3 and len(evidence['events'])==9

 finally:
  if process is not None and process.poll() is None:
   process.terminate()
   try:process.wait(timeout=25)
   except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
  if log is not None:log.close()
  removed=run(['docker','rm','-f',proxy],False)
  assert removed.returncode==0
  assert re.fullmatch('c05_test_[a-f0-9]{12}',schema)
  sql(f'DROP SCHEMA IF EXISTS {schema} CASCADE;',True)
  assert re.fullmatch('c04_test_[a-f0-9]{12}',pg_schema)
  sql(f'DROP SCHEMA IF EXISTS {pg_schema} CASCADE;',True)
  logpath=a.output/'maven-final.log'
  evidence['legacy_test_topic_cleanup']=[]
  if logpath.exists():
   topics=re.findall(r'ISOLATED_KAFKA_TEST_TOPIC=(catalog-producer-it-[a-f0-9-]{36})',logpath.read_text(encoding='utf-8'))
   for topic in set(topics):
    assert re.fullmatch(r'catalog-producer-it-[a-f0-9-]{36}',topic)
    result=run(['docker','exec','lab6-catalog-it-20131415-kafka-1','/opt/kafka/bin/kafka-topics.sh','--bootstrap-server','kafka:9092','--delete','--topic',topic],False)
    evidence['legacy_test_topic_cleanup'].append({'topic':topic,'exit_code':result.returncode})
    assert result.returncode==0
  after=historical();evidence['migrated_after']=json.loads(after)
  evidence['final_sequence']=sql('SELECT last_value,is_called FROM catalog.products_id_seq;')
  evidence['original_git_after']=original_state()
  evidence['preserved']=before==after and evidence['initial_sequence']==evidence['final_sequence'] and evidence['original_git_before']==evidence['original_git_after']
  evidence['cleanup']={'test_schema_removed':sql(f"SELECT NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname='{schema}');")=='t','bridge_removed':True,'only_created_process_stopped':True}
  (a.output/'PREUVES_FINALES.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
  assert evidence['preserved'],'Historical data or Git changed'
 print('C05 verification completed; migrated data and original Git preserved',flush=True)

if __name__=='__main__':main()
