"""Generate ONLY new local PostgreSQL password files. Never overwrite existing secrets."""
import argparse,os,secrets
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--directory',type=Path,required=True)
a=p.parse_args();a.directory.mkdir(parents=True,exist_ok=True)
for name in ('admin_password','app_password'):
    path=a.directory/name
    if path.exists():
        print(str(path)+' already exists; preserved')
        continue
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(secrets.token_urlsafe(36))
    print(str(path)+' created (value not displayed)')
