import json,os,urllib.parse,hmac,hashlib,time,threading,calendar,datetime as dt
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import bot as b
def auth(raw):
 p=dict(urllib.parse.parse_qsl(raw,strict_parsing=True));actual=p.pop('hash')
 secret=hmac.digest(b'WebAppData',b.TOKEN.encode(),'sha256')
 msg='\n'.join(k+'='+v for k,v in sorted(p.items())).encode()
 if not hmac.compare_digest(actual,hmac.new(secret,msg,hashlib.sha256).hexdigest()) or not -30<=time.time()-int(p['auth_date'])<=3600:raise PermissionError
 return json.loads(p['user'])
def summary(r):
 slot=b.booking_slot(r['id']);base=b.price(r['svc']);pct=b.reward_pct(r['id'])
 return dict(day=slot['day'] if slot else '',tm=slot['tm'] if slot else None,dur=slot['dur'] if slot else None,price=b.reward_total(base,pct),discount=pct,base_price=base,id=r['id'],name=b.get('nm'+str(r['uid']),'Клиентка') if r['uid'] else r['note'],contact=r['contact'],service=r['svc'],status=r['status'],worker=b.name(r['worker']) if r['worker'] else '',slot=r['slot'],wish=r['wish'],note=r['note'] if r['uid'] else '',username=b.get('user'+str(r['uid']),'') if r['uid'] else (r['contact'][1:] if r['contact'].startswith('@') else ''),rev=r['rev'],client=r['uid'])
def require(ok,msg='Данные изменились. Обнови календарь.'):
 if not ok:raise ValueError(msg)
def getrow(p):
 r=b.order(int(p['id']));require(r and r['rev']==p['rev'] and r['status'] not in ['Отмена','Визит состоялся']);return r
def clean(p,k,n):
 v=p[k].strip();require(0<len(v)<=n and '\n' not in v,'Проверь поля формы.');return v
def length(s):
 return b.length(s)
def page(p):
 off=p.get('offset',0)
 require(type(off) is int and 0<=off<=100000,'Проверь номер страницы.')
 return off
def archive_list(p):
 off=page(p);q=p.get('q','')
 require(isinstance(q,str) and len(q)<=80,'Запрос не длиннее 80 символов.')
 q=q.strip().casefold()
 rows=b.db.execute("""
 WITH last_orders AS (
  SELECT uid,MAX(id) AS oid,COUNT(*) AS total,
         SUM(CASE WHEN status='Визит состоялся' THEN 1 ELSE 0 END) AS visits
  FROM orders WHERE uid>0 GROUP BY uid
  UNION ALL
  SELECT 0,id,1,CASE WHEN status='Визит состоялся' THEN 1 ELSE 0 END
  FROM orders WHERE uid=0 AND svc!='Перерыв'
 ), clients AS (
  SELECT src.uid,src.oid,src.total,src.visits,
         CASE WHEN src.uid>0 THEN COALESCE(NULLIF(json_extract(n.v,'$'),''),'Клиентка') ELSE o.note END AS name,
         COALESCE(json_extract(t.v,'$'),'') AS username,
         o.contact AS contact,c.uid IS NOT NULL AS blocked
  FROM last_orders src JOIN orders o ON o.id=src.oid
  LEFT JOIN kv n ON n.k='nm'||src.uid LEFT JOIN kv t ON t.k='user'||src.uid
  LEFT JOIN client_blocks c ON c.uid=src.uid
  WHERE src.uid=0 OR (src.uid<>? AND src.uid<>?)
 )
 SELECT uid,oid,name,username,visits,total,blocked FROM clients
 WHERE ?='' OR instr(casefold(name),?)>0 OR instr(casefold(username),?)>0 OR instr(casefold(contact),?)>0
 ORDER BY oid DESC LIMIT 21 OFFSET ?
 """,(b.get('owner',0),b.get('mila',0),q,q,q.lstrip('@') or q,q,off)).fetchall()
 return {'clients':[dict(row) for row in rows[:20]],'more':len(rows)>20}
def archive_client(p):
 uid=p.get('uid',0);oid=p.get('oid',0);off=page(p)
 require(type(uid) is int and type(oid) is int and 0<=uid<2**53 and 0<=oid<2**53)
 if uid:
  require(uid not in b.team())
  key,where=uid,'o.uid=?'
 else:
  key,where=oid,"o.id=? AND o.uid=0 AND o.svc!='Перерыв'"
 # where is chosen from the two fixed conditions above; actual IDs are bound.
 rows=b.db.execute("""
 SELECT o.*, rv.rating AS rating, rv.body AS review_body,rv.updated AS review_updated
 FROM orders o LEFT JOIN reviews rv ON rv.oid=o.id
 WHERE """+where+" ORDER BY o.id DESC LIMIT 21 OFFSET ?",(key,off)).fetchall()
 require(rows,'Клиент не найден.')
 latest=rows[0];items=[]
 for r in rows[:20]:
  details=summary(r)
  item={k:details[k] for k in ('id','slot','wish','day','status','price','service','discount')}
  if r['rating'] is not None:item['review']={'rating':r['rating'],'body':r['review_body'],'updated':r['review_updated']}
  items.append(item)
 return {'uid':uid,'oid':oid,'name':b.get('nm'+str(uid),'Клиентка') if uid else latest['note'],
         'username':b.get('user'+str(uid),'') if uid else '', 'contact':latest['contact'],
         'blocked':b.client_blocked(uid) if uid else False,'items':items,'more':len(rows)>20}
def call(user,p):
 u=user['id'];admin=u in b.team();a=p['op'];day=p.get('day') or str(b.today());date=dt.date.fromisoformat(day)
 require(abs((date-b.today()).days)<730)
 if a in ('archive_list','archive_client','client_block'):
  if not admin:raise PermissionError
  if a=='archive_list':return archive_list(p)
  if a=='archive_client':return archive_client(p)
  target=p.get('uid');enabled=p.get('blocked')
  require(type(target) is int and 0<target<2**53 and type(enabled) is bool and target not in b.team())
  require(b.one('SELECT 1 FROM orders WHERE uid=?',target),'Клиент не найден.')
  if enabled:b.db.execute('INSERT OR IGNORE INTO client_blocks VALUES(?,?,?)',(target,u,b.stamp()))
  else:b.db.execute('DELETE FROM client_blocks WHERE uid=?',(target,))
  return {'blocked':enabled,'message':'Запись заблокирована.' if enabled else 'Запись снова доступна.'}
 if a=='review_visit':
  if admin:raise PermissionError
  oid=p.get('id');rating=p.get('rating');body=p.get('body','')
  require(type(oid) is int and 0<oid<2**53)
  require(type(rating) is int and 1<=rating<=5,'Поставь от 1 до 5 звёзд.')
  require(isinstance(body,str) and len(body.strip())<=1000,'Отзыв не длиннее 1000 символов.')
  require(b.one("SELECT 1 FROM orders WHERE id=? AND uid=? AND status='Визит состоялся'",oid,u),'Отзыв можно оставить только о своём состоявшемся визите.')
  result=dict(rating=rating,body=body.strip(),updated=b.stamp())
  insert=b.db.execute("INSERT INTO reviews(oid,rating,body,updated) VALUES(?,?,?,?) ON CONFLICT(oid) DO NOTHING",(oid,rating,result['body'],result['updated']))
  if not insert.rowcount:
   return {'review':dict(b.one('SELECT rating,body,updated FROM reviews WHERE oid=?',oid)), 'already':True}
  return {'review':result,'already':False}
 if a=='watch_booking':
  if admin:raise PermissionError
  if len(b.team())!=2:return {'closed':True}
  row=b.one("SELECT id,rev FROM orders WHERE uid=? AND status NOT IN ('Визит состоялся','Отмена') ORDER BY id DESC LIMIT 1",u)
  return {'active':dict(row) if row else None,'blocked':b.client_blocked(u)}
 if a=='get':
  if not admin and len(b.team())!=2:return {'closed':True}
  result={'admin':admin,'day':day,'today':str(b.today()),'days':{},'slots':[],'orders':[]}
  for n in range(1,calendar.monthrange(date.year,date.month)[1]+1):
   d=str(date.replace(day=n));f=b.open_parts(d)
   result['days'][n]=[len(f),len(b.busy(d)) if admin else 0]
  result['slots']=[{'tm':i['tm'],'dur':i['dur']} for i in b.open_parts(day)]
  if admin:
   start = date-dt.timedelta(days=date.weekday())
   result['week']={}
   for j in range(7):
    key=str(start+dt.timedelta(days=j))
    result['week'][key]=[len(b.open_parts(key)),sum(b.order(x['oid'])['svc']!='Перерыв' for x in b.busy(key))]
   result['schedule']=[' '.join(b.clock(t)+'/'+str(k) for t,k in b.get('wk'+str(i),[])) for i in range(7)]
   result['busy']=[summary(b.order(s['oid'])) for s in b.busy(day)]
   result['orders']=[summary(r) for r in b.db.execute("SELECT * FROM orders WHERE status NOT IN ('Визит состоялся','Отмена') ORDER BY id DESC")]
   for row in result['orders']+result['busy']:row['mine']=b.order(row['id'])['worker']==u
   result['id']=u
  result['name']=user.get('first_name','милая')
  if not admin:
   result['loyalty']=b.loyalty(u)
   result['blocked']=b.client_blocked(u)
   result['mine']=[{k:v for k,v in summary(r).items() if k in ('id','slot','tm','day','dur','service','rev','status','price','discount','base_price')} for r in b.db.execute("SELECT * FROM orders WHERE uid=? AND status!='Отмена' ORDER BY id DESC",(u,))]
   reviews={r['oid']:dict(rating=r['rating'],body=r['body'],updated=r['updated']) for r in
            b.db.execute('SELECT r.* FROM reviews r JOIN orders o ON o.id=r.oid WHERE o.uid=?', (u,))}
   for record in result['mine']:
    if record['id'] in reviews:record['review']=reviews[record['id']]
   result['range']={}
   start=max(date,b.today())
   for j in range(35):
    key=str(start+dt.timedelta(days=j))
    result['range'][key]=[dict(tm=x['tm'],dur=x['dur']) for x in b.open_parts(key,join=True)]
  return result
 if not admin:
  if a in ('request','early','reschedule'):require(not b.client_blocked(u),b.BLOCKED_MESSAGE)
  if a=='early':
   need=int(p['need']);t=int(p['tm']);require(5<=need<=600 and 0<=(date-b.today()).days<=70)
   choices=[]
   for j in range((date-b.today()).days+1):
    key=str(b.today()+dt.timedelta(days=j));b.populate(key)
    for x in b.busy(key):
     if (key<day or x['tm']<t) and b.future(key,x['tm']) and x['dur']>=need:choices.append([key,x['tm']])
   b.setv('early:'+str(u),dict(need=need,look=choices,until=b.now()+86400*72))
   return {'message':'Сообщим, если освободится более раннее время.'}
  if a in ('reschedule','drop','accept'):
   r=getrow(p);require(r['uid']==u);i=r['id']
   if a=='drop':
    b.release(i);b.db.execute("UPDATE orders SET status='Отмена',rev=rev+1 WHERE id=?",(i,));b.setv('early:'+str(u),None)
   elif a=='accept':
    require(r['status']=='Ждём ответа' and r['slot'],'Нет предложенного времени для подтверждения.')
    slot=b.booking_slot(i)
    require(slot and b.future(slot['day'],slot['tm']),'Это время уже прошло. Выберите новое.')
    b.db.execute("UPDATE orders SET status='Подтверждена',rev=rev+1 WHERE id=?",(i,))
   else:
    t=int(p['tm']);slot=next((x for x in b.open_parts(day,join=True) if x['tm']==t),None)
    old=b.booking_slot(i)
    dur=length(r['svc']) or (old['dur'] if old else 90)
    require(slot and slot['dur']>=dur,'Нужно более длинное окно.')
    b.release(i);b.reserve(day,t,dur,i)
    b.db.execute("UPDATE orders SET status='Новая',worker=0,slot=?,rev=rev+1 WHERE id=?",(b.daylabel(day)+' '+b.clock(t)+'–'+b.clock(t+dur),i))
   b.announce(i);return {'message':'Готово'}
  if a!='request' or len(b.team())!=2:raise PermissionError
  require(not b.one("SELECT 1 FROM orders WHERE uid=? AND status NOT IN ('Отмена','Визит состоялся')",u),'Ты уже отправила заявку. Загляни в чат с ботом.')
  t=int(p['tm']);slot=next((x for x in b.open_parts(day,join=True) if x['tm']==t),None);require(slot,'Время уже занято. Выбери другое.')
  contact=clean(p,'contact',75);svc=clean(p,'service',180);note=clean(p,'note',260)
  require(b.valid_selection(svc) and p['ok'] is True,'Проверь выбранные услуги.')
  dur=length(svc) or 90
  require(dur<=slot['dur'],'Для выбранных услуг нужно больше времени.')
  b.setv('user'+str(u),user.get('username',''));b.setv('nm'+str(u),user.get('first_name','Клиентка')[:60]);b.setv(u,{})
  wish=b.daylabel(day)+' '+b.clock(t)+'–'+b.clock(t+dur)
  i=b.db.execute("INSERT INTO orders(uid,created,src,svc,wish,contact,note,status,worker,slot,rev) VALUES(?,?,?,?,?,?,?,'Новая',0,?,1)",(u,b.stamp(),b.get('src'+str(u),'Mini App'),svc,wish,contact,note,wish)).lastrowid
  b.reserve(day,t,dur,i);b.reserve_reward(i,u,svc);b.announce(i)
  return {'message':'Заявка №'+str(i)+' отправлена. Дождись подтверждения в чате. Проверить статус можно через «Мои заявки».'}
 if a in ['off','reset']:b.schedule(u,a+':'+day,'',{})
 elif a=='close':
  b.close_part(day,int(p['tm']))
 elif a in ['week','add']:
  items=[]
  for x in p['times'].split():
   tm,sep,dur=x.partition('/');t=b.minutes(tm);k=int(dur) if sep else 90
   require(5<=k<=600 and t+k<=1440 and not any(t<j+l and t+k>j for j,l in items),'Проверь длительность и пересечения.');items.append((t,k))
  require(len(items)<=20)
  if a=='week':
   idx=int(p['idx']);require(idx in range(7));b.setv('wk'+str(idx),sorted(items));b.setv('version',b.get('version',0)+1)
  else:
   b.populate(day);require(items)
   for t,k in items:
    require(b.fits(day,t,k) and not b.one('SELECT 1 FROM slots WHERE day=? AND tm<? AND tm+dur>?',day,t+k,t),'Уже есть окошко в это время.')
    b.db.execute('INSERT INTO slots VALUES(?,?,?,0,1)',(day,t,k))
   b.setv('special'+day,True)
 elif a=='manual':
  t=b.minutes(p['time']);dur=int(p['dur']);require(b.fits(day,t,dur),'Время уже занято или прошло.')
  who=clean(p,'name',80);svc=clean(p,'service',180);contact=clean(p,'contact',80)
  if b.service_rows(svc):
   require(b.valid_selection(svc) and dur>=length(svc),'Увеличь длительность или проверь услуги.')
  wish=b.daylabel(day)+' '+b.clock(t)+'–'+b.clock(t+dur)
  i=b.db.execute("INSERT INTO orders(uid,created,src,svc,wish,contact,note,status,worker,slot,rev) VALUES(0,?,'Вручную',?,?,?,?,'Подтверждена',?,?,1)",(b.stamp(),svc,wish,contact,who,u,wish)).lastrowid
  b.reserve(day,t,dur,i);b.announce(i)
 elif a in ['take','confirm','cancel','done','message','move']:
  r=getrow(p);i=r['id'];w=r['worker']
  if a=='message':
   require(not b.app_only(),'Переписка через бота выключена. Используйте Telegram клиентки.')
   require(r['uid'] and w==u,'Сначала возьми заявку в работу.')
   b.send(r['uid'],'💬 '+b.name(u)+' · №'+str(i)+'\n'+clean(p,'message',650),b.key('Ответить','msg:'+str(i)+':'+str(r['rev'])))
   return {'message':'Сообщение поставлено в очередь.'}
  if a=='move':
   t=int(p['tm']);s=next((x for x in b.open_parts(day,join=True) if x['tm']==t),None)
   old=b.booking_slot(i);dur=(old['dur'] if old else 0) if not r['uid'] else length(r['svc'])
   dur=dur or (old['dur'] if old else 90)
   require(s and s['dur']>=dur,'Нужно более длинное окно.')
   b.release(i);b.reserve(day,t,dur,i)
   b.db.execute('UPDATE orders SET status=?,slot=?,worker=?,rev=rev+1 WHERE id=?',('Ждём ответа' if r['uid'] else 'Подтверждена',b.daylabel(day)+' '+b.clock(t)+'–'+b.clock(t+dur),u,i))
  else:
   if a=='take':require(not w);status='В работе'
   if a=='confirm':require(r['slot'] and r['status'] in ['Новая','В работе']);status='Подтверждена'
   if a=='cancel':b.release(i);status='Отмена'
   if a=='done':require(r['status']=='Подтверждена');status='Визит состоялся'
   b.db.execute('UPDATE orders SET status=?,worker=?,rev=rev+1 WHERE id=?',(status,u,i))
  b.announce(i)
 else:raise PermissionError
 return {'message':'Готово'}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,n,s,typ='application/json'):
  raw=s.encode();self.send_response(n);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  if self.path.split('?')[0]=='/healthz':return self.reply(200,'{"ok":true}')
  if self.path.split('?')[0]!='/':return self.reply(404,'{}')
  self.reply(200,Path(__file__).with_name('index.html').read_text(),'text/html')
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0))
   if self.path!='/api' or not 1<=n<=16000:raise PermissionError
   p=json.loads(self.rfile.read(n));user=auth(p.pop('auth',''))
   with b.db:
    b.db.execute('BEGIN' if p.get('op') in ('watch_booking','archive_list','archive_client') else 'BEGIN IMMEDIATE');v=call(user,p)
   return self.reply(200,b.dump(v))
  except PermissionError:return self.reply(403,b.dump({'error':'Открой приложение заново через бота.'}))
  except Exception as e:return self.reply(400,b.dump({'error':str(e) if isinstance(e,ValueError) and str(e)[:1].isupper() else 'Проверь данные и обнови календарь.'}))
def start(token,path,botname,*,host='127.0.0.1',port=8765):
 ready=threading.Event()
 def run():
  b.TOKEN=token;b.BOT=botname;b.dbopen(path)
  server=HTTPServer((host,port),Handler);ready.set();server.serve_forever()
 threading.Thread(target=run,daemon=True).start();return ready
