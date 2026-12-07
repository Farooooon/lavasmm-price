"""Собирает короткий прайс lavasmm для тега [api] на lolz.team.

Берет открытый каталог https://lavasmm.com/ru/services, группирует категории
по задачам и выводит минимальную цену в каждой группе.
Запуск: python make_price.py  ->  out/prices.txt и out/rules.txt
"""
import html
import pathlib
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

CATALOG = "https://lavasmm.com/ru/services"
OUT = pathlib.Path(__file__).parent

# (раздел, подпись, регулярка по названию категории, приписка к цене)
GROUPS = [
    ("YOUTUBE", "Продвижение по ключевым запросам, 1-4 запроса, 5 дней", r"ключев.*запрос.*2026", "за пакет"),
    ("YOUTUBE", "Просмотры для SEO (поиск, рекомендации, внешние)", r"youtube.*(views|просмотр).*(seo|ctr)|youtube просмотры", ""),
    ("YOUTUBE", "Просмотры с докруткой Lifetime", r"youtube.*(lifetime|без списаний|гарантия пополнения)", ""),
    ("YOUTUBE", "Зрители на стрим и премьеру", r"youtube.*live stream", ""),
    ("YOUTUBE", "Чат на стрим (свой текст или ИИ-чат)", r"youtube.*chat", ""),
    ("YOUTUBE", "Комментарии", r"youtube.*comments$|youtube - custom comments", ""),
    ("YOUTUBE", "Лайки", r"youtube - likes", ""),
    ("YOUTUBE", "Подписчики", r"youtube - subscribers", ""),
    ("YOUTUBE", "Часы просмотра", r"youtube watch hours", ""),
    ("TELEGRAM", "Старты бота для ТОПа поиска (RU, US, IN, CN, AR)", r"telegram.*bot start.*(search|seach)", ""),
    ("TELEGRAM", "Старты бота + реферал, таргет по стране", r"bot start \+ accept referral", ""),
    ("TELEGRAM", "Старты бота с Premium-аккаунтов", r"telegram premium bot start", ""),
    ("TELEGRAM", "Подписчики в канал и чат", r"telegram (russian |target )?members|members for any|group members", ""),
    ("TELEGRAM", "Premium-подписчики для поиска", r"telegram premium.*members", ""),
    ("TELEGRAM", "Просмотры постов", r"^telegram (views|smart auto views|real auto views)|telegram views", ""),
    ("TELEGRAM", "Автопросмотры и автореакции на новые посты", r"auto (views|reactions|shares|comments)", ""),
    ("TELEGRAM", "Реакции", r"telegram (premium )?reactions", ""),
    ("TELEGRAM", "Буст, Premium-просмотры и реакции", r"premium boost", ""),
    ("TELEGRAM", "Звезды и подарки", r"stars / gifts", ""),
    ("TIKTOK", "Просмотры, лайки, подписчики, эфиры", r"^tiktok", ""),
    ("INSTAGRAM", "Просмотры, лайки, подписчики, репосты", r"^instagram", ""),
    ("ДРУГОЕ", "Facebook", r"^facebook", ""),
    ("ДРУГОЕ", "X (Twitter)", r"^twitter", ""),
    ("ДРУГОЕ", "Twitch, фолловеры", r"^twitch", ""),
    ("ДРУГОЕ", "Spotify", r"^spotify", ""),
]

RULES = """• Цены в долларах за 1000 шт, у пакетов цена за пакет
• Перед заказом проверьте лимиты и описание услуги в каталоге
• Докрутка есть только у услуг с пометкой Refill, Lifetime, R30 и т.п. Срок указан в названии
• No Refill = без докрутки
• Отмена и возврат невыполненной части заказа на баланс
• Остаток баланса возвращаем по запросу в поддержку, без комиссии и минимальной суммы
• Не гарантируем ТОП, охваты и продажи: выполняем объем по условиям услуги
• Перед большим заказом начните с минимального объема"""


def fetch() -> str:
    req = urllib.request.Request(CATALOG, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ru"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def parse(page: str) -> dict[str, list[float]]:
    cats: dict[str, list[float]] = {}
    cat = None
    for tr in re.findall(r"<tr[^>]*>.*?</tr>", page, re.S):
        m = re.search(r'data-category-name="([^"]*)"', tr)
        if "t-cat" in tr[:80] and m:
            cat = html.unescape(m.group(1)).strip()
            cats.setdefault(cat, [])
            continue
        tds = [html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))).strip()
               for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if cat and len(tds) >= 3:
            try:
                cats[cat].append(float(tds[2].replace(" ", "").replace(",", ".")))
            except ValueError:
                pass
    return cats


def fmt(p: float) -> str:
    return f"${p:.2f}" if p >= 0.1 else f"${p:.3f}".rstrip("0")


def build(cats: dict[str, list[float]]) -> str:
    msk = datetime.now(timezone(timedelta(hours=3)))
    lines = ["Цены в долларах за 1000 шт", "Полный каталог (1000+ услуг): lavasmm.com/ru/services", ""]
    section = None
    for sec, label, rx, unit in GROUPS:
        prices = [p for name, ps in cats.items() if re.search(rx, name, re.I) for p in ps if p > 0]
        if not prices:
            continue
        if sec != section:
            if section:
                lines.append("")
            lines.append(sec)
            section = sec
        lines.append(f"• {label} - от {fmt(min(prices))}" + (f" {unit}" if unit else ""))
    total = sum(len(v) for v in cats.values())
    lines += ["", f"Всего услуг в каталоге: {total}", f"Обновлено: {msk:%d.%m.%Y %H:%M} МСК"]
    return "\n".join(lines)


def main() -> None:
    cats = parse(fetch())
    if sum(len(v) for v in cats.values()) < 100:
        sys.exit("Каталог не распарсился, прайс не обновлен")
    OUT.mkdir(exist_ok=True)
    (OUT / "prices.txt").write_text(build(cats), encoding="utf-8")
    (OUT / "rules.txt").write_text(RULES, encoding="utf-8")
    print((OUT / "prices.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
