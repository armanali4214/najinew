import os, time, secrets, hashlib, hmac, random, re
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Depends, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import mimetypes
from .database import connect, init_db

BASE = Path(__file__).resolve().parent.parent
FRONT = BASE / "frontend"
app = FastAPI(title="Naji API", version="0.3.0")
UPLOAD_DIR = BASE / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
ADMIN_KEY_FILE = Path(__file__).resolve().parent / "key.txt"
SECRET_KEY_FILE = Path(__file__).resolve().parent / ".secret_key"
if not SECRET_KEY_FILE.exists():
    SECRET_KEY_FILE.write_text(secrets.token_hex(32), encoding="utf-8")
def signing_secret():
    return os.getenv("NAJI_SECRET_KEY") or SECRET_KEY_FILE.read_text(encoding="utf-8").strip()
init_db()

def now(): return int(time.time())
def get_user(token: Optional[str]):
    if not token: raise HTTPException(401, "شناسه دستگاه پیدا نشد.")
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE device_token=?", (token,)).fetchone()
    if not row: raise HTTPException(401, "دستگاه شناسایی نشد؛ صفحه را تازه‌سازی کنید.")
    result = dict(row)
    until = int(result.get("banned_until") or 0)
    if until and (until == -1 or until > now()):
        detail = "این حساب به‌صورت دائم مسدود شده است." if until == -1 else f"این حساب تا {time.strftime('%Y/%m/%d %H:%M', time.localtime(until))} مسدود است."
        raise HTTPException(403, detail)
    return result

def current_user(x_device_token: Optional[str] = Header(default=None)):
    return get_user(x_device_token)

def user_by_id(uid):
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return dict(row) if row else None

def ensure_dm(db, a, b):
    rows = db.execute("""
      SELECT c.id FROM chats c
      JOIN chat_members m1 ON m1.chat_id=c.id AND m1.user_id=?
      JOIN chat_members m2 ON m2.chat_id=c.id AND m2.user_id=?
      WHERE c.kind='dm' LIMIT 1
    """, (a,b)).fetchone()
    if rows: return rows["id"]
    other = db.execute("SELECT name FROM users WHERE id=?", (b,)).fetchone()
    me = db.execute("SELECT name FROM users WHERE id=?", (a,)).fetchone()
    title = other["name"] if other else b
    cur = db.execute("INSERT INTO chats(kind,title,owner_id,created_at) VALUES('dm',?,?,?)",
                     (title,a,now()))
    cid = cur.lastrowid
    db.executemany("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",
                   [(cid,a,now()),(cid,b,now())])
    return cid

def chat_for_member(db, chat_id, uid):
    row = db.execute("SELECT 1 FROM chat_members WHERE chat_id=? AND user_id=?", (chat_id,uid)).fetchone()
    if not row: raise HTTPException(403, "عضو این گفتگو نیستید.")
    return db.execute("SELECT * FROM chats WHERE id=?", (chat_id,)).fetchone()

def plus_active(u): return int(u["plus_until"]) > now()

def ensure_global_chat(db):
    row = db.execute("SELECT id FROM chats WHERE kind='global' ORDER BY id LIMIT 1").fetchone()
    if row:
        return row["id"]
    cur = db.execute(
        "INSERT INTO chats(kind,title,avatar,owner_id,discoverable,created_at) VALUES('global','چت جهانی','',NULL,0,?)",
        (now(),)
    )
    return cur.lastrowid

def admin_ids():
    ids = set()
    try:
        for line in ADMIN_KEY_FILE.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split(maxsplit=1)
            if len(parts) == 2 and re.fullmatch(r"\d{10}", parts[0]):
                ids.add(parts[0])
    except OSError:
        pass
    return ids

def admin_token_valid(token, u):
    if not token:
        return False
    try:
        check_admin_token(token, u)
        return True
    except HTTPException:
        return False

class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    avatar: str = Field(default="", max_length=500)
    theme: str = "default"

class NewDM(BaseModel):
    target_id: str = Field(pattern=r"^\d{10}$")

class NewGroup(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    avatar: str = Field(default="", max_length=500)
    discoverable: bool = True

class SendMessage(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    message_type: str = "text"

class Transfer(BaseModel):
    amount: int = Field(ge=1, le=1000000)

class OrderRequest(BaseModel):
    product_key: str

class AdminLogin(BaseModel):
    password: str

class TimedBan(BaseModel):
    hours: int = Field(ge=0, le=87600)


@app.get("/")
def home(): return FileResponse(FRONT / "index.html")

@app.post("/api/upload")
async def upload_media(file: UploadFile = File(...), u=Depends(current_user)):
    allowed = {
        "image/jpeg", "image/png", "image/webp", "image/gif",
        "video/mp4", "video/webm", "audio/mpeg", "audio/mp4",
        "audio/ogg", "audio/wav", "audio/webm", "audio/aac"
    }
    content_type = (file.content_type or "").lower()
    if content_type not in allowed:
        raise HTTPException(415, "این نوع فایل پشتیبانی نمی‌شود.")
    data = await file.read(20 * 1024 * 1024 + 1)
    if not data or len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "حجم فایل باید حداکثر ۲۰ مگابایت باشد.")
    ext = Path(file.filename or "").suffix.lower()
    if not ext or len(ext) > 8:
        ext = mimetypes.guess_extension(content_type) or ".bin"
    safe_name = secrets.token_hex(16) + ext
    (UPLOAD_DIR / safe_name).write_bytes(data)
    kind = "image" if content_type.startswith("image/") else "video" if content_type.startswith("video/") else "audio"
    return {"url": f"/uploads/{safe_name}", "kind": kind, "name": Path(file.filename or safe_name).name}

@app.get("/api/bootstrap")
def bootstrap(x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    with connect() as db:
        global_id = ensure_global_chat(db)
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)", (global_id,u["id"],now()))
        # The global room represents the whole registered player base, including offline accounts.
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) SELECT ?,id,created_at FROM users", (global_id,))
        chats = db.execute("""
          SELECT c.id,c.kind,c.title,c.avatar,c.owner_id,c.discoverable,
            (SELECT COUNT(*) FROM chat_members cm WHERE cm.chat_id=c.id) AS member_count,
            (SELECT body FROM messages m WHERE m.chat_id=c.id ORDER BY id DESC LIMIT 1) AS last_message,
            (SELECT created_at FROM messages m WHERE m.chat_id=c.id ORDER BY id DESC LIMIT 1) AS last_time
          FROM chats c JOIN chat_members cm ON cm.chat_id=c.id
          WHERE cm.user_id=? ORDER BY CASE WHEN c.kind='global' THEN 0 ELSE 1 END, COALESCE(last_time,c.created_at) DESC
        """,(u["id"],)).fetchall()
        claim = db.execute("SELECT claimed_at FROM wheel_claims WHERE user_id=?", (u["id"],)).fetchone()
    active_admin = admin_token_valid(x_admin_token, u)
    return {"user": {**u, "plus": plus_active(u), "admin": active_admin},
            "admin_active": active_admin,
            "chats":[dict(x) for x in chats],
            "wheel_next": (claim["claimed_at"]+86400 if claim else 0),
            "server_time":now()}

@app.get("/api/users/{user_id}/profile")
def public_profile(user_id: str, x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    target = user_by_id(user_id)
    if not target:
        raise HTTPException(404, "کاربر پیدا نشد.")
    is_admin = admin_token_valid(x_admin_token, u)
    return {"id": target["id"], "name": target["name"], "avatar": target["avatar"],
            "plus": plus_active(target), "admin": is_admin}

@app.post("/api/profile")
def update_profile(data: ProfileUpdate, u=Depends(current_user)):
    if data.theme not in {"default","blue","purple","blackred","yellowred"}:
        raise HTTPException(400,"تم نامعتبر است.")
    with connect() as db:
        db.execute("UPDATE users SET name=?,avatar=?,theme=? WHERE id=?",
                   (data.name.strip(),data.avatar.strip(),data.theme,u["id"]))
    return {"ok":True}

@app.post("/api/wheel")
def spin_wheel(u=Depends(current_user)):
    with connect() as db:
        claim = db.execute("SELECT claimed_at FROM wheel_claims WHERE user_id=?", (u["id"],)).fetchone()
        if claim and now() < claim["claimed_at"]+86400:
            raise HTTPException(429,"گردونه هنوز آماده نیست.")
        prizes = [0,1,2,3,4,5]
        prize = random.choice(prizes)
        db.execute("INSERT OR REPLACE INTO wheel_claims(user_id,claimed_at) VALUES(?,?)",(u["id"],now()))
        db.execute("UPDATE users SET nobi=nobi+? WHERE id=?",(prize,u["id"]))
    return {"prize":prize,"next_at":now()+86400}

PRODUCTS = {
 "plus":("پلاس یک هفته‌ای",50000,{"nobi":15,"plus_days":7}),
 "normal":("بسته عادی",10000,{"nobi":10}),
 "special":("بسته خاص",28000,{"nobi":30}),
 "rare":("بسته کمیاب",55000,{"nobi":60}),
 "legendary":("بسته افسانه‌ای",90000,{"nobi":100,"plus_days":1}),
}

@app.post("/api/orders")
def create_order(data: OrderRequest, u=Depends(current_user)):
    raise HTTPException(503, "درگاه مایکت در دسترس نیست.")

@app.get("/api/groups/search")
def search_groups(q: str="", u=Depends(current_user)):
    with connect() as db:
        if q.strip():
            rows=db.execute("""SELECT c.id,c.title,c.avatar,c.created_at,
              (SELECT COUNT(*) FROM chat_members m WHERE m.chat_id=c.id) member_count
              FROM chats c WHERE c.kind='group' AND c.discoverable=1 AND (c.banned_until=0 OR (c.banned_until>0 AND c.banned_until<=?)) AND c.title LIKE ?
              ORDER BY member_count DESC LIMIT 30""", (now(),f"%{q[:40]}%",)).fetchall()
            return [dict(r) for r in rows]
        base = """SELECT c.id,c.title,c.avatar,c.created_at,
          (SELECT COUNT(*) FROM chat_members m WHERE m.chat_id=c.id) member_count,
          (SELECT COUNT(*) FROM messages x WHERE x.chat_id=c.id AND x.created_at>=?) recent_messages,
          (SELECT COUNT(*) FROM chat_members n WHERE n.chat_id=c.id AND n.joined_at>=?) recent_members
          FROM chats c WHERE c.kind='group' AND c.discoverable=1
           AND (c.banned_until=0 OR (c.banned_until>0 AND c.banned_until<=?))"""
        rows=[dict(r) for r in db.execute(base,(now()-7*86400,now()-7*86400,now())).fetchall()]
        top=sorted(rows,key=lambda x:x['member_count'],reverse=True)[:3]
        top_ids={x['id'] for x in top}
        growing=sorted((x for x in rows if x['id'] not in top_ids and x['recent_messages']>0 and x['recent_members']>0),key=lambda x:(x['recent_messages']*2+x['recent_members']*5,x['recent_messages'],x['recent_members']),reverse=True)[:5]
        used=top_ids|{x['id'] for x in growing}
        newest=sorted((x for x in rows if x['id'] not in used),key=lambda x:x['created_at'],reverse=True)[:2]
        return {"top":top,"growing":growing,"new":newest}

@app.post("/api/dm")
def create_dm(data: NewDM, u=Depends(current_user)):
    if data.target_id==u["id"]: raise HTTPException(400,"نمی‌توانید با خودتان گفتگو بسازید.")
    target=user_by_id(data.target_id)
    if not target: raise HTTPException(404,"کاربری با این شناسه پیدا نشد.")
    with connect() as db: cid=ensure_dm(db,u["id"],data.target_id)
    return {"chat_id":cid}

@app.post("/api/groups")
def create_group(data: NewGroup, u=Depends(current_user)):
    cost=5 if plus_active(u) else 20
    with connect() as db:
        fresh=db.execute("SELECT * FROM users WHERE id=?",(u["id"],)).fetchone()
        if fresh["nobi"]<cost: raise HTTPException(400,f"برای ساخت گروه {cost} نوبی لازم دارید.")
        db.execute("UPDATE users SET nobi=nobi-? WHERE id=?",(cost,u["id"]))
        cur=db.execute("""INSERT INTO chats(kind,title,avatar,owner_id,discoverable,created_at)
                          VALUES('group',?,?,?,?,?)""",(data.name.strip(),data.avatar.strip(),u["id"],int(data.discoverable),now()))
        cid=cur.lastrowid
        db.execute("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(cid,u["id"],now()))
    return {"chat_id":cid,"cost":cost}

@app.post("/api/groups/{chat_id}/join")
def join_group(chat_id:int,u=Depends(current_user)):
    with connect() as db:
        row=db.execute("SELECT * FROM chats WHERE id=? AND kind='group' AND discoverable=1 AND (banned_until=0 OR (banned_until>0 AND banned_until<=?))",(chat_id,now())).fetchone()
        if not row: raise HTTPException(404,"گروه پیدا نشد.")
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(chat_id,u["id"],now()))
    return {"ok":True}

@app.get("/api/chats/{chat_id}")
def get_messages(chat_id:int,x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"] == "group" and int(chat["banned_until"] or 0) and (int(chat["banned_until"]) == -1 or int(chat["banned_until"]) > now()):
            raise HTTPException(403, "این گروه موقتاً توسط مدیریت مسدود شده است.")
        rows=db.execute("""SELECT m.id,m.sender_id,m.body,m.message_type,m.amount,m.created_at,m.sender_is_admin,
                           u.name,u.avatar,u.plus_until
                           FROM messages m JOIN users u ON u.id=m.sender_id
                           WHERE m.chat_id=? ORDER BY m.id DESC LIMIT 100""",(chat_id,)).fetchall()
        members=db.execute("SELECT COUNT(*) n FROM chat_members WHERE chat_id=?",(chat_id,)).fetchone()["n"]
        owner_name=None
        if chat["owner_id"]:
            owner=db.execute("SELECT name FROM users WHERE id=?",(chat["owner_id"],)).fetchone()
            owner_name=owner["name"] if owner else None
    active_admin = admin_token_valid(x_admin_token, u)
    return {"chat":dict(chat),"messages":[dict(r) for r in reversed(rows)],
            "member_count":members,"owner_name":owner_name,"is_owner":chat["owner_id"]==u["id"],
            "admin_active":active_admin}

@app.post("/api/chats/{chat_id}/messages")
def send_message(chat_id:int,data:SendMessage,x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    if data.message_type not in {"text", "image", "video", "audio"}:
        raise HTTPException(400, "نوع پیام نامعتبر است.")
    if data.message_type != "text" and not data.body.startswith("/uploads/"):
        raise HTTPException(400, "نشانی رسانه معتبر نیست.")
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"] == "group" and int(chat["banned_until"] or 0) and (int(chat["banned_until"]) == -1 or int(chat["banned_until"]) > now()):
            raise HTTPException(403, "این گروه موقتاً توسط مدیریت مسدود شده است.")
        active_admin = admin_token_valid(x_admin_token, u)
        cur=db.execute("""INSERT INTO messages(chat_id,sender_id,body,message_type,sender_is_admin,created_at)
                          VALUES(?,?,?,?,?,?)""",(chat_id,u["id"],data.body.strip(),data.message_type,int(active_admin),now()))
        db.execute("UPDATE chats SET title=title WHERE id=?",(chat_id,))
    return {"id":cur.lastrowid}

@app.post("/api/chats/{chat_id}/transfer")
def transfer(chat_id:int,data:Transfer,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="dm": raise HTTPException(400,"انتقال نوبی فقط در گفتگوی خصوصی ممکن است.")
        other=db.execute("SELECT user_id FROM chat_members WHERE chat_id=? AND user_id<>?",(chat_id,u["id"])).fetchone()
        if not other: raise HTTPException(400,"گیرنده پیدا نشد.")
        sender=db.execute("SELECT nobi,name FROM users WHERE id=?",(u["id"],)).fetchone()
        if sender["nobi"]<data.amount: raise HTTPException(400,"موجودی نوبی کافی نیست.")
        db.execute("UPDATE users SET nobi=nobi-? WHERE id=?",(data.amount,u["id"]))
        db.execute("UPDATE users SET nobi=nobi+? WHERE id=?",(data.amount,other["user_id"]))
        receiver=db.execute("SELECT name FROM users WHERE id=?",(other["user_id"],)).fetchone()
        body=f"{sender['name']} برای {receiver['name']}، {data.amount} نوبی فرستاد."
        db.execute("""INSERT INTO messages(chat_id,sender_id,body,message_type,amount,created_at)
                      VALUES(?,?,?,'gift',?,?)""",(chat_id,u["id"],body,data.amount,now()))
    return {"ok":True}


class ThemePurchase(BaseModel):
    theme: str

@app.post("/api/themes/purchase")
def purchase_theme(data: ThemePurchase, u=Depends(current_user)):
    costs = {"blackred": 2, "yellowred": 1}
    if data.theme not in costs:
        raise HTTPException(400, "این تم نیازی به خرید ندارد.")
    cost = costs[data.theme]
    with connect() as db:
        fresh = db.execute("SELECT nobi,name,avatar FROM users WHERE id=?", (u["id"],)).fetchone()
        if fresh["nobi"] < cost:
            raise HTTPException(400, "نوبی کافی نیست.")
        db.execute("UPDATE users SET nobi=nobi-?,theme=? WHERE id=?", (cost,data.theme,u["id"]))
    return {"ok": True}

@app.post("/api/admin/login")
def admin_login(data:AdminLogin,u=Depends(current_user)):
    allowed = {}
    try:
        for line in ADMIN_KEY_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(maxsplit=1)
            if len(parts) == 2 and re.fullmatch(r"\d{10}", parts[0]):
                allowed[parts[0]] = parts[1]
    except OSError:
        raise HTTPException(503, "فایل backend/key.txt پیدا نشد.")
    expected = allowed.get(u["id"])
    if not expected or not hmac.compare_digest(data.password, expected):
        raise HTTPException(403, "شناسه یا رمز اجازه ورود به پنل مدیریت را ندارد.")
    # Short-lived signed token; in production use a proper session store and HTTPS.
    expiry=now()+3600
    raw=f"{u['id']}:{expiry}"
    sig=hmac.new(signing_secret().encode(),raw.encode(),hashlib.sha256).hexdigest()
    return {"admin_token":raw+":"+sig,"expires_at":expiry}

def check_admin_token(token,u):
    try:
        uid,expiry,sig=token.split(":")
        raw=f"{uid}:{expiry}"
        expected=hmac.new(signing_secret().encode(),raw.encode(),hashlib.sha256).hexdigest()
        if uid!=u["id"] or int(expiry)<now() or not hmac.compare_digest(sig,expected): raise ValueError()
        return True
    except Exception: raise HTTPException(403,"دسترسی ادمین معتبر نیست.")

@app.get("/api/admin/orders")
def admin_orders(x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    check_admin_token(x_admin_token or "",u)
    with connect() as db:
        rows=db.execute("""SELECT o.*,u.name,u.id AS buyer_id FROM orders o JOIN users u ON u.id=o.user_id
                           ORDER BY o.id DESC LIMIT 100""").fetchall()
    return [dict(r) for r in rows]

# سفارش‌ها فقط برای مشاهده در پنل مدیریت هستند.
# تأیید/رد دستی عمداً حذف شده است؛ فعال‌سازی باید فقط پس از اعتبارسنجی
# رسید خرید رسمی مایکت در مسیر پرداخت امن انجام شود.

@app.post("/api/admin/users/{user_id}/ban")
def admin_ban_user(user_id: str, data: TimedBan, x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    check_admin_token(x_admin_token or "", u)
    if user_id == u["id"]:
        raise HTTPException(400, "امکان مسدودکردن حساب خودتان وجود ندارد.")
    until = -1 if data.hours == 0 else now() + data.hours * 3600
    with connect() as db:
        target = db.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
        if not target: raise HTTPException(404, "کاربر پیدا نشد.")
        db.execute("UPDATE users SET banned_until=?,name='حساب بن‌شده',avatar='' WHERE id=?", (until,user_id))
        # Remove the user's visible content and memberships. Keep the account row
        # for referential integrity of historical orders and moderation records.
        media_rows = db.execute("SELECT body FROM messages WHERE sender_id=? AND message_type IN ('image','video','audio')", (user_id,)).fetchall()
        for media in media_rows:
            body = str(media["body"] or "")
            if body.startswith("/uploads/"):
                media_path = UPLOAD_DIR / Path(body).name
                try: media_path.unlink(missing_ok=True)
                except OSError: pass
        db.execute("DELETE FROM messages WHERE sender_id=?", (user_id,))
        db.execute("DELETE FROM chat_members WHERE user_id=?", (user_id,))
        db.execute("DELETE FROM wheel_claims WHERE user_id=?", (user_id,))
    return {"ok": True, "banned_until": until}

@app.get("/api/admin/groups")
def admin_groups(x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    check_admin_token(x_admin_token or "", u)
    with connect() as db:
        rows=db.execute("""SELECT c.id,c.title,c.avatar,c.owner_id,c.banned_until,
          (SELECT COUNT(*) FROM chat_members m WHERE m.chat_id=c.id) member_count
          FROM chats c WHERE c.kind='group' ORDER BY c.id DESC""").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/admin/groups/{chat_id}/ban")
def admin_ban_group(chat_id: int, data: TimedBan, x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    check_admin_token(x_admin_token or "", u)
    until = -1 if data.hours == 0 else now() + data.hours * 3600
    with connect() as db:
        row=db.execute("SELECT id FROM chats WHERE id=? AND kind='group'",(chat_id,)).fetchone()
        if not row: raise HTTPException(404,"گروه پیدا نشد.")
        db.execute("UPDATE chats SET banned_until=? WHERE id=?",(until,chat_id))
    return {"ok":True,"banned_until":until}

@app.delete("/api/groups/{chat_id}")
def delete_group(chat_id: int, u=Depends(current_user)):
    with connect() as db:
        row=db.execute("SELECT owner_id,kind FROM chats WHERE id=?",(chat_id,)).fetchone()
        if not row or row["kind"] != "group": raise HTTPException(404,"گروه پیدا نشد.")
        if row["owner_id"] != u["id"]: raise HTTPException(403,"فقط مالک گروه می‌تواند آن را حذف کند.")
        media_rows = db.execute("SELECT body FROM messages WHERE chat_id=? AND message_type IN ('image','video','audio')", (chat_id,)).fetchall()
        for media in media_rows:
            body = str(media["body"] or "")
            if body.startswith("/uploads/"):
                media_path = UPLOAD_DIR / Path(body).name
                try: media_path.unlink(missing_ok=True)
                except OSError: pass
        db.execute("DELETE FROM chats WHERE id=?",(chat_id,))
    return {"ok":True}

@app.get("/api/me")
def me(u=Depends(current_user)):
    return {**u,"plus":plus_active(u)}

@app.post("/api/device")
def device(x_device_token:Optional[str]=Header(default=None)):
    # Reuse a valid browser-local token. If its database record was lost,
    # issue a fresh device identity instead of returning a permanent 401.
    if x_device_token:
        with connect() as db:
            existing = db.execute("SELECT id FROM users WHERE device_token=?", (x_device_token,)).fetchone()
        if existing:
            return {"token":x_device_token,"user_id":existing["id"]}
    token=secrets.token_urlsafe(32)
    with connect() as db:
        while True:
            uid=f"{random.randint(0,9999999999):010d}"
            if not db.execute("SELECT 1 FROM users WHERE id=?",(uid,)).fetchone(): break
        db.execute("INSERT INTO users(id,device_token,created_at) VALUES(?,?,?)",(uid,token,now()))
        global_id = ensure_global_chat(db)
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(global_id,uid,now()))
    return {"token":token,"user_id":uid}

app.mount("/static",StaticFiles(directory=FRONT),name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
