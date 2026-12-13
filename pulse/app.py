"""PULSE — local, single-server ticketing demo."""
import sys, os, re, secrets, sqlite3, io, time, threading, webbrowser, hashlib
from pathlib import Path
from datetime import date, timedelta
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor'))
from flask import Flask, request, g, jsonify, send_file
from werkzeug.security import generate_password_hash,check_password_hash
from waitress import serve
import segno
app=Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=24000,TRUSTED_HOSTS=['127.0.0.1','localhost'])
HOME=Path(os.environ.get('PULSE_DATA',Path.home()/'.pulse-local'))
HOME.mkdir(parents=True,exist_ok=True)
DB=HOME/'pulse.db'
PORT=int(os.environ.get('PULSE_PORT',8787))
URL=f'http://127.0.0.1:{PORT}'
def connect():
    db=sqlite3.connect(DB,timeout=10,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute('pragma foreign_keys=on')
    return db
def init():
    db=connect()
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,name TEXT,pass TEXT,admin INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid REFERENCES users(id),expiry INTEGER);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,title TEXT,genre TEXT,venue TEXT,day TEXT,hour TEXT,img INTEGER,price INTEGER,info TEXT,artists TEXT);
    CREATE TABLE IF NOT EXISTS likes(uid REFERENCES users(id),eid REFERENCES events(id),PRIMARY KEY(uid,eid));
    CREATE TABLE IF NOT EXISTS places(eid REFERENCES events(id),seat INTEGER,uid REFERENCES users(id),expiry INTEGER,code TEXT UNIQUE,amount INTEGER,used INTEGER DEFAULT 0,created INTEGER,PRIMARY KEY(eid,seat));
    CREATE TABLE IF NOT EXISTS attempts(email TEXT,ts INTEGER);
    """)
    db.execute('BEGIN IMMEDIATE')
    if not db.execute('SELECT count(*) FROM events').fetchone()[0]:
        base=date.today()+timedelta(days=12)
        base+=timedelta(days=(4-base.weekday())%7)
        items=[
        ('Neon Shift','Электроника','Сцена 01',0,'21:00',12,2400,'Шесть часов электроники внутри световой инсталляции. Пространственный звук, живые синтезаторы и проекции, которые реагируют на ритм.','KERA / SIGMA / NØR'),
        ('Дикий ток','Инди','Ангар 7',1,'19:30',10,1700,'Гитарный вечер в бывшем трамвайном депо. Три группы, два новых альбома и длинный финальный джем.','Тихий час / Март / Встречные'),
        ('Solaris','Лайв','Крыша',2,'18:00',0,3100,'На закате струнный квартет встречается с модульным синтезатором. Концерт под открытым небом.','ALTO / Iva'),
        ('Orbit 360','Электроника','Ангар 7',0,'23:00',4,1950,'Сцена в центре зала, объёмный звук и световые волны под сводами ангара.','Loom / Rosa / Mira'),
        ('Точка джаза','Джаз','Сцена 01',1,'17:00',7,2200,'Фортепиано, контрабас и ударные в камерном зале. Вторую часть программы музыканты собирают вместе со зрителями.','Трио Север / Лина'),
        ('Afterglow','Инди','Крыша',0,'18:30',6,1600,'Вечер независимой музыки с акустическим сетом и панорамой города.','Bliss / Туман'),
        ('Пульсар','Лайв','Сцена 01',2,'21:00',2,2600,'Финальное мультимедийное шоу фестиваля. Хор, медные духовые и сто световых приборов.','Хор Полюс / PLS Ensemble'),
        ('Low Tide','Электроника','Крыша',1,'22:00',5,1800,'Медленный хаус на открытом воздухе, аналоговые текстуры и шум прибоя.','Tori / Kai'),
        ('Blue Room','Джаз','Ангар 7',2,'16:00',16,1500,'Сессия на стыке соула и джаза. Музыканты исполнят импровизации на темы из кино.','Trio Blue / Вега')]
        for title,genre,venue,d,h,img,p,info,artists in items:
            db.execute('INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?,?,?)',(title,genre,venue,str(base+timedelta(days=d)),h,img,p,info,artists))
        db.execute("INSERT INTO users VALUES(1,'seed.invalid','Демо',NULL,0)")
        for i in range(1,10):
            for seat in range(1,97):
                if (seat*43+i*7)%97 < 12+3*i:
                    db.execute('INSERT INTO places VALUES(?,?,1,NULL,?,?,?,?)',(i,seat,secrets.token_hex(12),amount(items[i-1][6],seat),int(seat%4==0),int(time.time())-seat*5400))
    db.commit()
    db.close()
def amount(p,s):return p+(900 if s<=24 else 400 if s<=60 else 0)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def one(sql,*args):return g.db.execute(sql,args).fetchone()
def many(sql,*args):return [dict(x) for x in g.db.execute(sql,args)]
class Problem(Exception):pass
def require(cond,text):
    if not cond: raise Problem(text)
@app.errorhandler(Problem)
def fail(e):
    g.db.rollback()
    return jsonify(error=str(e)),400
@app.before_request
def start():
    if not request.path.startswith('/api/'):return
    g.db=connect()
    g.now=int(time.time())
    g.token=digest(request.cookies.get('pulse',''))
    if request.method=='POST':
        require(request.is_json and request.headers.get('X-Pulse')=='1','Неверный запрос')
        require(not request.origin or request.origin==request.host_url.rstrip('/'),'Проверьте адрес сайта')
        g.data=request.get_json(silent=True)
        require(isinstance(g.data,dict),'Неверный формат')
        g.db.execute('BEGIN IMMEDIATE')
        g.db.execute('DELETE FROM places WHERE expiry<=?',(g.now,))
        g.db.execute('DELETE FROM sessions WHERE expiry<=?',(g.now,))
    g.user=one('SELECT id,name,email,admin FROM users JOIN sessions ON uid=id WHERE token=? AND expiry>?',g.token,g.now)
    g.uid=g.user['id'] if g.user else -1
@app.after_request
def finish(r):
    if 'db' in g:
        if r.status_code<400:g.db.commit()
        else:g.db.rollback()
        r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self';style-src 'self' 'unsafe-inline';img-src 'self' data:;frame-ancestors 'none';base-uri 'none'"
    return r
@app.teardown_request
def close(e):
    if 'db' in g:g.db.close()
@app.get('/')
def home():return app.send_static_file('index.html')
def member():require(g.user is not None,'Войдите в аккаунт')
def admin():
    member()
    require(g.user['admin'],'Нужна роль организатора')
def txt(k,limit):
    v=g.data.get(k)
    require(isinstance(v,str) and 0<len(v.strip())<=limit,'Проверьте заполнение полей')
    return v.strip()
def event(i):
    require(type(i)==int,'Неверный номер')
    item=one('SELECT * FROM events WHERE id=?',i)
    require(item,'Событие не найдено')
    return item
@app.get('/api/state')
def state():
    shows=many('''SELECT e.*,96-count(p.seat) free FROM events e LEFT JOIN places p ON e.id=p.eid AND (p.expiry IS NULL OR p.expiry>?) GROUP BY e.id ORDER BY e.id''',g.now)
    return jsonify(user=dict(g.user) if g.user else None,events=shows,likes=[x['eid'] for x in many('SELECT eid FROM likes WHERE uid=?',g.uid)],tickets=many('SELECT eid,seat,amount,code,used,created FROM places WHERE uid=? AND code IS NOT NULL ORDER BY created DESC,seat',g.uid))
@app.post('/api/<action>')
def post(action):
    d=g.data
    if action in ('login','register','guest'):
        if action=='guest':
            uid=g.db.execute("INSERT INTO users(email,name) VALUES(?,'Гость')",(secrets.token_hex(10)+'.guest',)).lastrowid
        else:
            email=txt('email',170).lower()
            require(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email),'Проверьте адрес почты')
            pw=d.get('password')
            require(isinstance(pw,str) and 8<=len(pw)<=128,'Пароль должен содержать от 8 до 128 символов')
            u=one('SELECT * FROM users WHERE email=?',email)
            if action=='register':
                require(not u,'Этот адрес уже занят')
                uid=g.db.execute('INSERT INTO users(email,name,pass) VALUES(?,?,?)',(email,txt('name',35),generate_password_hash(pw))).lastrowid
            else:
                g.db.execute('DELETE FROM attempts WHERE ts<?',(g.now-300,))
                require(one('SELECT count(*) FROM attempts WHERE email=?',email)[0]<8,'Повторите вход через 5 минут')
                if not u or not u['pass'] or not check_password_hash(u['pass'],pw):
                    g.db.execute('INSERT INTO attempts VALUES(?,?)',(email,g.now))
                    g.db.commit()
                    raise Problem('Проверьте почту и пароль')
                uid=u['id']
        token=secrets.token_urlsafe(32)
        g.db.execute('DELETE FROM sessions WHERE token=?',(g.token,))
        g.db.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(token),uid,g.now+604800))
        r=jsonify(ok=True)
        r.set_cookie('pulse',token,max_age=604800,httponly=True,samesite='Strict')
        return r
    if action=='logout':
        g.db.execute('DELETE FROM sessions WHERE token=?',(g.token,))
        r=jsonify(ok=True);r.delete_cookie('pulse');return r
    member()
    if action=='like':
        i=event(d.get('id'))['id']
        if not g.db.execute('DELETE FROM likes WHERE uid=? AND eid=?',(g.uid,i)).rowcount:g.db.execute('INSERT INTO likes VALUES(?,?)',(g.uid,i))
    elif action=='hold':
        item=event(d.get('id'));i=item['id'];seats=d.get('seats')
        require(item['day']>=str(date.today()),'Событие завершилось')
        require(type(seats)==list and 0<len(seats)<=6 and all(type(s)==int and 1<=s<=96 for s in seats) and len(set(seats))==len(seats),'Выберите от 1 до 6 мест')
        g.db.execute('DELETE FROM places WHERE uid=? AND expiry IS NOT NULL',(g.uid,))
        try:
            for s in seats:g.db.execute('INSERT INTO places(eid,seat,uid,expiry,amount) VALUES(?,?,?,?,?)',(i,s,g.uid,g.now+300,amount(item['price'],s)))
        except sqlite3.IntegrityError:raise Problem('Место уже занято. Обновите схему и выберите другое.')
        return jsonify(seconds=300)
    elif action=='release':
        g.db.execute('DELETE FROM places WHERE uid=? AND expiry IS NOT NULL',(g.uid,))
    elif action=='checkout':
        rows=many('SELECT * FROM places WHERE uid=? AND expiry IS NOT NULL',g.uid)
        require(rows and all(r['eid']==d.get('id') for r in rows) and sorted(r['seat'] for r in rows)==d.get('seats'),'Резерв истёк или изменился. Выберите места заново.')
        for r in rows:g.db.execute('UPDATE places SET code=?,expiry=NULL,created=? WHERE eid=? AND seat=?',(secrets.token_hex(12),g.now,r['eid'],r['seat']))
    elif action=='refund':
        require(g.db.execute('DELETE FROM places WHERE uid=? AND code=? AND used=0',(g.uid,txt('code',32))).rowcount,'Нельзя вернуть использованный билет')
    elif action=='scan':
        admin()
        code=txt('code',32).lower()
        t=one('SELECT * FROM places WHERE code=?',code)
        require(t,'Билет не найден')
        require(not t['used'],'Этот билет уже использован')
        g.db.execute('UPDATE places SET used=1 WHERE code=?',(code,))
        return jsonify(eid=t['eid'],seat=t['seat'])
    elif action=='create':
        admin()
        p=d.get('price');day=txt('day',10);h=txt('hour',5)
        try:require(date.fromisoformat(day)>=date.today() and len(day)==10,'Выберите будущую дату')
        except ValueError:raise Problem('Проверьте дату')
        require(re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',h) and type(p)==int and 100<=p<=500000,'Проверьте время и цену')
        img=d.get('img');require(img in [12,0,10,2,7,5,16,6,9,4,8,1] and type(img)==int,'Выберите фото')
        g.db.execute('INSERT INTO events(title,genre,venue,day,hour,img,price,info,artists) VALUES(?,?,?,?,?,?,?,?,?)',(txt('title',45),txt('genre',22),txt('venue',30),day,h,img,p,txt('info',450),txt('artists',100)))
    else:raise Problem('Неизвестный запрос')
    return jsonify(ok=True)
@app.get('/api/hall/<int:i>')
def hall(i):
    event(i)
    mine=many('SELECT seat,expiry FROM places WHERE uid=? AND eid=? AND expiry>? ORDER BY seat',g.uid,i,g.now)
    return jsonify(mine=[v['seat'] for v in mine],remaining=mine[0]['expiry']-g.now if mine else 0,taken=[r['seat'] for r in many('SELECT seat FROM places WHERE eid=? AND (code IS NOT NULL OR (uid!=? AND expiry>?))',i,g.uid,g.now)])
@app.get('/api/qr/<code>')
def qr(code):
    member();require(one('SELECT seat FROM places WHERE uid=? AND code=?',g.uid,code),'Билет не найден')
    buf=io.BytesIO();segno.make(code,micro=False).save(buf,kind='png',scale=10);buf.seek(0)
    return send_file(buf,mimetype='image/png')
@app.get('/api/stats')
def stats():
    admin()
    return jsonify(rows=many('SELECT eid,count(*) sold,sum(amount) total,sum(used) arrivals FROM places WHERE code IS NOT NULL GROUP BY eid'),people=one('SELECT count(*) FROM users WHERE id>1 AND admin=0')[0])
def organizer():
    db=connect();pw=secrets.token_urlsafe(12)
    db.execute("INSERT INTO users(email,name,pass,admin) VALUES('team@pulse.local','Команда',?,1) ON CONFLICT(email) DO UPDATE SET pass=excluded.pass,admin=1",(generate_password_hash(pw),))
    db.execute('DELETE FROM sessions WHERE uid=(SELECT id FROM users WHERE admin=1)')
    db.close()
    return pw
if __name__=='__main__':
    init()
    if '--organizer' in sys.argv:
        print('PULSE | team@pulse.local | New password:',organizer())
        sys.exit(0)
    import socket
    with socket.socket() as test:
        if test.connect_ex(('127.0.0.1',PORT))==0:
            print('Port in use. If PULSE is running, open',URL)
            sys.exit(1)
    password=organizer()
    print(f'PULSE {URL}\nOrganizer: team@pulse.local\nPassword for this run: {password}',flush=True)
    if '--quiet' not in sys.argv:threading.Timer(1.0,lambda:webbrowser.open(URL)).start()
    serve(app,host='127.0.0.1',port=PORT,threads=6,max_request_body_size=32000)

