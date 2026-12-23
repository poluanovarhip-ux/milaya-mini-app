import os,subprocess,re,hashlib,tarfile,shutil,atexit,time,sys,threading,queue
from pathlib import Path
def address(home):
 url=os.environ.get('MILAYA_URL','').strip()
 if url and re.fullmatch(r'https://[A-Za-z0-9.-]+/?',url):return url.rstrip('/')
 target=home/'cloudflared-2026.12.2'
 print('Тестовый адрес Cloudflare. Запросы Mini App проходят через Cloudflare. При перезапуске ссылка изменится.')
 if not target.exists():
  print('Для тестового HTTPS будет загружен cloudflared для Apple Silicon из официального релиза GitHub.')
 if input('Включить временный HTTPS и установить кнопку меню бота? Введи да: ').strip().lower()!='да':return ''
 if not target.exists():
  path=home/'cloudflared.tgz'
  subprocess.run(['/usr/bin/curl','-fSL','--max-time','120','https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-darwin-arm64.tgz','-o',str(path)],check=True)
  if hashlib.sha256(path.read_bytes()).hexdigest()!='9a01239dc2fbdb1af4b7ea7230db612069ae2e6a2ca4466ee70e18b04b7156e3':raise ValueError('Не совпала контрольная сумма.')
  with tarfile.open(path) as a:
   x=next(f for f in a.getmembers() if f.isfile() and Path(f.name).name=='cloudflared')
   temp=home/'cf.tmp'
   with temp.open('wb') as out:shutil.copyfileobj(a.extractfile(x),out)
   temp.chmod(0o700);temp.replace(target)
  path.unlink()
 job=subprocess.Popen([str(target),'tunnel','--url','http://127.0.0.1:8765','--no-autoupdate'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 atexit.register(job.terminate)
 q=queue.Queue()
 def stream():
  for line in job.stdout:
   m=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',line)
   if m:q.put(m.group())
 threading.Thread(target=stream,daemon=True).start()
 try:return q.get(timeout=45)
 except queue.Empty:job.terminate();raise RuntimeError('Не удалось создать временный адрес. Проверь интернет или задай MILAYA_URL.')
