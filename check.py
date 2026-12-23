import bot as b
b.BOT='Test';b.dbopen(':memory:')
def h(u,a='',t=''):b.handle(u,t,a,'user_'+str(u))
b.setv('inviteowner',['o_TEST',b.now()+60]);h(1,t='/start o_TEST');h(1,'pair');h(2,t='/start '+b.get('invitemila')[0]);h(1,'approve:2')
assert b.team()==[1,2]
date=b.today()+b.timedelta(days=2);d=str(date);week='week:'+str(date.weekday())
h(2,week);h(2,t='10:00/90 12:00/60 15:00/90')
h(2,'cal');h(2,'day:'+d+':');assert len(b.free(d))==3
h(3,t='/start instagram');h(3,'new');h(3,'svc:0');h(3,t='утром');h(3,'skip');h(3,'here');a='send:'+b.get(3)['nonce'];h(3,a);h(3,a)
assert not b.order(2) and b.order(1)['src']=='instagram'
h(9,'take:1:1');assert not b.order(1)['worker']
h(2,'take:1:1');h(1,'take:1:1');assert b.order(1)['worker']==2
h(2,'pick:'+d+':600:1.2');h(2,'book:'+d+':600:1.2');assert len(b.free(d))==2
h(3,'yes:1:3');assert b.order(1)['status']=='Подтверждена'
h(2,'manual:'+d+':');h(2,t='10:30/60');assert b.get(2)['step']=='manualtime'
h(2,t='12:00/90');h(2,t='Аня\nФренч\n@clientname')
assert len(b.busy(d))==2
h(2,'off:'+d);assert len(b.busy(d))==2 and not b.free(d)
h(2,'reset:'+d);assert len(b.free(d))==1
h(2,'book:'+d+':900:2.1');assert len(b.free(d))==1 and b.free(d)[0]['tm']==720
h(2,'sure:2:2');assert len(b.free(d))==2
h(2,'msg:1:4');h(2,t='Привет');h(3,'msg:1:4');h(3,t='Спасибо')
h(2,'done:1:4');assert b.order(1)['status']=='Визит состоялся'
for x in b.db.execute('select * from queue'):
 q=b.json.loads(x['body'])
 for row in q.get('reply_markup',{}).get('inline_keyboard',[]):
  for button in row:assert len(button.get('callback_data','').encode())<=64
print('OK')
import webapp as web
def call(uid,op,**kw):
 with b.db:return web.call(dict(id=uid,first_name='Test'),dict(op=op,day=d,**kw))
data=call(4,'get')
assert not data['orders'] and 'busy' not in data and not data['admin']
p=dict(tm=720,dur=60,ok=True,contact='test',note='foo',service=b.services[1])
call(4,'request',**p)
for u,op,kw in [(5,'request',p),(5,'manual',{}),(4,'confirm',dict(id=3,rev=1))]:
 try:call(u,op,**kw)
 except (PermissionError,ValueError):pass
 else:raise AssertionError
assert 'foo' not in str(call(5,'get'))
call(2,'confirm',id=3,rev=1)
assert b.order(3)['status']=='Подтверждена'
call(1,'cancel',id=3,rev=2)
assert len(b.free(d))==2
call(2,'manual',time='12:00',dur=60,name='Маша',service='Френч',contact='@username')
assert call(1,'get')['orders'][0]['username']=='username'
b.TOKEN='TEST'
try:web.auth('auth_date=0&hash=fake')
except PermissionError:pass
else:raise AssertionError
print('Mini App OK')

# Milaya: verified price sheet, add-on duration and manual confirmation.
assert [x[2] for x in b.catalogue]==[40,30,60,30,40,None,None,None]
assert b.price('Маникюр с покрытием + Снятие')==40
assert web.length('Маникюр с покрытием + Снятие')==110
d=str(b.today()+b.timedelta(days=12))
call(2,'add',times='10:00/90 12:00/110 15:00/120')
args=dict(ok=True,contact='Через Telegram',note='Нежный френч',service='Маникюр с покрытием + Снятие')
try:call(6,'request',tm=600,dur=90,**args)
except ValueError:pass
else:raise AssertionError('Недостаточное время не отклонено')
call(6,'request',tm=720,dur=110,**args)
get=call(6,'get')
r=get['mine'][0]
assert (r['status'],r['tm'],r['price'])==('Новая',720,40)
assert all('Нежный френч' not in str(call(u,'get')) for u in [6,7])
assert call(2,'get')['orders'][0]['note']=='Нежный френч'
call(2,'confirm',id=r['id'],rev=r['rev'])
r=call(6,'get')['mine'][0]
assert r['status']=='Подтверждена'
call(6,'reschedule',id=r['id'],rev=r['rev'],tm=900,dur=120)
r=call(6,'get')['mine'][0]
assert (r['status'],r['tm'])==('Новая',900)
assert 720 in [z['tm'] for z in b.free(d)] and 900 not in [z['tm'] for z in b.free(d)]
call(6,'drop',id=r['id'],rev=r['rev'])
assert not call(6,'get')['mine'] and 900 in [z['tm'] for z in b.free(d)]
assert len(call(2,'get')['week'])==7
print('Prices, add-on duration, privacy separation, confirmation, reschedule, cancellation OK')
import os
os.environ['MILAYA_CLOUD']='1';b.APP_URL='https://test.example'
h(12,t='/start')
msg=b.json.loads(b.db.execute('SELECT body FROM queue WHERE uid=12 ORDER BY id DESC LIMIT 1').fetchone()[0])
assert msg['reply_markup']=={'remove_keyboard':True} and '«Записаться»' in msg['text']
h(1,t='/start')
owner_packets=[b.json.loads(r[0]) for r in b.db.execute('SELECT body FROM queue WHERE uid=1 ORDER BY id DESC LIMIT 2')]
assert 'inline_keyboard' in owner_packets[0]['reply_markup']
assert owner_packets[1]['reply_markup']=={'remove_keyboard':True}
before=b.one('SELECT COUNT(*) FROM queue WHERE uid=12')[0]
h(12,t='Хочу написать');assert b.one('SELECT COUNT(*) FROM queue WHERE uid=12')[0]==before
h(12,'new');assert b.get(12)=={}
call(12,'request',tm=720,dur=110,**args)
r=call(12,'get')['mine'][0]
call(2,'move',id=r['id'],rev=r['rev'],tm=900,dur=120)
r=call(12,'get')['mine'][0]
assert r['status']=='Ждём ответа'
call(12,'accept',id=r['id'],rev=r['rev'])
assert call(12,'get')['mine'][0]['status']=='Подтверждена'
print('Telegram menu only, chat text ignored; Mini App accepts proposed time.')

# Partial and adjacent openings remain available without altering legacy rows.
d=str(b.today()+b.timedelta(days=24))
call(2,'add',times='10:00/180 14:00/60 15:00/90 17:00/45')
multi='Гигиенический маникюр + Гигиенический педикюр + Снятие'
shared=dict(ok=True,contact='Через Telegram',note='Тест')
assert (b.price(multi),b.length(multi))==(60,125)
assert any(z['tm']==840 and z['dur']==150 for z in call(30,'get')['range'][d])
for bad in ['Маникюр с покрытием + Гигиенический маникюр','Гигиенический педикюр + Педикюр с покрытием','Снятие','Гигиенический маникюр + Гигиенический маникюр']:
 try:call(30,'request',tm=600,dur=999,service=bad,**shared)
 except ValueError:pass
 else:raise AssertionError(bad)
try:call(30,'request',tm=1020,dur=999,service=multi,**shared)
except ValueError:pass
else:raise AssertionError('Should reject a too-short window even with a fake duration')
call(30,'request',tm=600,dur=999,service=multi,**shared)
r=call(30,'get')['mine'][0]
assert (r['price'],r['tm'],r['dur'],r['slot'][-5:])==(60,600,125,'12:05')
assert {'tm':725,'dur':55} in call(31,'get')['range'][d]
call(31,'request',tm=725,dur=55,service='Гигиенический маникюр',**shared)
r2=call(31,'get')['mine'][0]
assert r2['dur']==45 and {'tm':770,'dur':10} in call(32,'get')['range'][d]
assert not [x for x in call(32,'get')['range'][d] if x['tm']==600]
call(30,'reschedule',id=r['id'],rev=r['rev'],tm=840,dur=150)
r=call(30,'get')['mine'][0]
assert r['tm']==840 and r['dur']==125 and r['slot'][-5:]=='16:05'
assert {'tm':965,'dur':25} in call(32,'get')['range'][d]
assert not [x for x in call(32,'get')['range'][d] if x['tm']==900]
call(31,'drop',id=r2['id'],rev=r2['rev'])
assert {'tm':600,'dur':180} in call(32,'get')['range'][d]
call(30,'drop',id=r['id'],rev=r['rev'])
assert {'tm':840,'dur':150} in call(32,'get')['range'][d]
call(2,'manual',time='10:30',dur=105,name='Тест',service='Гигиенический маникюр + Гигиенический педикюр',contact='—')
assert {'tm':600,'dur':30} in call(32,'get')['range'][d]
assert {'tm':735,'dur':45} in call(32,'get')['range'][d]
call(2,'close',tm=735)
assert {'tm':735,'dur':45} not in call(32,'get')['range'][d]
print('Multi-service validation, exact duration, remainder reuse, adjacent intervals, move, release and manual booking OK.')

# Milaya: earned discount persists through transfer, restores on cancellation,
# and is consumed only when staff marks the discounted visit completed.
uid=240
for _ in range(5):
 with b.db:
  b.db.execute("INSERT INTO orders(uid,status,svc) VALUES(?,'Визит состоялся',?)",(uid,b.services[0]))
assert call(uid,'get')['loyalty']==dict(count=5,goal=6,percent=20,ready=False,reserved=False)
with b.db:b.db.execute("INSERT INTO orders(uid,status,svc) VALUES(?,'Отмена',?)",(uid,b.services[0]))
assert call(uid,'get')['loyalty']['count']==5
with b.db:b.db.execute("INSERT INTO orders(uid,status,svc) VALUES(?,'Визит состоялся',?)",(uid,b.services[0]))
assert call(uid,'get')['loyalty']['ready']
assert call(uid+1,'get')['loyalty']['count']==0
dd=str(b.today()+b.timedelta(days=45))
def via(actor,op,**kw):
 with b.db:return web.call(dict(id=actor,first_name='Test'),dict(op=op,day=dd,**kw))
via(2,'add',times='10:00/180 14:00/180')
params=dict(service=b.catalogue[0][0]+' + '+b.catalogue[4][0]+' + '+b.catalogue[5][0],contact='Telegram',note='test',ok=True)
via(2,'add',times='18:00/220')
via(uid,'request',tm=1080,discount=99,**params)
r=via(uid,'get')['mine'][0]
assert (r['discount'],r['base_price'],r['price'])==(20,80,64)
assert via(uid,'get')['loyalty']['reserved']
assert any('Бонус −20%' in row[0] for row in b.db.execute('SELECT body FROM queue'))
via(uid,'drop',id=r['id'],rev=r['rev'])
assert via(uid,'get')['loyalty']['ready']
via(uid,'request',tm=1080,**params)
r=via(uid,'get')['mine'][0]
via(2,'add',times='00:00/220')
via(uid,'reschedule',id=r['id'],rev=r['rev'],tm=0)
r=via(uid,'get')['mine'][0]
assert r['price']==64 and r['discount']==20
via(2,'confirm',id=r['id'],rev=r['rev'])
assert via(uid,'watch_booking')=={'active':{'id':r['id'],'rev':r['rev']+1},'blocked':False}
assert via(uid+1,'watch_booking')=={'active':None,'blocked':False}
via(2,'done',id=r['id'],rev=r['rev']+1)
assert via(uid,'watch_booking')=={'active':None,'blocked':False}
assert via(uid,'get')['loyalty']==dict(count=0,goal=6,percent=20,ready=False,reserved=False)
assert via(uid,'get')['mine'][0]['discount']==20
print('Loyalty: threshold, ownership, price, cancellation, reschedule and redemption OK')

# Milaya: visits, reviews and reversible blocks, with role/ownership guards.
def refused(who,op,**kw):
 try:via(who,op,**kw)
 except (PermissionError,ValueError):return
 raise AssertionError((who,op,'unexpectedly allowed'))
with b.db:b.setv('nm'+str(uid),'Тестовая Клиентка');b.setv('user'+str(uid),'fixture_user')
refused(uid,'archive_list')
refused(uid,'archive_client',uid=uid)
refused(uid,'client_block',uid=uid,blocked=True)
refused(2,'client_block',uid=1,blocked=True)
refused(uid+1,'review_visit',id=r['id'],rating=5)
refused(uid,'review_visit',id=r['id'],rating=6)
refused(uid,'review_visit',id=r['id'],rating=True)
refused(uid,'review_visit',id=r['id'],rating=4,body='я'*1001)
first=via(uid,'review_visit',id=r['id'],rating=5,body='Тестовый отзыв')
assert not first['already'] and first['review']['rating']==5
repeat=via(uid,'review_visit',id=r['id'],rating=4,body='Изменённый отзыв')
assert repeat['already'] and repeat['review']==first['review']
assert b.one('SELECT COUNT(*) FROM reviews WHERE oid=?',r['id'])[0]==1
assert via(uid,'get')['mine'][0]['review']['rating']==5
assert all('review' not in row for row in via(uid+1,'get')['mine'])
matching=via(2,'archive_list',q='КЛИЕНТКА')['clients']
assert any(x['uid']==uid and x['visits']==7 for x in matching)
assert via(1,'archive_list',q='@fixture_user')['clients'][0]['uid']==uid
detail=via(2,'archive_client',uid=uid)
assert detail['items'][0]['review']['rating']==5
manual=via(2,'archive_list',q='Аня')['clients']
assert manual and manual[0]['uid']==0 and via(2,'archive_client',oid=manual[0]['oid'])['uid']==0
assert via(1,'client_block',uid=uid,blocked=True)['blocked']
assert via(2,'archive_client',uid=uid)['blocked']
assert via(uid,'get')['blocked'] and via(uid,'watch_booking')['blocked']
refused(uid,'request',tm=1080,**params)
assert via(uid,'review_visit',id=r['id'],rating=3)['review']==first['review']
assert not via(1,'client_block',uid=uid,blocked=False)['blocked']
params=dict(service=b.catalogue[0][0],contact='Telegram',note='test',ok=True)
via(uid,'request',tm=1080,**params)
active=via(uid,'get')['mine'][0]
assert via(1,'client_block',uid=uid,blocked=True)['blocked']
assert via(uid,'get')['mine'][0]['id']==active['id']
refused(uid,'reschedule',id=active['id'],rev=active['rev'],tm=600)
refused(uid,'review_visit',id=active['id'],rating=5)
via(uid,'drop',id=active['id'],rev=active['rev'])
assert via(uid,'watch_booking')['active'] is None
print('Archive: Cyrillic search, manual records, private one-time reviews, block/unblock and existing bookings OK')
