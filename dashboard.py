import base64, hmac, html, json, os
from urllib.parse import urlsplit
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "config.json")
# key: (section, label, default)
FIELDS = {
 "welcome_on": ("Messages", "Send welcome messages", True),
 "welcome_msg": ("Messages", "Welcome ({user}, {server})", "Welcome {user}! Head to the verify channel. 🐾"),
 "verify_panel": ("Messages", "Verify panel", "Press the button to get access."),
 "verify_reply": ("Messages", "After verifying", "Welcome home! 🐾"),
 "quar_panel": ("Messages", "Quarantine panel", "You're in quarantine. Open a ticket to talk to staff."),
 "ticket_msg": ("Messages", "New ticket ({user}, {server})", "{user} explain why you should be let in. Staff: use /release_user or /ban."),
 "automod_on": ("Auto-mod", "Auto-mod enabled", True),
 "block_invites": ("Auto-mod", "Block invite links", True),
 "blocked": ("Auto-mod", "Blocked domains, one per line", "grabify.link\niplogger.org"),
 "max_mentions": ("Auto-mod", "Max mentions per message", 5),
 "spam_count": ("Auto-mod", "Spam: this many messages", 5),
 "spam_secs": ("Auto-mod", "Spam: within seconds", 6),
 "warn_limit": ("Auto-mod", "Warnings before timeout", 3),
 "timeout_min": ("Auto-mod", "Timeout minutes (max 40320)", 60),
 "min_days": ("Joins", "Minimum account age in days", int(os.getenv("MIN_ACCOUNT_DAYS", "7"))),
 "raid_joins": ("Joins", "Raid: more than this many joins", 5),
 "raid_secs": ("Joins", "Raid: within seconds", 30),
 "raid_min": ("Joins", "Raid mode lasts minutes", 10),
 "ai_on": ("AI", "AI flagging enabled", True),
 "model": ("AI", "Ollama model", os.getenv("OLLAMA_MODEL", "llama3.2:3b")),
 "ai_rules": ("AI", "What the AI should flag", "Flag only harassment, hate, threats, scams or sexual content. Casual swearing is fine."),
 "new_role": ("Names", "New member role", "Booting Up"),
 "member_role": ("Names", "Verified role", "Online"),
 "quar_role": ("Names", "Quarantine role", "Quarantine"),
 "staff_roles": ("Names", "Staff roles, comma separated", "Admin Protocol, Firewall, Debug Unit"),
 "welcome_ch": ("Names", "Welcome channel", "welcome"),
 "verify_ch": ("Names", "Verify channel", "verify"),
 "log_ch": ("Names", "Log channel", "mod-log"),
 "report_ch": ("Names", "Reports channel", "reports"),
}
cfg = {k: v[2] for k, v in FIELDS.items()}
if os.path.exists(FILE):
    with open(FILE) as f:
        cfg.update(json.load(f))

def save(form):
    for k, (_, _, default) in FIELDS.items():
        v = form.get(k, "").replace("\r", "").strip()
        if isinstance(default, bool):
            cfg[k] = k in form
        elif isinstance(default, int):
            if v.isdigit():
                cfg[k] = min(max(int(v), 0 if k == "min_days" else 1), 40320)
        elif v or k in ("blocked", "model"):
            cfg[k] = v[:1500]
    with open(FILE + ".tmp", "w") as f:
        json.dump(cfg, f, indent=2)
    os.replace(FILE + ".tmp", FILE)

CSS = """<meta name=viewport content="width=device-width,initial-scale=1"><title>Home Ground</title><style>
body{font-family:system-ui;background:#0d1117;color:#e6edf3;max-width:640px;margin:auto;padding:16px}
h1,h2{color:#00e5ff}fieldset{border:1px solid #30363d;border-radius:10px;margin:0 0 16px}
label{display:block;margin:10px 0}input:not([type=checkbox]),textarea{width:100%;box-sizing:border-box;
background:#161b22;color:inherit;border:1px solid #30363d;border-radius:6px;padding:8px}
button{background:#00b8d4;border:0;border-radius:6px;padding:8px 16px;cursor:pointer}</style>"""

def field(k):
    _, label, default = FIELDS[k]
    v = html.escape(str(cfg[k]))
    if isinstance(default, bool):
        return f"<label><input type=checkbox name={k} {'checked' if cfg[k] else ''}> {label}</label>"
    if isinstance(default, int):
        return f"<label>{label}<input type=number name={k} value='{v}'></label>"
    return f"<label>{label}<textarea name={k} rows=2>{v}</textarea></label>"

async def start(bot, db, release, guild_id):
    password = os.getenv("DASHBOARD_PASSWORD", "")
    if not password:
        return print("Dashboard off: set DASHBOARD_PASSWORD in .env")

    @web.middleware
    async def auth(req, handler):
        try:
            raw = base64.b64decode(req.headers["Authorization"].split()[1])
            ok = hmac.compare_digest(raw.split(b":", 1)[1], password.encode())
        except Exception:
            ok = False
        if not ok:
            return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Home Ground"'})
        # block other websites from submitting forms with your saved login
        if req.method == "POST" and urlsplit(req.headers.get("Origin", "")).netloc != req.host:
            return web.Response(status=403)
        return await handler(req)

    def name(uid):
        g = bot.get_guild(guild_id)
        m = g and g.get_member(uid)
        return html.escape(f"{m.display_name} ({uid})" if m else str(uid))

    async def index(req):
        out = [CSS, "<h1>Home Ground</h1><p>", "Bot online" if bot.is_ready() else "Bot connecting", "</p><form method=post action=/save>"]
        for section in dict.fromkeys(v[0] for v in FIELDS.values()):
            out.append(f"<fieldset><legend>{section}</legend>")
            out += [field(k) for k, v in FIELDS.items() if v[0] == section]
            out.append("</fieldset>")
        out.append("<button>Save</button></form><h2>Quarantined</h2>")
        for (uid,) in db.execute("SELECT user FROM quar").fetchall():
            out.append(f"<form method=post action=/release><input type=hidden name=id value={uid}>{name(uid)} <button>Release</button></form>")
        out.append("<h2>Warnings</h2>")
        for uid, n in db.execute("SELECT user, COUNT(*) FROM warns GROUP BY user").fetchall():
            out.append(f"<form method=post action=/clear><input type=hidden name=id value={uid}>{name(uid)}: {n} <button>Clear</button></form>")
        return web.Response(text="".join(out), content_type="text/html")

    async def do_save(req):
        save(await req.post())
        raise web.HTTPSeeOther("/")

    async def do_release(req):
        uid = int((await req.post())["id"])
        g = bot.get_guild(guild_id)
        m = g and g.get_member(uid)
        if m:
            await release(m)
        else:
            with db: db.execute("DELETE FROM quar WHERE user=?", (uid,))
        raise web.HTTPSeeOther("/")

    async def do_clear(req):
        uid = int((await req.post())["id"])
        with db: db.execute("DELETE FROM warns WHERE user=?", (uid,))
        raise web.HTTPSeeOther("/")

    app = web.Application(middlewares=[auth])
    app.add_routes([web.get("/", index), web.post("/save", do_save),
                    web.post("/release", do_release), web.post("/clear", do_clear)])
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("DASHBOARD_PORT", "8080"))
    await web.TCPSite(runner, "0.0.0.0", port).start()
    print(f"Dashboard on port {port}")
