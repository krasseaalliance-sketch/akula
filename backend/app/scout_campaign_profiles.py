"""Campaign-specific source plans and launch checks for Scout profiles."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse


DARIA_CAMPAIGN_ID = "5c4d99cc-bc8a-4120-adda-eaa88f1b27d6"

DARIA_SOURCE_PLAN: tuple[dict[str, Any], ...] = (
    {
        "direction": "BALI",
        "label": "Бали",
        "sources": (
            {"registry_id": 342, "url": "https://t.me/balichatik", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 352, "url": "https://t.me/balichatservices", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 355, "url": "https://t.me/balichat_ubud", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 356, "url": "https://t.me/balichat_bukit", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 357, "url": "https://t.me/balichat_canggu", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 358, "url": "https://t.me/balichatsanur", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 359, "url": "https://t.me/balichat_amedlovina", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 486, "url": "https://t.me/toursbali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 506, "url": "https://t.me/russians_in_bali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 507, "url": "https://t.me/voprosBali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 508, "url": "https://t.me/balipa", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 366, "url": "https://www.facebook.com/groups/banjar.ru/", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 563, "url": "https://www.facebook.com/groups/6562430400485368/", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 601, "url": "https://www.reddit.com/r/BaliTravelTips/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"registry_id": 602, "url": "https://www.reddit.com/r/bali/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"url": "https://balitravelforum.com/", "title": "Bali Travel Forum", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://bali.live/forum", "title": "Bali.live: форум вопросов о поездках", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://www.tripadvisor.com/ShowForum-g294226-i7220-Bali.html", "title": "Tripadvisor Bali Travel Forum", "access_mode": "REQUIRES_PERMISSION", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
        ),
    },
    {
        "direction": "NUSA_PENIDA",
        "label": "Нуса-Пенида",
        "sources": (
            {"registry_id": 358, "url": "https://t.me/balichatsanur", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 486, "url": "https://t.me/toursbali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 506, "url": "https://t.me/russians_in_bali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 507, "url": "https://t.me/voprosBali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 508, "url": "https://t.me/balipa", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 601, "url": "https://www.reddit.com/r/BaliTravelTips/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"registry_id": 602, "url": "https://www.reddit.com/r/bali/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"url": "https://www.tripadvisor.com/ShowForum-g2538506-i32675-Nusa_Penida_Bali.html", "title": "Tripadvisor Nusa Penida Travel Forum", "access_mode": "REQUIRES_PERMISSION", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
        ),
    },
    {
        "direction": "JAVA",
        "label": "Ява",
        "sources": (
            {"registry_id": 342, "url": "https://t.me/balichatik", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 486, "url": "https://t.me/toursbali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 506, "url": "https://t.me/russians_in_bali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 507, "url": "https://t.me/voprosBali", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 508, "url": "https://t.me/balipa", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 601, "url": "https://www.reddit.com/r/BaliTravelTips/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"registry_id": 602, "url": "https://www.reddit.com/r/bali/.rss", "access_mode": "REQUIRES_PERMISSION"},
            {"url": "https://www.tripadvisor.in/ShowForum-g294228-i9251-Java.html", "title": "Tripadvisor Java Travel Forum", "access_mode": "REQUIRES_PERMISSION", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
            {"url": "https://www.reddit.com/r/indonesia/.rss", "title": "Reddit Indonesia", "access_mode": "REQUIRES_PERMISSION", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
        ),
        "status": "SOURCE_DISCOVERY",
        "note": "Отдельный набор источников по Яве ещё расширяется через публичное обнаружение",
    },
    {
        "direction": "KRASNOYARSK_YACHT",
        "label": "Красноярское море",
        "sources": (
            {"registry_id": 144, "url": "https://t.me/doska_obyavlenij_krasnoyarsk", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 145, "url": "https://t.me/krasvito", "access_mode": "BLOCKED_ACCESS"},
            {"registry_id": 146, "url": "https://t.me/krsk01", "access_mode": "BLOCKED_ACCESS"},
            {"url": "https://krskforum.com/", "title": "Красноярский форум", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://forum.turstory.ru/turizm", "title": "Turstory: туризм в Красноярске", "access_mode": "REQUIRES_PERMISSION", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
            {"url": "https://www.rusfishing.ru/forum/threads/krasnojarskoe-more-vodoxranilische-reka-enisej.14444/", "title": "RusFishing: Красноярское водохранилище", "access_mode": "PUBLIC_DEMAND", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
        ),
        "status": "SOURCE_DISCOVERY",
    },
)


YOGA_SOURCE_PLAN: tuple[dict[str, Any], ...] = (
    {
        "direction": "GLOBAL_RUSSIAN_YOGA",
        "label": "Весь мир · русскоязычная онлайн-йога",
        "status": "PUBLIC_BATCH",
        "package_mode": "PUBLIC_BATCH",
        "requires_connection": False,
        "sources": (
            {"url": "https://www.yogadoma.net/forum/", "title": "Йога дома · форум вопросов", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://yoga365.ru/forum/", "title": "Yoga 365 · форум", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://forum.realyoga.ru/phpBB2/", "title": "RealYoga · форум практики", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://integralyoga.ru/forum/", "title": "Integral Yoga · форум", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://zdorovoe-telo.ru/forum/", "title": "Здоровое тело · форум йоги", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://www.yoga.ru/about_yoga/beginners/", "title": "YOGA.RU · вопросы начинающих", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://u-mama.ru/forum/hobby/sport/791880/", "title": "U-Mama · поиск преподавателя йоги", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://u-mama.ru/forum/hobby/sport/763764/", "title": "U-Mama · занятия йогой для начинающих", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://mom.life/post/67a4825a432ced41d534d441-posovetujte-pozhalujsta-onlajn", "title": "Mom.life · запрос онлайн-йоги", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://mom.life/post/6706617294024c0a280bc026-posovetujte-mozhet-kto-zanimals", "title": "Mom.life · онлайн-йога после родов", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://forum.sibmama.ru/viewtopic.php?t=1183703", "title": "Сибмама · домашняя йога и видеокурс", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://forum.baby.ru/blogs/post/288826803-248088366/", "title": "Baby.ru · занятия йогой дома", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://www.indostan.ru/forum/16_350_0.html", "title": "Indostan · поиск занятий йогой", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://foren.germany.ru/sport/f/36656993.html", "title": "Germany.ru · с чего начать йогу", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
        ),
    },
)


LEASING_SOURCE_PLAN: tuple[dict[str, Any], ...] = (
    {
        "direction": "MOSCOW_AUTO_LEASING",
        "label": "\u041c\u043e\u0441\u043a\u0432\u0430 \u00b7 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u0438 \u00b7 \u043b\u0438\u0437\u0438\u043d\u0433",
        "status": "PUBLIC_BATCH",
        "package_mode": "PUBLIC_BATCH",
        "requires_connection": False,
        "sources": (
            {
                "registry_id": 253,
                "url": "https://poisk-pro.ru/orders/moskva",
                "title": "Poisk-Pro \u00b7 \u043f\u0440\u044f\u043c\u044b\u0435 \u0437\u0430\u043a\u0430\u0437\u044b \u043f\u043e \u0433\u043e\u0440\u043e\u0434\u0430\u043c \u0420\u043e\u0441\u0441\u0438\u0438",
                "access_mode": "PUBLIC_DEMAND",
                "discovery_status": "VERIFIED_PUBLIC",
            },
            {
                "registry_id": 279,
                "url": "https://supl.biz/orders/?rubrics=1819",
                "title": "Supl.biz \u00b7 \u0444\u0438\u043d\u0430\u043d\u0441\u043e\u0432\u044b\u0435 \u0438 \u0431\u0438\u0437\u043d\u0435\u0441-\u0437\u0430\u043f\u0440\u043e\u0441\u044b",
                "access_mode": "PUBLIC_DEMAND",
                "discovery_status": "VERIFIED_PUBLIC",
            },
        ),
    },
    {
        "direction": "MOSCOW_SPECIAL_EQUIPMENT_LEASING",
        "label": "\u041c\u043e\u0441\u043a\u0432\u0430 \u00b7 \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0430 \u00b7 \u043b\u0438\u0437\u0438\u043d\u0433",
        "status": "PUBLIC_BATCH",
        "package_mode": "PUBLIC_BATCH",
        "requires_connection": False,
        "sources": (
            {"url": "https://specavto.ru/?type=demand", "title": "SpecAvto \u00b7 \u0437\u0430\u044f\u0432\u043a\u0438 \u043d\u0430 \u0442\u0435\u0445\u043d\u0438\u043a\u0443", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://forum.exkavator.ru/forumdisplay.php?f=59", "title": "Exkavator.ru \u00b7 \u043e\u0431\u0441\u0443\u0436\u0434\u0435\u043d\u0438\u044f \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0438", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://tcfs.ru/forums/", "title": "TCFS \u00b7 \u0444\u043e\u0440\u0443\u043c \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0438 \u0438 \u0442\u0440\u0430\u043d\u0441\u043f\u043e\u0440\u0442\u0430", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://perevozka24.ru/forum/spectehnika/1340", "title": "Perevozka24 \u00b7 \u0437\u0430\u043f\u0440\u043e\u0441\u044b \u043f\u043e \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0435", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
            {"url": "https://house-forum.ru/viewtopic.php?t=13794", "title": "House Forum \u00b7 \u043f\u043e\u0438\u0441\u043a \u0441\u0442\u0440\u043e\u0438\u0442\u0435\u043b\u044c\u043d\u043e\u0439 \u0442\u0435\u0445\u043d\u0438\u043a\u0438", "access_mode": "PUBLIC_DEMAND", "discovery_status": "SEARCH_VERIFIED_PUBLIC"},
        ),
    },
)


IT_SERVICES_SOURCE_PLAN: tuple[dict[str, Any], ...] = (
    {
        "direction": "RUSSIAN_CITY_CHATS",
        "label": "Города России · районные и домовые чаты",
        "status": "PUBLIC_BATCH",
        "package_mode": "TELEGRAM_PUBLIC_READ",
        "requires_connection": False,
        "sources": (
            {"url": "https://t.me/centr_krsk_chat", "title": "Центральный район · чат", "access_mode": "BLOCKED_ACCESS", "discovery_status": "READ_VERIFIED_PUBLIC"},
            {"url": "https://t.me/OrbitaKrasnoyarsk", "title": "ЖК Орбита · чат", "access_mode": "BLOCKED_ACCESS", "discovery_status": "READ_VERIFIED_PUBLIC"},
            {"url": "https://t.me/kosmos_jk", "title": "ЖК Космос · чат", "access_mode": "BLOCKED_ACCESS", "discovery_status": "READ_VERIFIED_PUBLIC"},
        ),
    },
    {
        "direction": "IT_SERVICES_FREELANCE",
        "label": "Сайты · боты · CRM/API · AI · автоматизация",
        "status": "PUBLIC_BATCH",
        "package_mode": "PUBLIC_BATCH",
        "requires_connection": False,
        "sources": (
            {"url": "https://freelance.ru/task", "title": "Freelance.ru · задания", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://contractis.ru/order", "title": "CONTRACTIS · публичные IT-заказы", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://freelance.ru/project/search/pro", "title": "Freelance.ru · проекты", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://www.fl.ru/projects/", "title": "FL.ru · проекты", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://www.fl.ru/projects/archive/", "title": "FL.ru · архив проектов", "access_mode": "PUBLIC_DEMAND", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://kwork.ru/projects", "title": "Kwork · биржа проектов", "access_mode": "PUBLIC_DEMAND", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
            {"url": "https://myworkfinder.ru/", "title": "MyWorkFinder · проекты", "access_mode": "PUBLIC_DEMAND", "discovery_status": "PUBLIC_PAGE_REVIEW_REQUIRED"},
            {"url": "https://t.me/tilda_profi", "title": "Telegram · Tilda Profi", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/tilda_freelance", "title": "Telegram · Tilda Freelance", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/FreelancehuntProjects", "title": "Telegram · Freelancehunt Projects", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/digitaltender", "title": "Telegram · Digital Tender", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/webfrl", "title": "Telegram · Web Freelance", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/job_developer", "title": "Telegram · Job Developer", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
        ),
    },
    {
        "direction": "SERVERS_3D_AUTOMATION",
        "label": "VPS · серверы · 3D · производственная автоматизация",
        "status": "PUBLIC_BATCH",
        "package_mode": "PUBLIC_BATCH",
        "requires_connection": False,
        "sources": (
            {"url": "https://t.me/zerocode_jobs", "title": "Telegram · Zerocode Jobs", "access_mode": "BLOCKED_ACCESS", "discovery_status": "VERIFIED_PUBLIC"},
            {"url": "https://t.me/forwebdev", "title": "Telegram · ForWebDev", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/frwork3", "title": "Telegram · FrWork", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/freeworkfeed", "title": "Telegram · FreeWorkFeed", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
            {"url": "https://t.me/freelancespace", "title": "Telegram · Freelance Space", "access_mode": "BLOCKED_ACCESS", "discovery_status": "KNOWN_PUBLIC"},
        ),
    },
)


_YOGA_CAMPAIGN_MARKERS = ("йог", "yoga")

_YOGA_SOURCE_RELEVANCE_MARKERS = (
    "йог", "yoga", "фитнес", "спорт", "здоров", "растяж", "пилат", "мам", "беремен", "осан",
)

_IT_SOURCE_RELEVANCE_MARKERS = (
    "it", "айти", "dev", "developer", "разработ", "програм", "код", "web", "веб",
    "site", "сайт", "tilda", "тильд", "freelance", "фриланс", "digital", "диджитал",
    "бот", "crm", "api", "server", "сервер", "vps", "3d", "3д", "design", "дизайн",
    "webfrl", "frwork", "freework", "freelancehunt", "kwork",
)


def _has_source_marker(text: str, markers: tuple[str, ...]) -> bool:
    tokens = set(re.findall(r"[a-zа-яё0-9]+", text.casefold()))
    return any(marker in tokens if len(marker) <= 2 else marker in text for marker in markers)


_LEASING_CAMPAIGN_MARKERS = (
    "\u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0430\u0432\u0442\u043e\043c\u043e\u0431\u0438\u043b",
    "\u043b\u0435\u0433\u043a\u043e\u0432\u044b\u0435 \u0430\u0432\u0442\u043e",
    "\u0433\u0440\u0443\u0437\u043e\u0432\u0438\u043a",
    "\u0442\u044f\u0433\u0430\u0447",
    "\u0441\u043f\u0435\u0446\u0442\u0435\u0445",
    "\u044d\u043a\u0441\u043a\u0430\u0432\u0430\u0442\u043e\u0440",
    "\u043f\u043e\u0433\u0440\u0443\u0437\u0447\u0438\u043a",
    "bmw",
)

_IT_SERVICES_CAMPAIGN_MARKERS = (
    "сайт", "лендинг", "telegram-бот", "telegram бот", "бот", "crm", "api",
    "платёж", "платеж", "интеграц", "ai", "ии", "автоматизац",
    "vps", "сервер", "3d", "3д", "печать", "моделирован", "разработ",
)


_YOGA_DISCOVERY_QUERIES: tuple[str, ...] = (
    "ищу онлайн занятия йогой",
    "нужна онлайн йога для начинающих",
    "посоветуйте преподавателя йоги онлайн",
    "ищу группу йоги онлайн на русском",
    "хочу заниматься йогой онлайн",
    "подскажите онлайн йогу для русскоязычных",
    "нужны занятия йогой по видеосвязи",
    "ищу хатха йогу онлайн",
    "ищу аштанга йогу онлайн",
    "ищу индивидуальные занятия йогой онлайн",
    "ищу онлайн йогу после родов",
    "посоветуйте йогу онлайн для беременных",
    "ищу занятия йогой онлайн для начинающих",
    "где найти преподавателя йоги онлайн",
    "ищу онлайн хатха йогу с преподавателем",
    "нужна йога онлайн по утрам",
    "ищу русскоязычную йогу в другой стране",
    "подскажите группу йоги по zoom",
)


_LEASING_DISCOVERY_QUERIES: tuple[str, ...] = (
    "\u041c\u043e\u0441\u043a\u0432\u0430 BMW X5 \u0438\u0449\u0443 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u041c\u043e\u0441\u043a\u0432\u0430 \u043d\u0443\u0436\u0435\u043d BMW X5 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 BMW X5 \u043b\u0438\u0437\u0438\u043d\u0433 \u0431\u044e\u0434\u0436\u0435\u0442",
    "\u043f\u043e\u0434\u0431\u043e\u0440 BMW X5 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u041c\u043e\u0441\u043a\u0432\u0430 \u0438\u0449\u0443 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "BMW X5 \u043a\u0443\u043f\u0438\u0442\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u043d\u0443\u0436\u0435\u043d \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0431\u0438\u0437\u043d\u0435\u0441 \u043a\u043b\u0430\u0441\u0441\u0430 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u043f\u043e\u043c\u043e\u0433\u0438\u0442\u0435 \u043d\u0430\u0439\u0442\u0438 BMW X5 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u0438\u0449\u0443 BMW X5 \u0434\u043b\u044f \u043a\u043e\u043c\u043f\u0430\u043d\u0438\u0438 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043a\u0442\u043e \u043f\u043e\u043c\u043e\u0436\u0435\u0442 \u043e\u0444\u043e\u0440\u043c\u0438\u0442\u044c BMW X5 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u043f\u043e\u0434\u0431\u0435\u0440\u0438\u0442\u0435 BMW X5 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u0434\u043b\u044f \u041c\u043e\u0441\u043a\u0432\u044b",
)


_LEASING_BROAD_AUTO_DISCOVERY_QUERIES: tuple[str, ...] = (
    "\u041c\u043e\u0441\u043a\u0432\u0430 \u0438\u0449\u0443 \u043b\u044e\u0431\u043e\u0439 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u043b\u0435\u0433\u043a\u043e\u0432\u043e\u0439 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u0438\u0449\u0443 \u0433\u0440\u0443\u0437\u043e\u0432\u043e\u0439 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043d\u0443\u0436\u0435\u043d \u043a\u043e\u043c\u043c\u0435\u0440\u0447\u0435\u0441\u043a\u0438\u0439 \u0442\u0440\u0430\u043d\u0441\u043f\u043e\u0440\u0442 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043f\u043e\u0434\u0431\u0435\u0440\u0438\u0442\u0435 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u0438\u0449\u0443 \u043c\u0430\u0448\u0438\u043d\u0443 \u0434\u043b\u044f \u0431\u0438\u0437\u043d\u0435\u0441\u0430 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u0430\u0432\u0442\u043e\u043c\u043e\u0431\u0438\u043b\u044c \u043e\u0442 7000000 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
)


_LEASING_SPECIAL_EQUIPMENT_QUERIES: tuple[str, ...] = (
    "\u041c\u043e\u0441\u043a\u0432\u0430 \u0438\u0449\u0443 \u044d\u043a\u0441\u043a\u0430\u0432\u0430\u0442\u043e\u0440 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u043f\u043e\u0433\u0440\u0443\u0437\u0447\u0438\u043a \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043d\u0443\u0436\u0435\u043d \u043a\u0440\u0430\u043d \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u0431\u0443\u043b\u044c\u0434\u043e\u0437\u0435\u0440 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u0441\u0430\u043c\u043e\u0441\u0432\u0430\u043b \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043d\u0443\u0436\u043d\u0430 \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0430 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433 \u041c\u043e\u0441\u043a\u0432\u0430",
    "\u0438\u0449\u0443 \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0443 \u0434\u043b\u044f \u0441\u0442\u0440\u043e\u0439\u043a\u0438 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043a\u0442\u043e \u043f\u043e\u043c\u043e\u0436\u0435\u0442 \u043e\u0444\u043e\u0440\u043c\u0438\u0442\u044c \u0441\u043f\u0435\u0446\u0442\u0435\u0445\u043d\u0438\u043a\u0443 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u043c\u0430\u043d\u0438\u043f\u0443\u043b\u044f\u0442\u043e\u0440 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u0442\u0440\u0430\u043a\u0442\u043e\u0440 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u0438\u0449\u0443 \u043a\u043e\u043c\u0431\u0430\u0439\u043d \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
    "\u043d\u0443\u0436\u0435\u043d \u043a\u0430\u0440\u044c\u0435\u0440\u043d\u044b\u0439 \u044d\u043a\u0441\u043a\u0430\u0432\u0430\u0442\u043e\u0440 \u0432 \u043b\u0438\u0437\u0438\u043d\u0433",
)

_IT_SERVICES_DISCOVERY_QUERIES: tuple[str, ...] = (
    "нужен сайт для бизнеса",
    "нужен лендинг",
    "ищу разработчика сайта",
    "требуется разработка сайта",
    "нужен telegram бот",
    "ищу разработчика telegram бота",
    "нужно подключить оплату на сайт",
    "нужна интеграция CRM",
    "нужна API интеграция",
    "автоматизировать заявки",
    "нужна AI автоматизация бизнеса",
    "нужен чат бот для бизнеса",
    "нужен VPS сервер",
    "нужно настроить сервер",
    "ищу 3D печать на заказ",
    "нужно 3D моделирование",
)

_IT_CITY_CHAT_DISCOVERY_QUERIES: tuple[str, ...] = (
    "чат района жители",
    "чат жильцов ЖК",
    "домовой чат соседи",
    "районный чат",
    "чат жильцов",
    "Москва чат района",
    "Санкт-Петербург чат района",
    "Новосибирск чат района",
    "Екатеринбург чат района",
    "Казань чат района",
    "Нижний Новгород чат района",
    "Красноярск чат района",
    "Краснодар чат района",
    "Ростов-на-Дону чат района",
    "Самара чат района",
    "Уфа чат района",
    "Челябинск чат района",
    "Омск чат района",
    "Пермь чат района",
    "Воронеж чат района",
    "Волгоград чат района",
    "Тюмень чат района",
    "Иркутск чат района",
    "Хабаровск чат района",
)


def is_leasing_campaign(commercial_task: str = "", geography: str = "") -> bool:
    text = f"{commercial_task} {geography}".casefold()
    return "\u043b\u0438\u0437\u0438\u043d\u0433" in text and any(marker in text for marker in _LEASING_CAMPAIGN_MARKERS if marker != "\u043b\u0438\u0437\u0438\u043d\u0433")


def is_yoga_campaign(commercial_task: str = "", geography: str = "") -> bool:
    text = f"{commercial_task} {geography}".casefold()
    return any(marker in text for marker in _YOGA_CAMPAIGN_MARKERS) and any(marker in text for marker in ("онлайн", "online", "zoom", "видеосвяз"))


def is_it_services_campaign(commercial_task: str = "", geography: str = "") -> bool:
    text = f"{commercial_task} {geography}".casefold()
    if is_yoga_campaign(commercial_task, geography) or is_leasing_campaign(commercial_task, geography):
        return False
    return any(marker in text for marker in _IT_SERVICES_CAMPAIGN_MARKERS)


def is_daria_campaign(campaign_id: str | None, commercial_task: str = "", geography: str = "") -> bool:
    if campaign_id == DARIA_CAMPAIGN_ID:
        return True
    text = f"{commercial_task} {geography}".casefold()
    return all(marker in text for marker in ("бали", "нуса", "ява", "красноярск"))


def source_plan_for_campaign(campaign_id: str | None, commercial_task: str = "", geography: str = "") -> list[dict[str, Any]]:
    if is_yoga_campaign(commercial_task, geography):
        return [
            {
                **direction,
                "sources": [dict(source) for source in direction["sources"]],
                "configured": sum(source.get("access_mode") == "PUBLIC_DEMAND" for source in direction["sources"]),
                "connected": 0,
                "blocked": 0,
            }
            for direction in YOGA_SOURCE_PLAN
        ]
    if is_leasing_campaign(commercial_task, geography):
        return [
            {
                **direction,
                "sources": [dict(source) for source in direction["sources"]],
                "configured": sum(source.get("access_mode") == "PUBLIC_DEMAND" for source in direction["sources"]),
                "connected": 0,
                "blocked": 0,
            }
            for direction in LEASING_SOURCE_PLAN
        ]
    if is_it_services_campaign(commercial_task, geography):
        return [
            {
                **direction,
                "sources": [dict(source) for source in direction["sources"]],
                "configured": sum(source.get("access_mode") == "PUBLIC_DEMAND" for source in direction["sources"]),
                "connected": 0,
                "blocked": sum(source.get("access_mode") == "BLOCKED_ACCESS" for source in direction["sources"]),
            }
            for direction in IT_SERVICES_SOURCE_PLAN
        ]
    if not is_daria_campaign(campaign_id, commercial_task, geography):
        return []
    return [
        {
            **direction,
            "sources": [dict(source) for source in direction["sources"]],
            "configured": 0,
            "connected": sum(source["access_mode"] == "CONNECTED" for source in direction["sources"]),
            "blocked": sum(source["access_mode"] == "BLOCKED_ACCESS" for source in direction["sources"]),
        }
        for direction in DARIA_SOURCE_PLAN
    ]


def _canonical_source_url(value: str) -> str:
    """Normalize a source URL for connection matching without changing its display form."""
    parsed = urlparse(value.strip())
    scheme = parsed.scheme.casefold() or "https"
    host = parsed.netloc.casefold()
    path = parsed.path.rstrip("/")
    return f"{scheme}://{host}{path}" if host else value.strip().rstrip("/").casefold()


def apply_source_connections(plan: list[dict[str, Any]], connected_urls: set[str]) -> list[dict[str, Any]]:
    """Apply runtime read/connection evidence to a campaign source plan.

    A source becomes connected only after the authenticated account actually
    read it (or joined it) in the current operational profile.  Discovery or
    a registry row alone never changes the launch state.
    """
    connected = {_canonical_source_url(url) for url in connected_urls}
    result: list[dict[str, Any]] = []
    for direction in plan:
        sources: list[dict[str, Any]] = []
        for source in direction.get("sources", []):
            row = dict(source)
            is_connected = _canonical_source_url(str(row.get("url", ""))) in connected
            row["access_mode"] = "CONNECTED" if is_connected else row.get("access_mode", "BLOCKED_ACCESS")
            row["connected"] = is_connected
            sources.append(row)
        result.append({
            **direction,
            "sources": sources,
            "configured": len(sources),
            "connected": sum(1 for source in sources if source.get("connected")),
            "blocked": sum(1 for source in sources if source.get("access_mode") == "BLOCKED_ACCESS"),
        })
    return result


def merge_discovered_sources(
    plan: list[dict[str, Any]],
    discovered_sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Append deduplicated public-search candidates to the campaign plan.

    Discovery only enlarges the reviewable source set.  A candidate stays
    ``DISCOVERED_PUBLIC`` until the authenticated account reads it; the
    caller must run :func:`apply_source_connections` with actual read evidence
    before treating it as connected
    """
    result: list[dict[str, Any]] = []
    for direction in plan:
        sources = [dict(source) for source in direction.get("sources", [])]
        existing = {
            _canonical_source_url(str(source.get("url", ""))).casefold()
            for source in sources
            if source.get("url")
        }
        for candidate in discovered_sources:
            candidate_direction = str(candidate.get("direction") or "")
            if candidate_direction and candidate_direction != str(direction.get("direction") or ""):
                continue
            url = str(candidate.get("url") or "").strip().rstrip("/")
            canonical = _canonical_source_url(url).casefold()
            if not url or not canonical or canonical in existing:
                continue
            if str(candidate.get("status") or "UNVERIFIED").upper() in {"REJECTED", "DISABLED"}:
                continue
            if str(direction.get("direction") or "") == "GLOBAL_RUSSIAN_YOGA":
                source_text = f"{candidate.get('title') or ''} {candidate.get('url') or ''}".casefold()
                if not any(marker in source_text for marker in _YOGA_SOURCE_RELEVANCE_MARKERS):
                    continue
            if str(direction.get("direction") or "") in {"IT_SERVICES_FREELANCE", "SERVERS_3D_AUTOMATION"}:
                source_text = f"{candidate.get('title') or ''} {candidate.get('url') or ''}".casefold()
                if not _has_source_marker(source_text, _IT_SOURCE_RELEVANCE_MARKERS):
                    continue
            sources.append({
                "url": url,
                "title": str(candidate.get("title") or url)[:300],
                "query": candidate.get("query"),
                "direction": direction.get("direction"),
                "access_mode": "DISCOVERED_PUBLIC",
                "discovery_status": str(candidate.get("status") or "UNVERIFIED").upper(),
                "connected": False,
            })
            existing.add(canonical)
        result.append({
            **direction,
            "sources": sources,
            "configured": sum(1 for source in sources if source.get("connected")),
            "connected": sum(1 for source in sources if source.get("connected")),
            "blocked": sum(1 for source in sources if source.get("access_mode") == "BLOCKED_ACCESS"),
        })
    return result


_DARIA_DISCOVERY_QUERIES: dict[str, tuple[str, ...]] = {
    "BALI": (
        "нужен гид Бали", "Бали экскурсия", "Бали ищу экскурсию", "Бали нужен гид", "Бали подскажите гида",
        "Бали кто может организовать экскурсию", "Бали ищу трансфер", "Бали туры",
    ),
    "NUSA_PENIDA": (
        "Нуса Пенида", "Нуса Пенида ищу экскурсию", "Нуса Пенида нужен гид",
        "Нуса Пенида кто может организовать", "Нуса Пенида ищу трансфер", "Нуса Пенида тур",
    ),
    "JAVA": (
        "Ява ищу экскурсию", "Ява нужен гид", "Бромо ищу тур", "Боробудур нужен гид",
    ),
    "KRASNOYARSK_YACHT": (
        "Красноярское море ищу яхту", "Красноярск нужен катер",
        "Дивногорск ищу яхту", "Красноярское водохранилище нужен капитан",
    ),
}


def discovery_queries_for_campaign(
    campaign_id: str | None,
    commercial_task: str = "",
    geography: str = "",
) -> list[dict[str, str]]:
    """Return campaign-specific public-search queries in rotation order"""
    if is_yoga_campaign(commercial_task, geography):
        return [
            {"direction": "GLOBAL_RUSSIAN_YOGA", "query": query}
            for query in _YOGA_DISCOVERY_QUERIES
        ]
    if is_leasing_campaign(commercial_task, geography):
        return (
            [
                {"direction": "MOSCOW_AUTO_LEASING", "query": query}
                for query in (*_LEASING_DISCOVERY_QUERIES, *_LEASING_BROAD_AUTO_DISCOVERY_QUERIES)
            ]
            + [
                {"direction": "MOSCOW_SPECIAL_EQUIPMENT_LEASING", "query": query}
                for query in _LEASING_SPECIAL_EQUIPMENT_QUERIES
            ]
        )
    if is_it_services_campaign(commercial_task, geography):
        return [
            {"direction": "IT_SERVICES_FREELANCE", "query": query}
            for query in _IT_SERVICES_DISCOVERY_QUERIES
        ] + [
            {"direction": "RUSSIAN_CITY_CHATS", "query": query}
            for query in _IT_CITY_CHAT_DISCOVERY_QUERIES
        ]
    if not is_daria_campaign(campaign_id, commercial_task, geography):
        return []
    return [
        {"direction": direction, "query": query}
        for direction, queries in _DARIA_DISCOVERY_QUERIES.items()
        for query in queries
    ]


def community_discovery_queries_for_campaign(
    campaign_id: str | None,
    commercial_task: str = "",
    geography: str = "",
) -> list[dict[str, str]]:
    """Find public communities by topic; buyer phrases belong to message search."""
    if is_leasing_campaign(commercial_task, geography):
        return [
            {"direction": "MOSCOW_AUTO_LEASING", "query": query}
            for query in (
                "лизинг авто Москва", "автомобили бизнес Москва", "грузовой транспорт Москва",
                "автобизнес Москва чат", "предприниматели Москва чат",
            )
        ] + [
            {"direction": "MOSCOW_SPECIAL_EQUIPMENT_LEASING", "query": query}
            for query in (
                "спецтехника Москва", "строительная техника Москва", "экскаваторы Москва",
                "грузоперевозки Москва чат", "бизнес спецтехника",
            )
        ]
    if is_it_services_campaign(commercial_task, geography):
        return [
            {"direction": "RUSSIAN_CITY_CHATS", "query": query}
            for query in _IT_CITY_CHAT_DISCOVERY_QUERIES
        ] + [
            {"direction": "IT_SERVICES_FREELANCE", "query": query}
            for query in (
                "заказы разработка сайтов", "фриланс заказы", "Telegram боты заказы",
                "CRM интеграции бизнес", "3D печать на заказ", "бизнес Красноярск чат",
            )
        ]
    return discovery_queries_for_campaign(campaign_id, commercial_task, geography)


def message_search_queries_for_campaign(
    campaign_id: str | None,
    commercial_task: str = "",
    geography: str = "",
) -> list[str]:
    """Short demand queries, independently rotated from community discovery."""
    if is_leasing_campaign(commercial_task, geography):
        return [
            "машину в лизинг", "автомобиль в лизинг", "авто в лизинг Москва",
            "спецтехнику в лизинг", "лизинг спецтехника", "экскаватор в лизинг",
            "грузовик в лизинг", "самосвал в лизинг", "тягач в лизинг",
            "условия лизинга авто", "лизинговую компанию для авто", "лизинг техника Москва",
        ]
    if is_it_services_campaign(commercial_task, geography):
        return [
            "нужен сайт", "сделать сайт", "ищу разработчика", "нужен лендинг",
            "нужен бот", "телеграм бот на заказ", "CRM интеграция", "интеграция API",
            "подключить оплату на сайт", "автоматизация бизнеса", "ИИ для бизнеса",
            "нужен VPS", "настроить сервер", "3D печать на заказ", "3D моделирование",
        ]
    return [item["query"] for item in discovery_queries_for_campaign(campaign_id, commercial_task, geography)]


def launch_check_for_campaign(campaign_id: str | None, commercial_task: str = "", geography: str = "") -> dict[str, Any]:
    plan = source_plan_for_campaign(campaign_id, commercial_task, geography)
    if not plan:
        return {"ready": True, "status": "NOT_APPLICABLE", "directions": []}
    directions = [
        {
            "direction": item["direction"],
            "status": item.get("status", "SOURCE_SETUP"),
            "connected": item["connected"],
            "blocked": item["blocked"],
            "ready": (
                item["connected"] > 0
                or (
                    item.get("requires_connection", True) is False
                    and any(source.get("access_mode") in {"PUBLIC_DEMAND", "PUBLIC_SOURCE", "DISCOVERED_PUBLIC"} for source in item.get("sources", []))
                )
            ),
        }
        for item in plan
    ]
    return {
        "ready": all(item["ready"] for item in directions),
        "status": "READY" if all(item["ready"] for item in directions) else "SOURCE_SETUP",
        "directions": directions,
    }
