"""RAMADAN DESIGN: oddiy statistika (Upstash Redis, bepul). Faqat raqamlar saqlanadi."""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

import aiohttp


def _clean(value):
    """Nusxalashda tushib qolgan ko'rinmas belgi, bo'sh joy va tirnoqlarni olib tashlaydi."""
    value = "".join(ch for ch in value if ch.isprintable())
    return value.strip().strip("\"'").strip()


URL = _clean(os.getenv("UPSTASH_REDIS_REST_URL", "")).rstrip("/")
TOKEN = _clean(os.getenv("UPSTASH_REDIS_REST_TOKEN", ""))
ENABLED = bool(URL and TOKEN)

_session = None
_tasks = set()


def today(back=0):
    """Toshkent vaqti bo'yicha sana (back kun oldin)."""
    tz = timezone(timedelta(hours=5))
    return (datetime.now(tz) - timedelta(days=back)).strftime("%Y-%m-%d")


async def _run(commands):
    """Bir nechta Redis buyrug'ini bir so'rovda yuboradi. Natijalar ro'yxatini qaytaradi."""
    global _session
    if not ENABLED:
        return None
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8))
    async with _session.post(
        URL + "/pipeline", json=commands, headers={"Authorization": "Bearer " + TOKEN}
    ) as resp:
        data = await resp.json()
    return [item.get("result") if isinstance(item, dict) else None for item in data]


async def _safe(commands):
    try:
        await _run(commands)
    except Exception:
        logging.warning("Statistika yozilmadi", exc_info=True)


def fire(commands):
    """Buyruqni fonda yuboradi (bot ishini sekinlashtirmaydi, xato bo'lsa ham to'xtatmaydi)."""
    if not ENABLED:
        return
    task = asyncio.create_task(_safe(commands))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def _active_cmds(uid):
    key = "stats:active:" + today()
    return [["SADD", key, str(uid)], ["EXPIRE", key, "7776000"]]


def record_user(uid):
    fire([["SADD", "stats:users", str(uid)]] + _active_cmds(uid))


def record_card(uid, occ, tpl):
    fire(
        [
            ["INCR", "stats:cards"],
            ["HINCRBY", "stats:occ", occ, "1"],
            ["HINCRBY", "stats:tpl", tpl, "1"],
            ["HINCRBY", "stats:daycards", today(), "1"],
            ["SADD", "stats:users", str(uid)],
        ]
        + _active_cmds(uid)
    )


def record_download(uid):
    fire([["INCR", "stats:downloads"]])


async def register_start(uid, ref=None):
    """Foydalanuvchini yozadi. Yangi bo'lsa va taklif havolasi orqali kelgan bo'lsa,
    taklif qilganning hisobiga qo'shadi. (yangi_mi, taklif_qilganning_soni) qaytaradi."""
    res = await _run([["SADD", "stats:users", str(uid)]] + _active_cmds(uid))
    is_new = bool(res and res[0] == 1)
    count = None
    if is_new and ref and ref != uid:
        r = await _run([["SADD", "stats:ref:" + str(ref), str(uid)], ["SCARD", "stats:ref:" + str(ref)]])
        if r and r[0] == 1:
            count = int(r[1] or 0)
            await _run([["INCR", "stats:refs"]])
    return is_new, count


async def ref_count(uid):
    """Foydalanuvchi nechta do'st taklif qilgani."""
    res = await _run([["SCARD", "stats:ref:" + str(uid)]])
    return int((res or [0])[0] or 0)


async def all_users():
    """Botni ishlatgan barcha foydalanuvchilarning Telegram raqamlari."""
    res = await _run([["SMEMBERS", "stats:users"]])
    return [int(x) for x in (res[0] if res else None) or [] if str(x).isdigit()]


def _pairs(flat):
    flat = flat or []
    return {flat[i]: int(flat[i + 1]) for i in range(0, len(flat) - 1, 2)}


async def report(occ_names):
    """Adminga ko'rsatiladigan hisobot matni."""
    if not ENABLED:
        return "Statistika yoqilmagan. Render'da UPSTASH kalitlari kiritilmagan."
    cmds = [
        ["SCARD", "stats:users"],
        ["GET", "stats:cards"],
        ["GET", "stats:downloads"],
        ["SCARD", "stats:active:" + today()],
        ["HGETALL", "stats:occ"],
        ["HGETALL", "stats:tpl"],
    ] + [["HGET", "stats:daycards", today(i)] for i in range(7)] + [["GET", "stats:refs"]]
    res = await _run(cmds)
    users, cards, downloads, active = (int(x or 0) for x in res[:4])
    occ = _pairs(res[4])
    tpl = _pairs(res[5])
    days = [int(x or 0) for x in res[6:13]]
    refs = int(res[13] or 0)

    lines = [
        "📊 Statistika",
        "",
        "👥 Foydalanuvchilar: %d" % users,
        "🟢 Bugun faol: %d" % active,
        "🖼 Yasalgan tabriklar: %d" % cards,
        "📥 Asl sifatda yuklangan: %d" % downloads,
        "🤝 Taklif orqali kelganlar: %d" % refs,
        "",
        "🗓 Tabriklar (bugun / 7 kun): %d / %d" % (days[0], sum(days)),
    ]
    if occ:
        lines += ["", "🎉 Bayramlar:"]
        for k, v in sorted(occ.items(), key=lambda kv: -kv[1]):
            lines.append("• %s: %d" % (occ_names.get(k, k), v))
    if tpl:
        lines += ["", "🏆 Eng ko'p tanlangan dizaynlar:"]
        for k, v in sorted(tpl.items(), key=lambda kv: -kv[1])[:5]:
            lines.append("• %s: %d" % (k, v))
    return "\n".join(lines)
