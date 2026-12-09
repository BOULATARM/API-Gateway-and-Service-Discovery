from pathlib import Path
import os,secrets,base64,subprocess,json,xml.etree.ElementTree as ET
service=Path(__file__).resolve().parents[2]
evidence=service/'docs/LAB5-CATALOG/evidence'
evidence.mkdir(parents=True,exist_ok=True)
env=os.environ.copy()
assert env.get('JAVA_HOME'), 'Set JAVA_HOME to a JDK 17 installation first'
env['PATH']=env['JAVA_HOME']+r'\bin;'+env['PATH']
key=base64.b64encode(secrets.token_bytes(64)).decode()
env.update(MSOA_JWT_SECRET=key,CATALOG_SECURITY_TEST_SECRET=key,MSOA_JWT_ROLE_CLAIM='role',MSOA_JWT_ISSUER='',MSOA_JWT_AUDIENCE='',SPRING_DATASOURCE_URL='jdbc:sqlite::memory:',SPRING_SQL_INIT_MODE='never')
with (evidence/'maven-package.txt').open('w',encoding='utf-8') as log:
    proc=subprocess.run([env['COMSPEC'],'/d','/c',r'mvnw.cmd --no-transfer-progress clean package -Dcatalog.kafka.integration.bootstrap=localhost:9092'],cwd=service,env=env,stdout=log,stderr=subprocess.STDOUT)
summary={'exit_code':proc.returncode,'java_home':env['JAVA_HOME'],'suites':[]}
for report in sorted((service/'target/surefire-reports').glob('TEST-*.xml')):
    root=ET.parse(report).getroot()
    summary['suites'].append({k:root.attrib.get(k) for k in ['name','tests','failures','errors','skipped']})
summary['totals']={k:sum(int(s[k]) for s in summary['suites']) for k in ['tests','failures','errors','skipped']}
(evidence/'maven-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,indent=2),flush=True)
raise SystemExit(proc.returncode)
