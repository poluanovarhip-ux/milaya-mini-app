"""Милая — private-chat booking bot. Python 3.10+, standard library."""
import os, json, sqlite3, secrets, time, urllib.request, urllib.error, getpass, re, sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
HOME=Path.home()/'Library'/'Application Support'/'MilayaBot'
APP_URL=''
def app_only():return os.environ.get('MILAYA_CLOUD')=='1'
catalogue=json.loads(Path(__file__).with_name('catalogue.json').read_text())
services=[v[0] for v in catalogue[:5]]+['Хочу совет мастера']
def service_rows(s):
 parts=set(s.split(' + '))
 return [r for r in catalogue if r[0] in parts]
def price(s):
 prices=[r[2] for r in service_rows(s) if r[2] is not None]
 return sum(prices) if prices else None
def length(s):return sum(r[1] for r in service_rows(s))
def valid_selection(s):
 parts=s.split(' + ')
 if len(set(parts))!=len(parts):return False
 if parts==['Хочу совет мастера']:return True
 indices={r[0]:i for i,r in enumerate(catalogue)}
 if not all(name in indices for name in parts):return False
 chosen={indices[name] for name in parts}
 return bool(chosen.intersection(range(5))) and len(chosen.intersection({0,1,2}))<=1 and len(chosen.intersection({3,4}))<=1
def has_unpriced(s):
 prices={r[0]:r[2] for r in catalogue}
 return any(prices.get(part) is None for part in s.split(' + '))
addr='Молодечно, ул. Будавников, 15А, 1 этаж'
phone='+375 25 976 15 86'
def now():return int(time.time())
def stamp():return datetime.now(timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M')
def dump(o):return json.dumps(o,ensure_ascii=False)
def key(label,data):return [{'text':label,'callback_data':data}]
def dbopen(path):
 global db
 db=sqlite3.connect(path)
 db.row_factory=sqlite3.Row
 db.create_function('casefold',1,lambda value:str(value or '').casefold())
 db.executescript("""
 CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT);
 CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER,created TEXT,src TEXT,svc TEXT,wish TEXT,contact TEXT,note TEXT,status TEXT,worker INTEGER,slot TEXT,rev INTEGER);
 CREATE TABLE IF NOT EXISTS loyalty_rewards(oid INTEGER PRIMARY KEY,pct INTEGER NOT NULL);
 CREATE INDEX IF NOT EXISTS orders_by_client ON orders(uid,id);
 CREATE TABLE IF NOT EXISTS client_blocks(uid INTEGER PRIMARY KEY, actor INTEGER NOT NULL, created TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS reviews(oid INTEGER PRIMARY KEY, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), body TEXT NOT NULL, updated TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY,uid INTEGER,body TEXT,tries INTEGER DEFAULT 0,due INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS slots(day TEXT,tm INTEGER,dur INTEGER,oid INTEGER,auto INTEGER, PRIMARY KEY(day,tm));
 CREATE TABLE IF NOT EXISTS sync(oid INTEGER PRIMARY KEY);
 CREATE TABLE IF NOT EXISTS reservations(oid INTEGER PRIMARY KEY,day TEXT NOT NULL,tm INTEGER NOT NULL,dur INTEGER NOT NULL);
 CREATE INDEX IF NOT EXISTS reservations_by_day ON reservations(day,tm);
 CREATE VIEW IF NOT EXISTS booked_slots AS
  SELECT day,tm,dur,oid FROM slots WHERE oid>0
  UNION ALL SELECT day,tm,dur,oid FROM reservations;
 """)
def one(sql,*args):return db.execute(sql,args).fetchone()
def setv(k,v):db.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(str(k),dump(v)))
def get(k,d=None):
 r=one('SELECT v FROM kv WHERE k=?',str(k))
 return json.loads(r[0]) if r else d
def send(u,s,*rows,reply_markup=None):
 if not u:return
 p={'chat_id':u,'text':s}
 if reply_markup:p['reply_markup']=reply_markup
 elif rows:p['reply_markup']={'inline_keyboard':rows}
 db.execute('INSERT INTO queue(uid,body) VALUES(?,?)',(u,dump(p)))
def team():return [v for v in (get('owner'),get('mila')) if v]
def name(u):return 'Мила' if u==get('mila') else 'Администратор'
def link(param=''):return 'https://t.me/'+BOT+('?start='+param if param else '')
def order(i):return one('SELECT * FROM orders WHERE id=?',i)
LOYALTY_GOAL,LOYALTY_PCT=6,20
def reward_pct(oid):
 row=one('SELECT pct FROM loyalty_rewards WHERE oid=?',oid)
 return row['pct'] if row else 0
def loyalty(uid):
 since=one("SELECT MAX(o.id) FROM orders o JOIN loyalty_rewards l ON l.oid=o.id WHERE o.uid=? AND o.status='Визит состоялся'",uid)[0] or 0
 qualified=one("SELECT COUNT(*) FROM orders WHERE uid=? AND status='Визит состоялся' AND id>?",uid,since)[0]
 reserved=bool(one("SELECT 1 FROM orders o JOIN loyalty_rewards l ON l.oid=o.id WHERE o.uid=? AND o.status NOT IN ('Визит состоялся','Отмена')",uid))
 return dict(count=min(qualified,LOYALTY_GOAL),goal=LOYALTY_GOAL,percent=LOYALTY_PCT,ready=qualified>=LOYALTY_GOAL and not reserved,reserved=reserved)
def reserve_reward(oid,uid,svc):
 if uid and price(svc) is not None and loyalty(uid)['ready']:
  db.execute('INSERT INTO loyalty_rewards (oid,pct) VALUES(?,?)',(oid,LOYALTY_PCT))
def reward_total(base,pct):
 if base is None or not pct:return base
 return round(base*(100-pct)/100,2)
def rubles(value):return ('%g'%value).replace('.',',')
BLOCKED_MESSAGE='Онлайн-запись недоступна для твоего аккаунта.'
def client_blocked(uid):
 return bool(one('SELECT 1 FROM client_blocks WHERE uid=?',uid))
def home(u):
 setv(u,{})
 if u in team():
  if app_only() and not get('compact_menu:'+str(u)):
   send(u,'Мини-приложение доступно через «Записаться» рядом с полем сообщения.',reply_markup={'remove_keyboard':True})
   setv('compact_menu:'+str(u),True)
  rows=[key('🗓 Календарь','cal'),key('Сегодня','day:'+str(today())+':'),key('Недельный график','week'),key('💌 Открытые заявки','list'),key('📊 Сводка','stats')]
  if u==get('owner'):rows.append(key('Мила подключена · отключить' if get('mila') else '🎀 Подключить Милу','pair'))
  send(u,'🎀 Милая  /  '+name(u)+'\nОткрой Mini App кнопкой «Милая» рядом с полем сообщения.\n\n'+('Оба чата подключены.' if get('mila') else 'Сначала подключи Милу. Приём заявок пока закрыт.')+'\n\nСсылка для Instagram\n'+link('instagram')+'\nДля сторис\n'+link('stories'),*rows)
 elif app_only():
  text='Привет, милая! 🎀\nВыбери услугу, посмотри цены и найди удобное окошко в приложении. Мила подтвердит запись.\n\n'+addr
  if APP_URL:send(u,text+'\n\nЧтобы открыть приложение, нажми «Записаться» рядом с полем сообщения.',reply_markup={'remove_keyboard':True})
  else:send(u,'Онлайн-запись пока не открыта. '+phone,reply_markup={'remove_keyboard':True})
 else:
  send(u,'Привет, милая! 🎀\n\nОткрой календарь кнопкой «Милая» внизу чата или оставь заявку здесь. Выбери услугу, расскажи, когда удобно, а мы предложим точное время.\n\n'+addr,key('💅 Хочу записаться','new'),key('Мои заявки','list'),key('Адрес и контакты','info'))
def card(u,r):
 if not u:return
 i=str(r['id']);staff=u in team();w=r['worker']
 if not staff and r['uid']!=u:return
 s='💌 Заявка №'+i+'  ·  '+r['status']+'\n'+r['svc']+'\nКогда удобно: '+r['wish']+'\nПожелания: '+r['note']
 base=price(r['svc']);pct=reward_pct(r['id'])
 if base is not None:
  s+='\nБазовая стоимость: '+rubles(base)+' р.'
  if pct:s+='\nБонус −'+str(pct)+'% · к оплате по прайсу '+rubles(reward_total(base,pct))+' р.'
  if has_unpriced(r['svc']):s+=' Дополнения согласуем отдельно.'
 if staff:s+='\nКонтакт: '+r['contact']+'\n'+r['created']+' · '+r['src']
 if w:s+='\nВедёт: '+name(w)
 if r['uid']==0:s=s.replace('Пожелания:','Клиентка:')
 if staff and r['uid']:s+='\nКлиентка: '+get('nm'+str(r['uid']),'Клиентка')
 if r['slot']:s+='\nВремя: '+r['slot']
 rows=[];suffix=':'+i+':'+str(r['rev'])
 def btn(label,a):rows.append(key(label,a+suffix))
 if r['status'] not in ['Отмена','Визит состоялся']:
  if staff:
   if not w:btn('🙋 Беру','take')
   elif w==u:
    rows.append(key('📅 Выбрать время' if not r['slot'] else '📅 Перенести','month:'+str(today())[:7]+':'+i+'.'+str(r['rev'])))
    if r['uid'] and not app_only():btn('Написать через бота','msg')
    if r['status']=='Подтверждена':btn('Визит состоялся','done')
    if r['uid'] and not r['slot']:btn('Вернуть в общую очередь','free')
    btn('Отменить заявку','cancel')
   user=get('user'+str(r['uid']),'') if r['uid'] else r['contact'].lstrip('@') if r['contact'].startswith('@') else ''
   if re.fullmatch('[a-zA-Z0-9_]{5,32}',user):rows.append([{'text':'↗ Написать в Telegram','url':'https://t.me/'+user}])
   elif r['uid']:rows.append([{'text':'↗ Профиль клиентки','url':'tg://user?id='+str(r['uid'])}])
  elif not app_only():
   if r['status']=='Ждём ответа':
    btn('🤍 Подходит, подтверждаю','yes');btn('Другое время','other')
   if w:btn('Ответить','msg')
   btn('Отменить заявку','cancel')
 if r['status']=='Подтверждена':s+='\n📍 '+addr
 if not staff and app_only() and APP_URL:rows.append([{'text':'💅 Открыть запись','web_app':{'url':APP_URL+'/'}}])
 send(u,s,*rows)
def announce(i):
 r=order(i)
 for u in team()+[r['uid']]:card(u,r)
 if get('sheet'):db.execute('INSERT OR IGNORE INTO sync VALUES(?)',(i,))
def review(u,d):
 setv(u,dict(d,step='review'))
 send(u,'Проверь, милая 🎀\n\n'+d['svc']+'\n'+d['wish']+'\n'+d['note']+'\n'+d['contact']+'\n\nПри отправке данные получат Мила и администратор для связи по заявке. Время согласуем отдельно.',key('Всё верно, отправить','send:'+d['nonce']),key('Заполнить заново','new'),key('Отмена','home'))
def handle(u,text='',a='',username=''):
 d=get(u,{});step=d.get('step');staff=u in team()
 text=text.strip()
 setv('user'+str(u),username)
 if staff and (a=='week' or a.startswith(('week:','off:','reset:')) or (not a and step=='weekly' and text and not text.startswith('/'))):return schedule(u,a,text,d)
 if staff and (a in ('cal','noop') or a.startswith(('month:','day:','open:','manual:','pick:','close:','book:')) or (not a and step in ('opening','manualtime','manualdata') and text and not text.startswith('/'))):return agenda(u,a,text,d)
 if text.startswith('/start'):
  param=text.partition(' ')[2]
  if os.environ.get('MILAYA_CLOUD')=='1' and not get('owner') and not staff:
   setup=os.environ.get('MILAYA_SETUP_KEY','')
   if re.fullmatch(r'[A-Za-z0-9_-]{24,48}',setup) and secrets.compare_digest(param.encode(),('o_'+setup).encode()):
    setv('owner',u);return home(u)
  for role in ['owner','mila']:
   tok=get('invite'+role)
   if tok and tok[0]==param and tok[1]>now() and not get(role) and not staff:
    setv('invite'+role,None)
    if role=='owner':setv('owner',u);return home(u)
    setv('pending',[u,now()+900])
    send(get('owner'),'Это Мила? Сверьте номер чата с ней лично.\nID '+str(u)+'  '+('@'+username if username else ''),key('Да, подключить','approve:'+str(u)),key('Нет','deny'))
    return send(u,'Попроси администратора подтвердить твой ID '+str(u)+'.')
  if param in ['instagram','stories','reels','card','partner']:setv('src'+str(u),param)
  return home(u)
 if not staff and app_only():
  if a or text in ['/menu','/cancel']:return home(u)
  return
 if a=='home' or text in ['/menu','/cancel']:return home(u)
 if a=='info':return send(u,addr+'\n'+phone+'\n@milaya_stu.dio',key('Назад','home'))
 if staff and u==get('owner'):
  if a=='pair':
   if get('mila'):return send(u,'После отключения приём заявок остановится. Сначала завершите открытые записи.',key('Отключить','unlink'),key('Назад','home'))
   token='m_'+secrets.token_urlsafe(18);setv('invitemila',[token,now()+900]);setv('pending',None)
   return send(u,'Перешли только Миле. Ссылка действует 15 минут. После её запуска подтверди подключение.\n'+link(token))
  if a=='unlink':
   if one("SELECT 1 FROM orders WHERE status NOT IN ('Визит состоялся','Отмена')"):return send(u,'Остались открытые заявки.')
   old=get('mila');db.execute('DELETE FROM queue WHERE uid=?',(old,));setv('mila',None);return home(u)
  if a=='deny':setv('pending',None);return home(u)
  if a.startswith('approve:'):
   p=get('pending')
   if p and p[1]>now() and str(p[0])==a.split(':')[1] and not get('mila'):
    setv('mila',p[0]);setv('pending',None);home(p[0]);return home(u)
   return send(u,'Ссылка истекла. Создай новую через /menu.')
 if staff and a=='stats':
  return send(u,'За всё время\n'+'\n'.join(f'{r[0]}: {r[1]}' for r in db.execute('SELECT status,count(*) FROM orders GROUP BY status'))+'\n\nИсточники\n'+'\n'.join(f'{r[0]}: {r[1]}' for r in db.execute('SELECT src,count(*) FROM orders GROUP BY src')),key('Меню','home'))
 if a=='list' or a.startswith('list:'):
  offset=int(a.split(':')[1]) if ':' in a else 0
  rr=list(db.execute("SELECT * FROM orders WHERE status NOT IN ('Визит состоялся','Отмена') AND (? OR uid=?) ORDER BY id DESC LIMIT 6 OFFSET ?",(staff,u,offset)))
  for r in rr[:5]:card(u,r)
  return send(u,'Ещё заявки' if len(rr)>5 else ('Все открытые заявки выше.' if rr else 'Открытых заявок нет.'),key('Дальше','list:'+str(offset+5)) if len(rr)>5 else key('Меню','home'))
 if not staff:
  if (a=='new' or a.startswith('send:')) and client_blocked(u):return send(u,BLOCKED_MESSAGE)
  if a=='new':
   if len(team())!=2:return send(u,'Онлайн-запись пока закрыта. Позвони нам 🤍 '+phone)
   if one("SELECT 1 FROM orders WHERE uid=? AND status NOT IN ('Визит состоялся','Отмена')",u):return send(u,'У тебя уже есть заявка.',key('Посмотреть','list'))
   setv(u,{'step':'service','nonce':secrets.token_hex(5)})
   return send(u,'Что сделаем? ✨',*[key(s+(' · '+str(price(s))+' р.' if price(s) else ''),'svc:'+str(i)) for i,s in enumerate(services)])
  if step=='service' and a.startswith('svc:'):
   setv(u,dict(d,svc=services[int(a[-1])],step='wish'));return send(u,'В какой день и во сколько удобно? Можно несколько вариантов. Например, «в пятницу после 17».')
  if step=='wish' and text and not a:
   if len(text)>160:return send(u,'Напиши покороче, до 160 символов.')
   setv(u,dict(d,wish=text,step='note'));return send(u,'Есть покрытие, нужен ремонт или хочется особенный дизайн? Расскажи в двух словах.',key('Без пожеланий','skip'))
  if step=='note' and (a=='skip' or (text and not a)):
   if len(text)>350:return send(u,'До 350 символов, пожалуйста.')
   setv(u,dict(d,note=text or 'Без пожеланий',step='contact'));return send(u,'Как с тобой связаться? Можешь оставить телефон или продолжить здесь, без номера.',key('Только в этом чате','here'))
  if step=='contact' and (a=='here' or (text and not a)):
   if text and not re.fullmatch(r'\+?\d{7,15}',re.sub(r'[ ()-]','',text)):return send(u,'Проверь номер или выбери чат.',key('Только в чате','here'))
   return review(u,dict(d,contact=text or 'Через бота'))
  if a.startswith('send:'):
   if step!='review' or a!='send:'+d['nonce']:return send(u,'Проверь свои заявки.',key('Мои заявки','list'))
   if len(team())!=2:return send(u,'Заявки временно закрыты. '+phone)
   if one("SELECT 1 FROM orders WHERE uid=? AND status NOT IN ('Отмена','Визит состоялся')",u):return send(u,'У тебя уже есть заявка.',key('Посмотреть','list'))
   i=db.execute("INSERT INTO orders(uid,created,src,svc,wish,contact,note,status,worker,slot,rev) VALUES(?,?,?,?,?,?,?,'Новая',0,'',1)",(u,stamp(),get('src'+str(u),'telegram'),d['svc'],d['wish'],d['contact'],d['note'])).lastrowid
   reserve_reward(i,u,d['svc'])
   setv(u,{});send(u,'Спасибо, милая! 🤍 Заявка принята. Дождись предложения времени в этом чате.');return announce(i)
 if not a and text and step in ['msg','offer']:a=d['action']
 parts=a.split(':')
 if len(parts)!=3 or not all(x.isdigit() and len(x)<16 for x in parts[1:]):return home(u)
 act,ix,rev=parts;i=int(ix);r=order(i)
 if not r or (not staff and u!=r['uid']):return home(u)
 if r['rev']!=int(rev) or r['status'] in ['Отмена','Визит состоялся']:
  setv(u,{});send(u,'Статус изменился. Вот актуальная заявка.');return card(u,r)
 w=r['worker'];status=r['status'];slot=r['slot']
 if act=='take' and staff and not w:w=u;status='В работе'
 elif act=='free' and w==u and not slot and r['uid']:w=0;status='Новая';slot=''
 elif act=='done' and w==u and status=='Подтверждена':status='Визит состоялся'
 elif act=='msg' and not app_only() and r['uid'] and (w==u or (w and u==r['uid'])):
  if not text or d.get('action')!=a:
   setv(u,{'step':act,'action':a});return send(u,'Напиши дату и время по Минску, например 27.12.2026 в 15:00. Проверь свободное место в своём календаре.' if act=='offer' else 'Напиши сообщение одним текстом. Для выхода /menu')
  if len(text)> (100 if act=='offer' else 900):return send(u,'Сообщение слишком длинное. Сократи его.')
  setv(u,{})
  if act=='msg':
   send(r['uid'] if staff else w,'💬 №'+ix+' · '+(name(u) if staff else 'Клиентка')+'\n'+text,key('Ответить',a));return send(u,'Сообщение поставлено в очередь.',key('К заявке','show:'+ix+':'+rev))

 elif act in ['yes','other'] and u==r['uid'] and status=='Ждём ответа':
  status='Подтверждена' if act=='yes' else 'Нужно другое время'
  if act=='other':slot=''
 elif act in ['cancel','sure'] and u in (w,r['uid']):
  if act=='cancel':return send(u,'Отменить заявку №'+ix+'?',key('Да, отменить','sure:'+ix+':'+rev),key('Нет','show:'+ix+':'+rev))
  status='Отмена'
 else:return card(u,r)
 if status in ('Отмена','Нужно другое время','Новая'):release(i)
 db.execute('UPDATE orders SET status=?,worker=?,slot=?,rev=rev+1 WHERE id=?',(status,w,slot,i));announce(i)

import calendar
from datetime import date
def today():return datetime.now(timezone(timedelta(hours=3))).date()
def clock(v):return '%02d:%02d'%divmod(v,60)
def minutes(s):
 if not re.fullmatch(r'([01]?\d|2[0-3]):[0-5]\d',s):raise ValueError()
 h,m=map(int,s.split(':'));return h*60+m
def daylabel(day):return date.fromisoformat(day).strftime('%d.%m.%Y')
def busy(day):return list(db.execute('SELECT * FROM booked_slots WHERE day=? ORDER BY tm',(day,)))
def booking_slot(i):return one('SELECT * FROM booked_slots WHERE oid=?',i)
def reserve(day,tm,dur,oid):
 if not fits(day,tm,dur):raise ValueError('Окошко уже занято.')
 db.execute('INSERT INTO reservations VALUES(?,?,?,?)',(oid,day,tm,dur))
def open_parts(day,join=False):
 # Keep the original openings untouched. Each booking occupies only its own interval.
 populate(day)
 occupied=[(r['tm'],r['tm']+r['dur']) for r in busy(day)]
 parts=[]
 for w in db.execute('SELECT tm,dur FROM slots WHERE day=? AND oid=0 ORDER BY tm',(day,)):
  left=w['tm'];right=left+w['dur']
  for a,z in occupied:
   if z<=left:continue
   if a>=right:break
   if a>left and future(day,left):parts.append((left,a))
   left=max(left,z)
   if left>=right:break
  if left<right and future(day,left):parts.append((left,right))
 if join:
  end=-1
  for i in range(len(parts)-1,-1,-1):
   a,z=parts[i]
   if i==len(parts)-1 or z!=parts[i+1][0]:end=z
   parts[i]=(a,end)
 return [dict(tm=a,dur=z-a) for a,z in parts]
def close_part(day,tm):
 part=next((x for x in open_parts(day) if x['tm']==tm),None)
 if not part:raise ValueError('Свободное окошко уже изменилось.')
 end=tm+part['dur']
 w=one('SELECT * FROM slots WHERE day=? AND oid=0 AND tm<=? AND tm+dur>=?',day,tm,end)
 if not w:raise ValueError('Обновите календарь.')
 db.execute('DELETE FROM slots WHERE day=? AND tm=? AND oid=0',(day,w['tm']))
 for a,z in [(w['tm'],tm),(end,w['tm']+w['dur'])]:
  if z>a:db.execute('INSERT INTO slots VALUES(?,?,?,0,?)',(day,a,z-a,w['auto']))
 setv('special'+day,True)
def future(day,t):
 return day>today().isoformat() or (day==today().isoformat() and t>int(stamp()[-5:-3])*60+int(stamp()[-2:]))
def fits(day,t,dur,skip=-1):
 return future(day,t) and 5<=dur<=600 and t+dur<=1440 and all(b['oid']==skip or t>=b['tm']+b['dur'] or b['tm']>=t+dur for b in busy(day))
def free(day):
 populate(day)
 return [b for b in db.execute('SELECT * FROM slots WHERE day=? AND oid=0 ORDER BY tm',(day,)) if fits(day,b['tm'],b['dur'])]
def month(u,ym,ref=''):
 y,m=map(int,ym.split('-'));x=y*12+m-1
 def nav(k):return 'month:'+str((x+k)//12)+'-%02d'%((x+k)%12+1)+':'+ref
 rows=[[key(d,'noop')[0] for d in 'Пн Вт Ср Чт Пт Сб Вс'.split()]]
 for week in calendar.monthcalendar(y,m):
  row=[]
  for n in week:
   if not n:row+=key('·','noop');continue
   day=date(y,m,n).isoformat();a=bool(busy(day));b=bool(free(day))
   icon='◐' if a and b else '●' if a else '○' if b else ''
   row+=key(str(n)+icon,'day:'+day+':'+ref)
  rows.append(row)
 rows.append(key('‹',nav(-1))+key('Сегодня','day:'+today().isoformat()+':'+ref)+key('›',nav(1)))
 rows.append(key('Меню','home'))
 label='Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split()[m-1]
 send(u,'🎀 '+label+' '+str(y)+'  ·  Минск\n○ свободно   ● записи   ◐ есть и то и другое\n'+('Выбери дату для №'+ref.split('.')[0] if ref else 'Выбери день.'),*rows)
def dayview(u,day,ref=''):
 rows=[];items=[]
 for b in busy(day):
  r=order(b['oid']);label='🟡' if r['status']!='Подтверждена' else '💗'
  items.append((b['tm'],key(label+' '+clock(b['tm'])+'–'+clock(b['tm']+b['dur'])+' №'+str(r['id'])+' '+(r['note'] if not r['uid'] else r['svc'])[:18],'show:'+str(r['id'])+':'+str(r['rev']))))
 for b in free(day):
  items.append((b['tm'],key('○ '+clock(b['tm'])+'–'+clock(b['tm']+b['dur'])+(' · предложить' if ref else ' · свободно'),'pick:'+day+':'+str(b['tm'])+':'+ref)))
 rows=[x[1] for x in sorted(items)]
 if day>=str(today()):
  if not ref:rows.append(key('Закрыть свободные часы','off:'+day)+key('По графику','reset:'+day))
  rows.append(key('＋ Открыть окошки','open:'+day+':'+ref))
  if not ref:rows.append(key('✍️ Записать вручную','manual:'+day+':'))
 rows.append(key('‹ Календарь','month:'+day[:7]+':'+ref))
 send(u,'🗓 '+daylabel(day)+'  /  Минск\n'+('Окошко для №'+ref.split('.')[0] if ref else '💗 Запись   🟡 Ждём ответа')+('' if items else '\nНет открытых окошек или записей.'),*rows)
def agenda(u,a,text,d):
 if a=='noop':return
 if a=='cal':a='month:'+str(today())[:7]+':'
 if a.startswith(('month:','day:','open:','manual:','pick:','close:','book:')):
  setv(u,{})
  cmd,day,*args=a.split(':');ref=args[-1]
  if cmd=='month':return month(u,day,ref)
  if cmd=='day':return dayview(u,day,ref)
  back=key('Назад','day:'+day+':'+ref)
  if cmd=='open':
   setv(u,dict(step='opening',day=day,ref=ref))
   return send(u,daylabel(day)+' · Напиши часы через пробел. Например:\n10:00 12:00 15:30\nПо умолчанию 90 минут. Для другой длительности укажи минуты через /, например 10:00/60 12:00/120.',back)
  if cmd=='manual':
   setv(u,dict(step='manualtime',day=day))
   return send(u,'Введи начало и длительность в минутах. Например, 13:30/90. Можно вне открытых окошек.',back)
  populate(day);t=int(args[0]);b=one('SELECT * FROM slots WHERE day=? AND tm=? AND oid=0',day,t)
  if not b or not fits(day,t,b['dur']):return dayview(u,day,ref)
  if cmd=='close':
   setv('special'+day,True);db.execute('DELETE FROM slots WHERE day=? AND tm=? AND oid=0',(day,t));return dayview(u,day)
  if ref:
   i,v=map(int,ref.split('.'));r=order(i)
   if not r or r['worker']!=u or r['rev']!=v or r['status'] in ['Отмена','Визит состоялся']:return send(u,'Заявка изменилась. Открой её заново.',key('Заявки','list'))
   if cmd=='pick':return send(u,'№'+str(i)+' · '+daylabel(day)+' '+clock(t)+'–'+clock(t+b['dur'])+'\nПредыдущее время этой записи освободится.',key('Подтвердить выбор','book:'+day+':'+str(t)+':'+ref),back)
   release(i)
   db.execute('UPDATE slots SET oid=? WHERE day=? AND tm=?',(i,day,t))
   db.execute('UPDATE orders SET status=?,slot=?,rev=rev+1 WHERE id=?',('Ждём ответа' if r['uid'] else 'Подтверждена',daylabel(day)+' '+clock(t)+'–'+clock(t+b['dur']),i))
   return announce(i)
  if cmd=='pick':return send(u,daylabel(day)+' '+clock(t),key('Записать вручную','book:'+day+':'+str(t)+':'),key('Убрать окошко','close:'+day+':'+str(t)+':'),back)
  return manualform(u,day,t,b['dur'])
 day=d['day'];ref=d.get('ref','')
 if d['step'] in ('opening','manualtime'):
  try:
   items=[]
   for val in text.split():
    tm,sep,duration=val.partition('/');t=minutes(tm);dur=int(duration) if sep else 90
    if not fits(day,t,dur) or any(t<j+k and t+dur>j for j,k in items):raise ValueError()
    items.append((t,dur))
   if not items or len(items)>20:raise ValueError()
   if d['step']=='manualtime':
    if len(items)!=1:raise ValueError()
    return manualform(u,day,*items[0])
   populate(day);existing=list(db.execute('SELECT * FROM slots WHERE day=?',(day,)))
   if len(existing)+len(items)>40 or any(t<b['tm']+b['dur'] and t+dur>b['tm'] for t,dur in items for b in existing):raise ValueError()
   setv('special'+day,True);db.executemany('INSERT INTO slots VALUES(?,?,?,0,1)',[(day,t,dur) for t,dur in items])
  except ValueError:return send(u,'Проверь время и пересечения. Пример: 15:00/90. Ничего не добавлено.',key('Вернуться','day:'+day+':'+ref))
  setv(u,{});return dayview(u,day,ref)
 if d['step']=='manualdata':
  fields=[x.strip() for x in text.splitlines()]
  if len(fields)!=3 or not all(fields) or len(text)>350:return send(u,'Нужны три строки: имя, услуга, контакт. Если контакта нет, поставь прочерк.')
  t=d['tm'];dur=d['dur']
  if not fits(day,t,dur):setv(u,{});return send(u,'Это время уже занято.',key('Выбрать другое','day:'+day+':'))
  slot=daylabel(day)+' '+clock(t)+'–'+clock(t+dur)
  i=db.execute("INSERT INTO orders(uid,created,src,svc,wish,contact,note,status,worker,slot,rev) VALUES(0,?,'Вручную',?,?,?,?,'Подтверждена',?,?,1)",(stamp(),fields[1],slot,fields[2],fields[0],u,slot)).lastrowid
  populate(day);b=one('SELECT * FROM slots WHERE day=? AND tm=?',day,t)
  db.execute('INSERT OR REPLACE INTO slots VALUES(?,?,?,?,?)',(day,t,dur,i,b['dur'] if b else 0))
  setv(u,{});announce(i);return dayview(u,day)
def manualform(u,day,t,dur):
 setv(u,dict(step='manualdata',day=day,tm=t,dur=dur))
 send(u,daylabel(day)+' '+clock(t)+' · '+str(dur)+' мин.\nПришли одним сообщением три строки. Например:\nАня\nМаникюр\n@username\n\nВместо @ можно телефон или прочерк. Запись сразу попадёт в календарь.',key('Отмена','day:'+day+':'))
def release(i):
 db.execute('DELETE FROM reservations WHERE oid=?',(i,))
 for b in list(db.execute('SELECT * FROM slots WHERE oid=?',(i,))):
  if not b['auto']:db.execute('DELETE FROM slots WHERE oid=?',(i,))
  else:db.execute('UPDATE slots SET oid=0,dur=? WHERE oid=?',(b['dur'] if b['auto']==1 else b['auto'],i))
days=['Пн','Вт','Ср','Чт','Пт','Сб','Вс']
def populate(day,force=False):
 point=date.fromisoformat(day)
 if point<today() or get('special'+day,False) and not force:return
 v=get('version',0)
 if not force and get('filled'+day)==v:return
 db.execute('DELETE FROM slots WHERE day=? AND oid=0',(day,))
 db.execute('UPDATE slots SET auto=0 WHERE day=? AND oid>0',(day,))
 for tm,dur in get('wk'+str(point.weekday()),[]):
  db.execute('INSERT OR IGNORE INTO slots VALUES(?,?,?,0,1)',(day,tm,dur))
  db.execute('UPDATE slots SET auto=? WHERE day=? AND tm=? AND oid>0',(dur,day,tm))
 setv('filled'+day,v)
def weekly(u):
 rows=[];setv(u,{})
 for n,title in enumerate(days):
  label=' '.join(clock(t) for t,d in get('wk'+str(n),[]))
  rows.append(key(title+' · '+(label or 'Выходной'),'week:'+str(n)))
 send(u,'🎀 Недельный график Милы\nВыбери день недели. Изменения касаются будущих дат без ручных исключений. Записи сохраняются.',*rows,key('Календарь','cal'))
def schedule(u,a,text,d):
 if a=='week':return weekly(u)
 if a.startswith('week:'):
  n=int(a[-1]);setv(u,dict(step='weekly',n=n))
  return send(u,days[n]+' · Укажи все начала сеансов через пробел, например:\n10:00/90 12:00/90 15:00/120\nПосле / укажи длительность в минутах. Без неё сеанс длится 90 минут. Для выходного напиши 0.',key('Назад','week'))
 if a.startswith(('off:','reset:')):
  cmd,day=a.split(':');setv('special'+day,cmd=='off')
  if cmd=='off':
   db.execute('DELETE FROM slots WHERE day=? AND oid=0',(day,));db.execute('UPDATE slots SET auto=0 WHERE day=?',(day,))
  else:populate(day,True)
  return dayview(u,day)
 items=[]
 try:
  if text!='0':
   for x in text.split():
    tm,sep,dur=x.partition('/');t=minutes(tm);k=int(dur) if sep else 90
    if not 5<=k<=600 or t+k>1440 or any(t<j+l and t+k>j for j,l in items):raise ValueError()
    items.append((t,k))
   if not 1<=len(items)<=20:raise ValueError()
 except ValueError:return send(u,'Проверь время и пересечения. Например, 10:00/60 12:00/90.',key('Назад','week'))
 setv('wk'+str(d['n']),sorted(items));setv('version',get('version',0)+1);weekly(u)

import ssl,fcntl
try:
 import certifi
 TLS=ssl.create_default_context(cafile=certifi.where())
except ImportError:TLS=ssl.create_default_context()
def post(url,p):
 req=urllib.request.Request(url,dump(p).encode(),{'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=35,context=TLS) as resp:return json.load(resp)
def api(method,**p):return post('https://api.telegram.org/bot'+TOKEN+'/'+method,p)['result']
def flush():
 for r in list(db.execute('SELECT * FROM queue WHERE due<=? ORDER BY id LIMIT 15',(now(),))):
  p=json.loads(r['body'])
  if app_only() and 'keyboard' in p.get('reply_markup',{}):p['reply_markup']={'remove_keyboard':True}
  try:api('sendMessage',**p)
  except Exception as e:
   code=getattr(e,'code',0)
   if code==400 and 'inline_keyboard' in p.get('reply_markup',{}):
    rows=p['reply_markup']['inline_keyboard'];p['reply_markup']['inline_keyboard']=[row for row in rows if 'url' not in row[0]]
   if r['tries']>=5 or code==403:
    db.execute('DELETE FROM queue WHERE id=?',(r['id'],))
    for admin in team():
     if admin!=r['uid'] and not p['text'].startswith('⚠'):send(admin,'⚠ Не удалось доставить сообщение. Проверьте заявки в /menu. '+p['text'][:38] if r['uid'] not in team() else '⚠ Второй администратор недоступен.')
   else:db.execute('UPDATE queue SET body=?,tries=tries+1,due=? WHERE id=?',(dump(p),now()+min(300,3**r['tries']),r['id']))
  else:db.execute('DELETE FROM queue WHERE id=?',(r['id'],))
  db.commit()
def sync():
 conf=get('sheet')
 if not conf:return
 for q in list(db.execute('SELECT oid FROM sync LIMIT 3')):
  r=order(q[0])
  try:
   if not post(conf[0],{'secret':conf[1],'values':[r[k] for k in ('id','created','src','status','slot','rev')]}).get('ok'):break
  except Exception:break
  db.execute('DELETE FROM sync WHERE oid=?',(q[0],));db.commit()
def alerts():
 current=datetime.now(timezone(timedelta(hours=3)))
 for r in db.execute("SELECT orders.*,booked_slots.day,booked_slots.tm FROM orders JOIN booked_slots ON orders.id=booked_slots.oid WHERE uid>0 AND status='Подтверждена' AND booked_slots.day>=?",(str(today()),)):
  delta=(datetime.fromisoformat(r['day']).replace(tzinfo=current.tzinfo)+timedelta(minutes=r['tm'])-current).total_seconds()
  for hours in (24,2):
   k='rem:'+str(r['id'])+':'+r['slot']+':'+str(hours)
   if 0<=hours*3600-delta<900 and not get(k):
    send(r['uid'],'Милая, напоминаем о записи 🤍 '+r['slot']+' · '+addr);setv(k,True)
 for row in list(db.execute("SELECT k,v FROM kv WHERE k LIKE 'early:%' AND v!='null'")):
  w=json.loads(row[1]);u=int(row[0][6:])
  if w['until']<now() or client_blocked(u):setv(row[0],None);continue
  for day,t in w['look']:
   if any(x['tm']==t and x['dur']>=w['need'] for x in open_parts(day,join=True)):
    send(u,'Освободилось окошко '+daylabel(day)+' в '+clock(t)+'. Проверь доступность в «Милой».');setv(row[0],None);break
def main():
 global BOT,TOKEN,HOME,APP_URL
 cloud=os.environ.get('MILAYA_CLOUD')=='1'
 if cloud:
  mount=os.environ.get('RAILWAY_VOLUME_MOUNT_PATH','')
  if not mount or not Path(mount).is_absolute() or not Path(mount).is_dir():
   print('Нужен подключённый постоянный диск Railway.');return 2
  HOME=Path(mount)
 os.umask(0o077);HOME.mkdir(parents=True,exist_ok=True)
 lock=open(HOME/'running','w')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:
  print('Бот уже работает. Не запускайте второй экземпляр.');return 2 if cloud else None
 path=HOME/'token'
 TOKEN=os.environ.get('TELEGRAM_BOT_TOKEN','').strip() if cloud else (path.read_text().strip() if path.exists() and '--token' not in sys.argv else getpass.getpass('Вставь токен BotFather и нажми Enter (ввод скрыт): ').strip())
 if not re.fullmatch(r'\d+:[\w-]{25,}',TOKEN):
  print('Проверь формат токена. В Railway нужен секрет TELEGRAM_BOT_TOKEN.');return 2 if cloud else None
 try:me=api('getMe')
 except Exception:
  print('Не удалось проверить токен Telegram или подключиться к API.');return 2 if cloud else None
 if not cloud:path.write_text(TOKEN)
 BOT=me['username'];dbopen(HOME/(str(me['id'])+'.sqlite'))
 print('@'+BOT+' · база в '+str(HOME))
 if '--sheet' in sys.argv:
  url=input('Адрес Apps Script /exec или 0 для отключения: ').strip()
  if url=='0':setv('sheet',None)
  elif re.fullmatch('https://script.google.com/macros/s/[a-zA-Z0-9_-]+/exec',url):
   secret=getpass.getpass('Секрет из Google Таблицы (ввод скрыт): ').strip()
   if len(secret)<30:return print('Неверный секрет.')
   setv('sheet',[url,secret]);db.execute('INSERT OR IGNORE INTO sync SELECT id FROM orders')
  else:return print('Неверная ссылка.')
  db.commit()
 if api('getWebhookInfo')['url']:
  print('Для этого бота уже настроен webhook. Нужен отдельный бот или согласованный перенос.');return 2 if cloud else None
 if not get('owner'):
  if cloud:
   if not re.fullmatch(r'[A-Za-z0-9_-]{24,48}',os.environ.get('MILAYA_SETUP_KEY','')):
    print('Для первого подключения владельца нужен секрет MILAYA_SETUP_KEY.');return 2
   print('Готов к первому подключению владельца. Секрет настройки не выводится.')
  else:
   token='o_'+secrets.token_urlsafe(24);setv('inviteowner',[token,now()+900]);db.commit()
   print('Открой эту личную ссылку в своём Telegram и нажми START. Не пересылай её! Срок 15 минут.\n'+link(token))
 import webapp
 if cloud:
  domain=os.environ.get('RAILWAY_PUBLIC_DOMAIN','').strip()
  public=os.environ.get('MILAYA_PUBLIC_URL','').strip() or ('https://'+domain if domain else '')
  if public and not re.fullmatch(r'https://[A-Za-z0-9.-]+/?',public):
   print('Публичный адрес должен начинаться с https:// и не иметь пути.');return 2
  public=public.rstrip('/')
  port=int(os.environ.get('PORT','8080'))
  ready=webapp.start(TOKEN,HOME/(str(me['id'])+'.sqlite'),BOT,host='0.0.0.0',port=port)
 else:
  import connect
  ready=webapp.start(TOKEN,HOME/(str(me['id'])+'.sqlite'),BOT)
 if not ready.wait(5):
  print('Сервер Mini App не запустился.');return 2 if cloud else None
 if not cloud:public=connect.address(HOME)
 if public:
  APP_URL=public.rstrip('/')
  api('setChatMenuButton',menu_button={'type':'web_app','text':'Записаться','web_app':{'url':APP_URL+'/'}})
  import atexit
  def clear_menu():
   try:api('setChatMenuButton',menu_button={'type':'default'})
   except Exception:pass
  if public.endswith('.trycloudflare.com'):atexit.register(clear_menu)
  print('Mini App готово. Нажми «Записаться» слева от поля сообщения в Telegram.')
 elif not cloud:api('setChatMenuButton',menu_button={'type':'default'})
 else:print('Домен Railway ещё не настроен. Меню Telegram оставлено без изменений.')
 print('Бот запущен.')
 last=0
 while True:
  try:
   flush()
   if now()-last>60:
    with db:alerts()
    sync();last=now()
   updates=api('getUpdates',offset=get('offset',0),timeout=4,allowed_updates=['message','callback_query'])
   for update in updates:
    cb=update.get('callback_query',{});msg=cb.get('message') or update.get('message',{});user=(cb or msg).get('from',{});u=user.get('id')
    if cb:
     try:api('answerCallbackQuery',callback_query_id=cb['id'])
     except Exception:pass
    if msg.get('chat',{}).get('type')=='private' and u==msg['chat']['id'] and now()-msg.get('date',now())<86400*30:
     try:
      with db:
       db.execute('BEGIN IMMEDIATE')
       setv('nm'+str(u),user.get('first_name','Клиентка')[:60])
       handle(u,'' if cb else msg.get('text',''),cb.get('data',''),user.get('username',''))
       setv('offset',update['update_id']+1)
     except Exception as e:
      print('Ошибка обработки:',type(e).__name__);send(u,'Не получилось. Открой /menu и проверь состояние заявки.')
    setv('offset',update['update_id']+1);db.commit()
  except Exception as e:
   print('Ошибка связи',getattr(e,'code',type(e).__name__),'. Повтор через 6 секунд.');time.sleep(6)
if __name__=='__main__':
 try:sys.exit(main())
 except KeyboardInterrupt:print('Бот остановлен.')
 except Exception as e:
  if os.environ.get('MILAYA_CLOUD')!='1':raise
  print('Ошибка запуска:',type(e).__name__);sys.exit(2)
