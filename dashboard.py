import base64, hmac, html, json, os
from urllib.parse import urlsplit
from aiohttp import web

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
FIELDS, cfg = {}, {}

def add(tab, *rows):
    for key, label, default in rows:
        FIELDS[key] = (tab, label, default); cfg[key] = default

add("Messages", ("welcome_on", "Send welcome messages", True),
    ("welcome_msg", "Welcome ({user}, {server})", "Welcome {user}! Head to the verify channel. 🐾"),
    ("verify_panel", "Verify panel", "Press the button to get access."),
    ("verify_reply", "After verifying", "Welcome home! 🐾"),
    ("quar_panel", "Quarantine panel", "You're in quarantine. Open a ticket to talk to staff."),
    ("ticket_msg", "New ticket ({user}, {server})", "{user} explain why you should be let in. Staff: use /release_user or /ban."))
add("Messages", ("rules_ch", "Rules channel", "rules"),
    ("rules_title", "Rules embed title", "📜 Nyrox's Home Ground Rules"),
    ("rules_text", "Rules", "1. **No spam.** Don't flood chats, emojis or pings.\n2. **No slurs or hate speech.** Racism and discrimination aren't tolerated.\n3. **No NSFW content.** Includes images, links, roleplay, profile pictures and names.\n4. **No promotion.** No ads for servers, socials or products, also not in DMs.\n5. **No AI-generated media.** Art, images, videos or audio.\n6. **Listen to the admins and mods.** Disagree? Talk to them calmly.\n7. **No drama.** Keep personal beefs out of the server.\n8. **Don't be toxic.** Be kind and respect each other.\n9. **Be mindful of minors.** Keep it age-appropriate and report bad behaviour to staff.\n10. **Have fun!** 🐾\n\n*Breaking the rules can get you a warning, timeout, kick or ban.*"))
add("Protection", ("automod_on", "Auto-mod", True), ("block_invites", "Block invite links", True),
    ("blocked", "Blocked domains, one per line", "grabify.link\niplogger.org"),
    ("max_mentions", "Max mentions per message", 5), ("spam_count", "Spam: messages", 5),
    ("spam_secs", "Spam: within seconds", 6), ("warn_limit", "Warnings before timeout", 3),
    ("timeout_min", "Timeout minutes", 60), ("min_days", "Minimum account age (days)", int(os.getenv("MIN_ACCOUNT_DAYS", "7"))),
    ("raid_joins", "Raid: more than this many joins", 5), ("raid_secs", "Raid: within seconds", 30),
    ("raid_min", "Raid mode minutes", 10), ("ai_on", "AI flagging", True),
    ("model", "Ollama model", os.getenv("OLLAMA_MODEL", "llama3.2:3b")),
    ("ai_rules", "What the AI flags", "Flag only harassment, hate, threats, scams or sexual content. Casual swearing is fine."))
add("Roles", ("roles_ch", "Role picker channel", "pick-your-roles"),
    ("species_title", "Species title", "🤖 Choose your species"),
    ("species_roles", "Species: emoji|role|colour", "🤖|Protogen|18FFFF\n⚙️|Synth|EA80FC\n🌿|Organic|A1887F"),
    ("interests_title", "Interests title", "🎨 What are you into?"),
    ("interests_roles", "Interests: emoji|role|colour", "🖌️|Pixel Artist|FF80AB\n🎮|Gamer Module|76FF03\n🎵|Audio Driver|448AFF\n🔧|Tinkerer|FF6E40"),
    ("pings_title", "Pings title", "🔔 Which pings do you want?"),
    ("pings_roles", "Pings: emoji|role|colour", "📢|Ping Receiver|90A4AE\n🎉|Event Signal|FFFF00"))
add("Names", ("new_role", "New member role", "Booting Up"), ("member_role", "Verified role", "Online"),
    ("quar_role", "Quarantine role", "Quarantine"), ("staff_roles", "Staff roles, comma separated", "Admin Protocol, Firewall, Debug Unit"),
    ("welcome_ch", "Welcome channel", "welcome"), ("verify_ch", "Verify channel", "verify"),
    ("log_ch", "Log channel", "mod-log"), ("report_ch", "Reports channel", "reports"))

try:
    with open(FILE) as f: cfg.update(json.load(f))
except FileNotFoundError: pass
except ValueError: print("config.json is damaged, using defaults")

def save(form):
    for k, (_, _, default) in FIELDS.items():
        v = form.get(k, "").replace("\r", "").strip()
        if isinstance(default, bool): cfg[k] = k in form
        elif isinstance(default, int):
            if v.isdecimal(): cfg[k] = min(max(int(v), k != "min_days"), 100 if k == "spam_count" else 40320)
        elif v or k in ("blocked", "model"): cfg[k] = v[:1500]
    with open(FILE + ".tmp", "w") as f: json.dump(cfg, f, indent=2)
    os.replace(FILE + ".tmp", FILE)

HEAD = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Home Ground</title><style>
body{font:15px system-ui;background:#0b0f17;color:#e6edf3;max-width:820px;margin:auto;padding:12px}
h1{color:#00e5ff;font-size:20px}nav{display:flex;gap:6px;flex-wrap:wrap}button{background:#1b2332;color:inherit;border:0;border-radius:8px;padding:8px 14px;cursor:pointer}
.on,.go{background:#00b8d4;color:#001015}section{display:none;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin:12px 0}section.show{display:grid}
label,.card{display:block;background:#121826;border:1px solid #232d40;border-radius:10px;padding:10px}
input:not([type=checkbox]),textarea{display:block;width:100%;box-sizing:border-box;margin-top:6px;background:#0b0f17;color:inherit;border:1px solid #232d40;border-radius:6px;padding:7px}
input[type=checkbox]{float:right;width:18px;height:18px;accent-color:#00e5ff}</style>"""
JS = """<script>function tab(n){document.querySelectorAll('section').forEach(s=>s.classList.toggle('show',s.id==n));
document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t==n));save.hidden=n=='Members';history.replaceState(0,'','#'+n)}
tab(location.hash.slice(1)||'Messages')</script>"""

def field(k):
    _, label, default = FIELDS[k]
    v = html.escape(str(cfg[k]))
    if isinstance(default, bool):
        return f"<label>{label}<input type=checkbox name={k} {'checked' if cfg[k] else ''}></label>"
    if isinstance(default, int): return f"<label>{label}<input type=number name={k} value='{v}'></label>"
    return f"<label>{label}<textarea name={k} rows={min(v.count(chr(10)) + 2, 6)}>\n{v}</textarea></label>"

async def start(bot, db, release, guild_id):
    password = os.getenv("DASHBOARD_PASSWORD", "")
    if not password: return print("Dashboard off: set DASHBOARD_PASSWORD in .env")

    @web.middleware
    async def auth(req, handler):
        try:
            raw = base64.b64decode(req.headers["Authorization"].split()[1])
            ok = hmac.compare_digest(raw.split(b":", 1)[1], password.encode())
        except Exception: ok = False
        if not ok: return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="Home Ground"'})
        if req.method == "POST" and urlsplit(req.headers.get("Origin", "")).netloc != req.host:
            return web.Response(status=403)
        return await handler(req)

    def member(uid):
        g = bot.get_guild(guild_id)
        return g and g.get_member(uid)

    def card(uid, extra, action, label):
        m = member(uid)
        who = html.escape(m.display_name if m else str(uid))
        return f"<form class=card method=post action=/{action}>{who} {extra} <button name=id value={uid}>{label}</button></form>"

    async def index(req):
        tabs = list(dict.fromkeys(v[0] for v in FIELDS.values()))
        nav = "".join(f"<button type=button data-t={t} onclick=tab('{t}')>{t}</button>" for t in tabs + ["Members"])
        body = "".join(f"<section id={t}>" + "".join(field(k) for k, v in FIELDS.items() if v[0] == t) + "</section>" for t in tabs)
        people = [card(u, "is quarantined", "release", "Release") for (u,) in db.execute("SELECT user FROM quar")]
        people += [card(u, f"has {n} warnings", "clear", "Clear") for u, n in db.execute("SELECT user, COUNT(*) FROM warns GROUP BY user")]
        status = "🟢 online" if bot.is_ready() else "🟠 connecting"
        note = " · ✅ Saved" if "saved" in req.query else ""
        page = (f"{HEAD}<h1>Home Ground · {status}{note}</h1><nav>{nav}</nav><form method=post action=/save>{body}"
                f"<button class=go id=save>Save changes</button></form><section id=Members>{''.join(people) or 'Nobody to review.'}</section>{JS}")
        return web.Response(text=page, content_type="text/html")

    async def do_save(req):
        save(await req.post())
        raise web.HTTPSeeOther("/?saved")

    async def do_release(req):
        uid = int((await req.post())["id"])
        if (m := member(uid)): await release(m)
        else:
            with db: db.execute("DELETE FROM quar WHERE user=?", (uid,))
        raise web.HTTPSeeOther("/#Members")

    async def do_clear(req):
        uid = int((await req.post())["id"])
        with db: db.execute("DELETE FROM warns WHERE user=?", (uid,))
        raise web.HTTPSeeOther("/#Members")

    app = web.Application(middlewares=[auth])
    app.add_routes([web.get("/", index), web.post("/save", do_save), web.post("/release", do_release), web.post("/clear", do_clear)])
    runner = web.AppRunner(app)
    await runner.setup()
    try: await web.TCPSite(runner, "0.0.0.0", int(os.getenv("DASHBOARD_PORT", "8085"))).start()
    except OSError as e: print("Dashboard could not start:", e)
