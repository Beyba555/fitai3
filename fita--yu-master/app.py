from __future__ import annotations

import os
import base64
import json
import secrets
import socket
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.local", override=False)
# На Vercel каталог public обслуживает CDN. Внутри функции его может не быть.
PUBLIC_DIR = ROOT / "public"
SERVE_LOCAL_ASSETS = os.getenv("VERCEL") != "1" and PUBLIC_DIR.is_dir()
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY", "")
SESSION_SECRET = os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32)

app = FastAPI(title="FitAI")
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, same_site="lax", https_only=os.getenv("COOKIE_HTTPS", "false").lower() == "true")
templates = Jinja2Templates(directory=str(ROOT / "templates"))

GOALS = {
    "general_fitness": {"label": "Общая форма", "focus": "всё тело, баланс силы и выносливости", "reps": "10–12", "sets": 3, "rest": 60},
    "strength": {"label": "Сила", "focus": "базовые силовые движения и постепенная нагрузка", "reps": "6–8", "sets": 4, "rest": 120},
    "mobility": {"label": "Подвижность", "focus": "контроль движения, устойчивость и комфортная амплитуда", "reps": "8–10 на сторону", "sets": 2, "rest": 45},
}

# Library is grouped by goal and equipment on purpose: selection is explicit and
# deterministic, so a gym profile cannot receive home-only exercises.
CATALOG: dict[str, dict[str, list[dict[str, str]]]] = {
    "general_fitness": {
        "home": [
            {"name": "Приседание к стулу", "focus": "ноги и ягодицы", "equipment": "bodyweight"},
            {"name": "Отжимание от опоры", "focus": "грудь и руки", "equipment": "bodyweight"},
            {"name": "Ягодичный мост", "focus": "ягодицы и корпус", "equipment": "bodyweight"},
            {"name": "Тяга резинки к поясу", "focus": "спина", "equipment": "resistance_bands"},
            {"name": "Приседание с резинкой", "focus": "ноги и ягодицы", "equipment": "resistance_bands"},
            {"name": "Жим резинки от груди", "focus": "грудь и руки", "equipment": "resistance_bands"},
            {"name": "Жим гантелей стоя", "focus": "плечи и руки", "equipment": "dumbbells"},
            {"name": "Тяга верхнего блока резинки", "focus": "спина", "equipment": "resistance_bands"},
            {"name": "Подтягивание с опорой ног", "focus": "спина и руки", "equipment": "pull_up_bar"},
            {"name": "Марш на месте", "focus": "лёгкое кардио", "equipment": "bodyweight"},
        ],
        "gym": [
            {"name": "Жим ногами", "focus": "ноги и ягодицы", "equipment": "gym"},
            {"name": "Жим от груди в тренажёре", "focus": "грудь и руки", "equipment": "gym"},
            {"name": "Горизонтальная тяга блока", "focus": "спина", "equipment": "gym"},
            {"name": "Румынская тяга с гантелями", "focus": "задняя поверхность бедра", "equipment": "gym"},
            {"name": "Жим гантелей сидя", "focus": "плечи", "equipment": "gym"},
            {"name": "Эллиптический тренажёр", "focus": "лёгкое кардио", "equipment": "gym"},
        ],
    },
    "strength": {
        "home": [
            {"name": "Приседания с гантелью у груди", "focus": "сила ног", "equipment": "dumbbells"},
            {"name": "Жим гантелей лёжа на полу", "focus": "сила груди", "equipment": "dumbbells"},
            {"name": "Тяга гантели одной рукой", "focus": "сила спины", "equipment": "dumbbells"},
            {"name": "Румынская тяга с гантелями", "focus": "сила задней цепи", "equipment": "dumbbells"},
            {"name": "Приседание с натяжением резинки", "focus": "сила ног", "equipment": "resistance_bands"},
            {"name": "Тяга резинки к поясу с паузой", "focus": "сила спины", "equipment": "resistance_bands"},
            {"name": "Жим резинки от груди стоя", "focus": "сила груди", "equipment": "resistance_bands"},
            {"name": "Подтягивание с резиновой поддержкой", "focus": "сила спины", "equipment": "pull_up_bar"},
            {"name": "Подтягивание лопатками", "focus": "сила верхней части спины", "equipment": "pull_up_bar"},
            {"name": "Медленное приседание с паузой", "focus": "сила ног", "equipment": "bodyweight"},
            {"name": "Ягодичный мост с паузой", "focus": "сила ягодиц", "equipment": "bodyweight"},
            {"name": "Отжимание от устойчивой опоры", "focus": "сила верхней части тела", "equipment": "bodyweight"},
            {"name": "Подъём на носки стоя", "focus": "сила голеней", "equipment": "bodyweight"},
        ],
        "gym": [
            {"name": "Приседание со штангой к стойке", "focus": "сила ног", "equipment": "gym"},
            {"name": "Жим штанги лёжа", "focus": "сила груди", "equipment": "gym"},
            {"name": "Тяга верхнего блока", "focus": "сила спины", "equipment": "gym"},
            {"name": "Румынская тяга со штангой", "focus": "сила задней цепи", "equipment": "gym"},
            {"name": "Жим гантелей сидя", "focus": "сила плеч", "equipment": "gym"},
            {"name": "Жим ногами", "focus": "сила ног", "equipment": "gym"},
        ],
    },
    "mobility": {
        "home": [
            {"name": "Поворот грудного отдела лёжа", "focus": "подвижность грудного отдела", "equipment": "bodyweight"},
            {"name": "Кошка-корова", "focus": "мягкая подвижность спины", "equipment": "bodyweight"},
            {"name": "Растяжка сгибателей бедра", "focus": "подвижность тазобедренных", "equipment": "bodyweight"},
            {"name": "Ягодичный мост с паузой", "focus": "контроль таза", "equipment": "bodyweight"},
            {"name": "Отведение бедра с резинкой", "focus": "устойчивость таза", "equipment": "resistance_bands"},
            {"name": "Круги плечами с лёгкой резинкой", "focus": "подвижность плеч", "equipment": "resistance_bands"},
        ],
        "gym": [
            {"name": "Контролируемый жим ногами в короткой амплитуде", "focus": "контроль тазобедренных", "equipment": "gym"},
            {"name": "Тяга каната к лицу с лёгким весом", "focus": "подвижность плеч", "equipment": "gym"},
            {"name": "Разгибание бедра в кроссовере", "focus": "контроль таза", "equipment": "gym"},
            {"name": "Горизонтальная тяга блока с паузой", "focus": "контроль лопаток", "equipment": "gym"},
            {"name": "Шаг на низкую платформу", "focus": "устойчивость ног", "equipment": "gym"},
            {"name": "Наружная ротация плеча на блоке", "focus": "контроль плеч", "equipment": "gym"},
        ],
    },
}

EQUIPMENT_LABELS = {"bodyweight": "Без инвентаря", "dumbbells": "Гантели", "resistance_bands": "Резинки", "pull_up_bar": "Турник", "gym": "Зал"}
INJURY_LABELS = {"knee": "Колени", "back": "Спина", "shoulder": "Плечи", "wrist": "Запястья", "ankle": "Голеностоп"}

EXERCISE_DISPLAY = {
    "goblet-squat": ("Приседания с гантелью у груди", "Держи гантель у груди, отводи таз назад и опускайся в удобную глубину. Направляй колени по линии стоп."),
    "goblet squat": ("Приседания с гантелью у груди", "Держи гантель у груди, отводи таз назад и опускайся в удобную глубину. Направляй колени по линии стоп."),
    "приседание с гантелью у груди": ("Приседания с гантелью у груди", "Держи гантель у груди, отводи таз назад и опускайся в удобную глубину. Направляй колени по линии стоп."),
    "dead-bug": ("Мёртвый жук", "Лёжа на спине, поочерёдно выпрямляй противоположные руку и ногу. Сохраняй поясницу и корпус устойчивыми."),
    "dead bug": ("Мёртвый жук", "Лёжа на спине, поочерёдно выпрямляй противоположные руку и ногу. Сохраняй поясницу и корпус устойчивыми."),
    "мёртвый жук": ("Мёртвый жук", "Лёжа на спине, поочерёдно выпрямляй противоположные руку и ногу. Сохраняй поясницу и корпус устойчивыми."),
    "bird-dog": ("Разноимённое разгибание руки и ноги на четвереньках", "Из положения на четвереньках вытягивай противоположные руку и ногу. Удерживай корпус и таз ровно, затем поменяй сторону."),
    "bird dog": ("Разноимённое разгибание руки и ноги на четвереньках", "Из положения на четвереньках вытягивай противоположные руку и ногу. Удерживай корпус и таз ровно, затем поменяй сторону."),
    "птица-собака": ("Разноимённое разгибание руки и ноги на четвереньках", "Из положения на четвереньках вытягивай противоположные руку и ногу. Удерживай корпус и таз ровно, затем поменяй сторону."),
    "hip-hinge": ("Наклон таза назад", "Слегка согни колени и отведи таз назад, сохраняя спину нейтральной. Вернись в стойку плавно."),
    "hip-hinge-wall": ("Наклон таза назад", "Слегка согни колени и отведи таз назад к стене, сохраняя спину нейтральной. Вернись в стойку плавно."),
    "hip hinge": ("Наклон таза назад", "Слегка согни колени и отведи таз назад, сохраняя спину нейтральной. Вернись в стойку плавно."),
    "наклон таза назад": ("Наклон таза назад", "Слегка согни колени и отведи таз назад, сохраняя спину нейтральной. Вернись в стойку плавно."),
    "pallof-press": ("Жим резинки перед собой с сопротивлением вращению корпуса", "Встань боком к закреплённой резинке, выжми её от груди и удерживай корпус прямо, не поворачиваясь."),
    "cable-pallof-press": ("Жим резинки перед собой с сопротивлением вращению корпуса", "Встань боком к закреплённой резинке, выжми её от груди и удерживай корпус прямо, не поворачиваясь."),
    "pallof press": ("Жим резинки перед собой с сопротивлением вращению корпуса", "Встань боком к закреплённой резинке, выжми её от груди и удерживай корпус прямо, не поворачиваясь."),
    "жим от груди в кроссовере стоя": ("Жим резинки перед собой с сопротивлением вращению корпуса", "Встань боком к закреплённой резинке, выжми её от груди и удерживай корпус прямо, не поворачиваясь."),
    "ankle-rocks": ("Покачивания коленом вперёд для мобилизации голеностопа", "Поставь стопу ровно и плавно веди колено вперёд над носком, не отрывая пятку. Двигайся без рывков."),
    "ankle rocks": ("Покачивания коленом вперёд для мобилизации голеностопа", "Поставь стопу ровно и плавно веди колено вперёд над носком, не отрывая пятку. Двигайся без рывков."),
    "90-90-hip-switch": ("Переключение положения ног в позиции 90/90", "Сядь, согнув обе ноги примерно под прямым углом, и плавно переводи колени из стороны в сторону в удобной амплитуде."),
    "90/90 hip switch": ("Переключение положения ног в позиции 90/90", "Сядь, согнув обе ноги примерно под прямым углом, и плавно переводи колени из стороны в сторону в удобной амплитуде."),
    "cat-cow": ("Кошка-корова", "На четвереньках плавно округляй спину, затем мягко расправляй её. Не запрокидывай голову и не форсируй амплитуду."),
    "кошка-корова": ("Кошка-корова", "На четвереньках плавно округляй спину, затем мягко расправляй её. Не запрокидывай голову и не форсируй амплитуду."),
    "wall-slide": ("Скольжение руками по стене", "Прижми предплечья к стене и медленно скользи ими вверх в комфортной амплитуде, не поднимая плечи к ушам."),
    "wall-slides": ("Скольжение руками по стене", "Прижми предплечья к стене и медленно скользи ими вверх в комфортной амплитуде, не поднимая плечи к ушам."),
    "wall slides": ("Скольжение руками по стене", "Прижми предплечья к стене и медленно скользи ими вверх в комфортной амплитуде, не поднимая плечи к ушам."),
    "wall-push-up-plus": ("Отжимания от стены с дополнительным движением лопаток", "Отожмись от стены, а в верхней точке мягко оттолкнись ещё немного, разводя лопатки. Не прогибай поясницу."),
    "wall push-up plus": ("Отжимания от стены с дополнительным движением лопаток", "Отожмись от стены, а в верхней точке мягко оттолкнись ещё немного, разводя лопатки. Не прогибай поясницу."),
    "knee-to-wall": ("Касание стены коленом для разработки голеностопа", "Поставь стопу перед стеной и веди колено к стене над носком, удерживая пятку на полу."),
    "cossack-squat": ("Казачий присед", "Переноси таз в сторону, сгибая одну ногу и оставляя другую вытянутой. Используй опору и комфортную глубину."),
    "cossack squat": ("Казачий присед", "Переноси таз в сторону, сгибая одну ногу и оставляя другую вытянутой. Используй опору и комфортную глубину."),
    "band-pull-apart": ("Разведение резинки перед собой", "Держи резинку перед грудью и разводи руки в стороны, сводя лопатки. Не поднимай плечи."),
    "band pull apart": ("Разведение резинки перед собой", "Держи резинку перед грудью и разводи руки в стороны, сводя лопатки. Не поднимай плечи."),
    "hip-airplane": ("Самолёт на одной ноге", "Стоя на одной ноге с опорой, плавно поворачивай таз внутрь и наружу, удерживая опорную ногу устойчивой."),
    "hip airplane": ("Самолёт на одной ноге", "Стоя на одной ноге с опорой, плавно поворачивай таз внутрь и наружу, удерживая опорную ногу устойчивой."),
}
EXERCISE_DISPLAY.update({
    "wall-hip-hinge": ("Наклон таза назад", "Слегка согни колени и отведи таз назад к стене, сохраняя спину нейтральной. Вернись в стойку плавно."),
    "cossack squat с опорой": ("Казачий присед", "Переноси таз в сторону, сгибая одну ногу и оставляя другую вытянутой. Используй опору и комфортную глубину."),
    "hip airplane с опорой": ("Самолёт на одной ноге", "Стоя на одной ноге с опорой, плавно поворачивай таз внутрь и наружу, удерживая опорную ногу устойчивой."),
})
for display_name, technique in set(EXERCISE_DISPLAY.values()):
    EXERCISE_DISPLAY.setdefault(display_name.casefold(), (display_name, technique))

EXERCISE_TECHNIQUE = {
    "отжимания от стены": "Встань на расстоянии шага от стены и поставь ладони на уровне груди. Согни локти, приблизь грудь к стене и плавно оттолкнись.",
    "вставание со стула": "Поставь стопы под колени, наклони корпус немного вперёд и встань. Медленно сядь обратно, при необходимости держась за опору.",
    "подъём на носки": "Встань рядом с устойчивой опорой. Поднимись на носки, ненадолго задержись и медленно опусти пятки.",
    "шаги на месте": "Шагай на месте в ровном комфортном темпе, мягко ставя стопы и поднимая колени на удобную высоту.",
    "наклон корпуса у стены": "Встань спиной к стене на небольшом расстоянии. Слегка согни колени, отведи таз назад до касания стены и вернись в стойку.",
    "разведение ног лёжа на боку": "Ляг на бок, вытяни ноги и держи таз неподвижно. Подними верхнюю ногу без разворота носка вверх и плавно опусти.",
    "подъём рук лёжа на животе": "Ляг на живот и вытяни руки вперёд или в стороны. Слегка подними руки, не запрокидывая голову и не прогибая поясницу.",
    "жим ногами в тренажёре": "Поставь стопы на платформу примерно на ширине плеч. Опускай платформу в удобной амплитуде и не выпрямляй колени рывком.",
    "тяга верхнего блока к груди": "Сядь устойчиво и возьмись за рукоять. Потяни её к верхней части груди, не раскачиваясь, затем медленно выпрями руки.",
    "сгибание ног в тренажёре": "Настрой валик над пятками и плавно согни ноги, подтягивая его к себе. Медленно вернись в исходное положение.",
    "жим вверх в тренажёре": "Прижми спину к опоре и возьмись за рукояти на уровне плеч. Плавно выжми их вверх и контролируемо опусти.",
    "отведение ноги назад в кроссовере": "Держась за опору, плавно отведи ногу с манжетой назад. Сохраняй корпус ровным и не прогибай поясницу.",
    "жим гантелей лёжа": "Ляг на скамью, поставь стопы на пол и опускай гантели к груди под контролем. Выжми их вверх без удара друг о друга.",
    "велотренажёр в спокойном темпе": "Крути педали в ровном комфортном темпе. Настрой сиденье так, чтобы колено оставалось слегка согнутым в нижней точке.",
    "тяга каната к лицу": "Тяни канат к уровню лица, разводя кисти в стороны. Держи корпус неподвижно и не поднимай плечи.",
    "горизонтальная тяга блока": "Сядь устойчиво, возьмись за рукоять и тяни её к нижним рёбрам. Медленно выпрями руки, не округляя спину.",
    "горизонтальная тяга блока с паузой": "Сядь устойчиво и тяни рукоять к корпусу. На секунду сведи лопатки, затем плавно верни рукоять.",
    "жим гантелей лёжа на полу": "Ляг на спину, согни колени и держи гантели у груди. Выжми их вверх, затем опусти локти до лёгкого касания пола.",
    "жим гантелей сидя": "Сядь с опорой для спины и держи гантели у плеч. Выжимай их вверх без рывка и прогиба в пояснице.",
    "жим гантелей стоя": "Встань устойчиво, напряги живот и держи гантели у плеч. Выжимай их вверх, не раскачивая корпус.",
    "жим ногами": "Поставь стопы на платформу примерно на ширине плеч. Опускай платформу в удобной амплитуде, направляя колени по линии носков.",
    "жим от груди в тренажёре": "Настрой сиденье так, чтобы рукояти были на уровне груди. Выжимай их вперёд и плавно возвращай, не бросая вес.",
    "жим резинки от груди": "Закрепи резинку позади себя и держи её у груди. Выжимай руки вперёд, сохраняя корпус устойчивым.",
    "жим резинки от груди стоя": "Закрепи резинку позади себя на уровне груди. Встань устойчиво, выжми руки вперёд и медленно верни их.",
    "жим штанги лёжа": "Ляг на скамью, поставь стопы на пол и опускай гриф к середине груди под контролем. Поднимай его плавно; выполняй со страховкой.",
    "контролируемый жим ногами в короткой амплитуде": "Поставь стопы на платформу и двигай её в небольшой комфортной амплитуде. Следи, чтобы колени двигались по линии носков.",
    "кошка-корова": "Встань на четвереньки. На выдохе мягко округли спину, на вдохе верни её в нейтральное положение без резких прогибов.",
    "круги плечами с лёгкой резинкой": "Держи лёгкую резинку перед собой и плавно проводи руки по небольшой дуге. Двигайся без боли и не поднимай плечи к ушам.",
    "марш на месте": "Шагай на месте в ровном темпе, мягко ставя стопы и поднимая колени на удобную высоту.",
    "медленное приседание с паузой": "Отведи таз назад и медленно присядь в удобную глубину. Сделай короткую паузу и поднимись, удерживая колени над стопами.",
    "наружная ротация плеча на блоке": "Встань боком к блоку, прижми локоть к туловищу и плавно отводи предплечье наружу. Не разворачивай корпус.",
    "отведение бедра с резинкой": "Надень резинку выше колен и встань устойчиво. Отводи ногу в сторону без наклона корпуса, затем медленно верни её.",
    "отжимание от опоры": "Поставь ладони на устойчивую опору чуть шире плеч. Сгибай локти, опуская грудь к опоре, и оттолкнись назад.",
    "отжимание от устойчивой опоры": "Убедись, что опора не скользит. Держи тело прямой линией, опускай грудь к опоре и выжимайся вверх без провисания таза.",
    "поворот грудного отдела лёжа": "Ляг на бок, согни ноги и медленно раскрой верхнюю руку в сторону. Поворачивай грудную клетку в комфортной амплитуде.",
    "подтягивание лопатками": "Повисни на турнике с прямыми руками и опусти плечи от ушей, слегка сводя лопатки. Не сгибай локти; используй опору или резину при необходимости.",
    "подтягивание с опорой ног": "Возьмись за перекладину и поставь ноги на устойчивую опору. Подтягивай грудь вверх, помогая себе ногами, затем плавно опустись.",
    "подтягивание с резиновой поддержкой": "Надёжно закрепи резину на перекладине и поставь в неё колено или стопу. Подтягивайся без раскачивания и плавно опускайся.",
    "подъём на носки стоя": "Встань рядом с устойчивой опорой. Поднимись на носки, ненадолго задержись и медленно опусти пятки.",
    "приседание к стулу": "Встань перед устойчивым стулом, отведи таз назад и коснись сиденья. Поднимись, направляя колени по линии стоп.",
    "приседание с натяжением резинки": "Встань на резинку и держи её у плеч. Отведи таз назад, присядь в удобную глубину и поднимись без рывка.",
    "приседание с резинкой": "Надень резинку выше колен. Присядь, отводя таз назад и мягко направляя колени наружу по линии стоп.",
    "приседание со штангой к стойке": "Установи страховочные упоры и возьми лёгкий вес под контролем тренера. Отведи таз назад, присядь в комфортную глубину и встань, не сводя колени внутрь.",
    "приседания с гантелью у груди": "Держи гантель у груди, отводи таз назад и опускайся в удобную глубину. Направляй колени по линии стоп.",
    "разгибание бедра в кроссовере": "Встань лицом к опоре, закрепи манжету на щиколотке и плавно отведи ногу назад. Не прогибай поясницу и не раскачивайся.",
    "растяжка сгибателей бедра": "Сделай неглубокий выпад на колено и слегка подкрути таз назад. Перенеси таз вперёд до мягкого натяжения спереди бедра.",
    "румынская тяга с гантелями": "Держи гантели близко к ногам, слегка согни колени и отведи таз назад. Сохраняй спину ровной и поднимись за счёт движения таза.",
    "румынская тяга со штангой": "Держи гриф близко к ногам, слегка согни колени и отведи таз назад. Сохраняй спину ровной, поднимайся плавно и используй посильный вес.",
    "тяга верхнего блока": "Сядь устойчиво и возьмись за рукоять шире плеч. Потяни её к верхней части груди, затем медленно выпрями руки.",
    "тяга верхнего блока резинки": "Закрепи резинку выше головы и сядь или встань устойчиво. Тяни локти вниз к бокам, затем медленно отпусти руки вверх.",
    "тяга гантели одной рукой": "Обопрись свободной рукой о скамью, держи спину ровно и тяни гантель к тазу. Опускай её плавно, не разворачивая корпус.",
    "тяга каната к лицу с лёгким весом": "Тяни канат к уровню лица, разводя кисти в стороны. Держи корпус неподвижно и не поднимай плечи.",
    "тяга резинки к поясу": "Закрепи резинку перед собой и сядь или встань устойчиво. Тяни локти назад к поясу, затем медленно выпрями руки.",
    "тяга резинки к поясу с паузой": "Тяни резинку к поясу, на секунду сведи лопатки и удержи корпус ровно. Медленно верни руки вперёд.",
    "шаг на низкую платформу": "Поставь всю стопу на низкую устойчивую платформу. Поднимись, отталкиваясь рабочей ногой, и плавно спустись.",
    "эллиптический тренажёр": "Двигайся в ровном комфортном темпе, держи корпус прямо и не опирайся всем весом на рукояти.",
    "ягодичный мост": "Ляг на спину, согни колени и поставь стопы на пол. Подними таз до ровной линии корпуса, не переразгибая поясницу.",
    "ягодичный мост с паузой": "Ляг на спину и согни колени. Подними таз, мягко напряги ягодицы на секунду и опусти его под контролем.",
}


def localize_exercise(exercise: dict[str, Any]) -> dict[str, Any]:
    localized = dict(exercise)
    for value in (localized.get("slug"), localized.get("name")):
        if isinstance(value, str):
            display = EXERCISE_DISPLAY.get(value.casefold())
            if display:
                localized["name"], localized["description"] = display
                break
    name = localized.get("name")
    if isinstance(name, str):
        technique = EXERCISE_TECHNIQUE.get(name.casefold())
        if technique:
            localized["description"] = technique
    return localized


def localize_sessions(sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for session in sessions:
        localized = dict(session)
        localized["exercises"] = [localize_exercise(exercise) for exercise in session.get("exercises", [])]
        result.append(localized)
    return result


def page(request: Request, name: str, **context: Any) -> HTMLResponse:
    # Локально стили обновляются при сохранении файла, на Vercel — при деплое.
    if SERVE_LOCAL_ASSETS:
        context["styles_version"] = (PUBLIC_DIR / "styles.css").stat().st_mtime_ns
    else:
        context["styles_version"] = os.getenv("VERCEL_GIT_COMMIT_SHA") or os.getenv("VERCEL_DEPLOYMENT_ID") or "1"
    context["user"] = request.session.get("user")
    context["notice"] = request.session.pop("notice", None)
    return templates.TemplateResponse(request, name, context)


def configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY)


def api_request(path: str, *, method: str = "GET", token: str | None = None, data: Any = None, params: dict[str, Any] | None = None, prefer: str | None = None) -> Any:
    if not configured():
        raise RuntimeError("Не настроены ключи Supabase. Добавьте их в .env по инструкции в README.")
    headers = {"apikey": SUPABASE_KEY, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if prefer:
        headers["Prefer"] = prefer
    try:
        response = httpx.request(method, f"{SUPABASE_URL.rstrip('/')}{path}", headers=headers, json=data, params=params, timeout=20)
    except httpx.RequestError as exc:
        raise RuntimeError("Не удалось подключиться к Supabase. Проверьте интернет, VPN, брандмауэр и адрес Supabase. Запрос ссылки не отправлен.") from exc
    if response.status_code >= 400:
        try:
            details = response.json().get("msg") or response.json().get("message") or response.json().get("error_description")
        except (ValueError, AttributeError):
            details = response.text
        details = str(details or "Ошибка соединения с Supabase")
        if "save_python_program" in details and "schema cache" in details.lower():
            raise RuntimeError(
                "Supabase пока не видит функцию сохранения программы. Примените миграцию "
                "202612200004_workout_tracking.sql в SQL Editor; если функция уже создана, "
                "выполните NOTIFY pgrst, 'reload schema'; и повторите отправку анкеты."
            )
        if "row-level security policy" in details.lower() and any(
            f'"{table}"' in details.lower() for table in ("programs", "program_weeks", "workouts")
        ):
            raise RuntimeError(
                "Supabase блокирует сохранение программы политикой доступа. Примените миграцию "
                "202612220001_program_save_rls.sql в SQL Editor и повторите отправку анкеты."
            )
        raise RuntimeError(details)
    return response.json() if response.content else None


def rest(table: str, *, method: str = "GET", token: str | None = None, data: Any = None, params: dict[str, Any] | None = None, prefer: str | None = None) -> Any:
    return api_request(f"/rest/v1/{table}", method=method, token=token, data=data, params=params, prefer=prefer)


def signed_in(request: Request) -> bool:
    return bool(request.session.get("access_token") and request.session.get("user"))


def token_for(request: Request) -> str:
    token = request.session["access_token"]
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        expires_at = json.loads(base64.urlsafe_b64decode(payload)).get("exp", 0)
    except (ValueError, IndexError, json.JSONDecodeError):
        expires_at = 0
    if expires_at and expires_at < time.time() + 60 and request.session.get("refresh_token"):
        session = api_request("/auth/v1/token?grant_type=refresh_token", method="POST", data={"refresh_token": request.session["refresh_token"]})
        request.session["access_token"] = session["access_token"]
        request.session["refresh_token"] = session.get("refresh_token", request.session["refresh_token"])
        token = session["access_token"]
    return token


def current_user(request: Request) -> dict[str, Any]:
    if not signed_in(request):
        raise RuntimeError("Сначала войдите в аккаунт.")
    return request.session["user"]


def make_program(profile: dict[str, Any]) -> dict[str, Any]:
    goal = profile.get("goal", "general_fitness")
    target = GOALS.get(goal, GOALS["general_fitness"])
    equipment = set(profile.get("equipment") or ["bodyweight"])
    gym = "gym" in equipment
    catalog = CATALOG.get(goal, CATALOG["general_fitness"])["gym" if gym else "home"]
    allowed = [x for x in catalog if x["equipment"] == "gym" or x["equipment"] in equipment or x["equipment"] == "bodyweight"]
    if len(allowed) < 3:
        allowed = [x for x in catalog if x["equipment"] == ("gym" if gym else "bodyweight")]
    sessions_count = min(int(profile.get("sessions_per_week", 2)), 3 if int(profile.get("age", 30)) < 18 else 4)
    injuries = set(profile.get("injuries") or [])
    avoid = {"knee": ("присед", "шаг на", "жим ногами"), "back": ("тяга", "поворот грудного", "кошка-корова"), "shoulder": ("жим от груди", "жим штанги", "жим гантелей", "плеч", "отжимание"), "wrist": ("отжимание", "кошка-корова"), "ankle": ("шаг на", "марш")}
    safe = [e for e in allowed if not any(term in e["name"].lower() for injury in injuries for term in avoid.get(injury, ()))]
    if len(safe) >= 3:
        allowed = safe
    age = int(profile.get("age", 30))
    beginner = profile.get("experience", "beginner") == "beginner"
    sets = min(target["sets"], 2 if age < 18 or beginner else target["sets"])
    sessions = []
    for index in range(sessions_count):
        selected = allowed[index::sessions_count] + allowed[:index]
        # Keep each session varied and preserve the explicit goal split.
        selected = selected[:4]
        sessions.append({"title": ["Ритм и контроль", "Сила и устойчивость", "Собранное движение", "Уверенный прогресс"][index], "exercises": [{**localize_exercise(exercise), "sets": sets, "reps": target["reps"], "rest": target["rest"]} for exercise in selected]})
    return {"title": f"{target['label']} · план на 4 недели", "summary": f"Фокус: {target['focus']}. {sessions_count} занятия в неделю · {'только оборудование зала' if gym else 'домашний инвентарь и упражнения с весом тела'}.", "goal": goal, "sessions": sessions, "weeks": 4}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if not signed_in(request):
        return page(request, "auth.html", mode="login", error=None)
    token = token_for(request)
    user_id = request.session["user"]["id"]
    try:
        profiles = rest("questionnaires", token=token, params={"user_id": f"eq.{user_id}", "select": "*", "limit": "1"})
        profile = profiles[0] if profiles else None
        programs = rest("programs", token=token, params={"user_id": f"eq.{user_id}", "is_active": "eq.true", "select": "id,title,summary,created_at", "limit": "1"})
        program = programs[0] if programs else None
        weeks = rest("program_weeks", token=token, params={"program_id": f"eq.{program['id']}", "select": "week_number,sessions", "order": "week_number.asc"}) if program else []
        if program and weeks:
            program["sessions"] = localize_sessions(weeks[0]["sessions"])
        workouts = rest("workouts", token=token, params={"user_id": f"eq.{user_id}", "select": "id,title,status,scheduled_date,programs!inner(is_active)", "programs.is_active": "eq.true", "order": "scheduled_date.asc", "limit": "12"})
        return page(request, "dashboard.html", profile=profile, program=program, workouts=workouts or [], goal_labels=GOALS)
    except RuntimeError as exc:
        request.session["notice"] = str(exc)
        return page(request, "auth.html", mode="login", error=None)


@app.get("/workouts", response_class=HTMLResponse)
def workout_list(request: Request):
    if not signed_in(request):
        return RedirectResponse("/", status_code=303)
    try:
        user = current_user(request)
        workouts = rest("workouts", token=token_for(request), params={"user_id": f"eq.{user['id']}", "select": "id,title,status,scheduled_date,week_number,exercises,programs!inner(is_active)", "programs.is_active": "eq.true", "order": "scheduled_date.asc"})
        workouts = [{**workout, "exercises": [localize_exercise(exercise) for exercise in workout.get("exercises", [])]} for workout in (workouts or [])]
        return page(request, "workouts.html", workouts=workouts)
    except (RuntimeError, httpx.HTTPError) as exc:
        return page(request, "workouts.html", workouts=[], error=str(exc))


@app.post("/workouts/{workout_id}/complete")
def complete_workout(request: Request, workout_id: str):
    if not signed_in(request):
        return RedirectResponse("/", status_code=303)
    try:
        api_request("/rest/v1/rpc/complete_python_workout", method="POST", token=token_for(request), data={"p_workout_id": workout_id})
        request.session["notice"] = "Тренировка отмечена как выполненная. Отличная работа!"
    except (RuntimeError, httpx.HTTPError) as exc:
        request.session["notice"] = f"Не удалось отметить тренировку: {exc}"
    return RedirectResponse("/workouts", status_code=303)


@app.get("/progress", response_class=HTMLResponse)
def progress(request: Request):
    if not signed_in(request):
        return RedirectResponse("/", status_code=303)
    try:
        user = current_user(request)
        workouts = rest("workouts", token=token_for(request), params={"user_id": f"eq.{user['id']}", "select": "id,title,status,scheduled_date,week_number,programs!inner(is_active)", "programs.is_active": "eq.true", "order": "scheduled_date.asc"})
        workouts = workouts or []
        completed = [workout for workout in workouts if workout.get("status") == "completed"]
        percent = round((len(completed) / len(workouts)) * 100) if workouts else 0
        return page(request, "progress.html", workouts=workouts, completed=len(completed), total=len(workouts), percent=percent)
    except (RuntimeError, httpx.HTTPError) as exc:
        return page(request, "progress.html", workouts=[], completed=0, total=0, percent=0, error=str(exc))


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return page(request, "auth.html", mode="register", error=None)


@app.post("/auth", response_class=HTMLResponse)
def auth(request: Request, mode: str = Form(...), email: str = Form(...), password: str = Form(...)):
    path = "/auth/v1/signup" if mode == "register" else "/auth/v1/token?grant_type=password"
    try:
        result = api_request(path, method="POST", data={"email": email.strip(), "password": password})
        if not result.get("access_token"):
            return page(request, "auth.html", mode="login", error="Проверьте почту и подтвердите адрес, затем войдите.")
        request.session.clear()
        request.session.update({"access_token": result["access_token"], "refresh_token": result.get("refresh_token"), "user": result["user"]})
        return RedirectResponse("/", status_code=303)
    except (RuntimeError, httpx.HTTPError) as exc:
        return page(request, "auth.html", mode=mode, error=str(exc))


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_page(request: Request):
    return page(request, "auth.html", mode="forgot", error=None)


@app.post("/forgot-password", response_class=HTMLResponse)
def forgot(request: Request, email: str = Form(...)):
    try:
        api_request("/auth/v1/recover", method="POST", data={"email": email.strip(), "redirect_to": os.getenv("PASSWORD_RESET_REDIRECT", "http://localhost:8000/reset-password")})
        return page(request, "auth.html", mode="forgot", error="Если аккаунт с таким адресом существует, ссылка для сброса уже отправлена.")
    except (RuntimeError, httpx.HTTPError) as exc:
        return page(request, "auth.html", mode="forgot", error=str(exc))


@app.get("/reset-password", response_class=HTMLResponse)
def reset_page(request: Request, access_token: str = "", token_hash: str = "", type: str = ""):
    if access_token:
        request.session["reset_token"] = access_token
    elif token_hash and type == "recovery":
        try:
            result = api_request("/auth/v1/verify", method="POST", data={"token_hash": token_hash, "type": "recovery"})
            request.session["reset_token"] = result.get("access_token", "")
        except RuntimeError as exc:
            return page(request, "reset.html", error=f"Ссылка недействительна или истекла: {exc}")
    if not request.session.get("reset_token"):
        return page(request, "reset.html", error="Откройте ссылку восстановления из письма. Если она истекла, запросите новую.")
    return page(request, "reset.html", error=None)


@app.post("/reset-password", response_class=HTMLResponse)
def reset_password(request: Request, password: str = Form(...), repeat_password: str = Form(...)):
    token = request.session.get("reset_token")
    if not token:
        return page(request, "reset.html", error="Ссылка восстановления недействительна или истекла.")
    if len(password) < 8:
        return page(request, "reset.html", error="Новый пароль должен содержать не менее 8 символов.")
    if password != repeat_password:
        return page(request, "reset.html", error="Пароли не совпадают.")
    try:
        api_request("/auth/v1/user", method="PUT", token=token, data={"password": password})
        request.session.pop("reset_token", None)
        request.session["notice"] = "Пароль обновлён. Теперь войдите с новым паролем."
        return RedirectResponse("/", status_code=303)
    except RuntimeError as exc:
        return page(request, "reset.html", error=f"Не удалось обновить пароль: {exc}")


@app.get("/questionnaire", response_class=HTMLResponse)
def questionnaire_page(request: Request):
    if not signed_in(request):
        return RedirectResponse("/", status_code=303)
    return page(request, "questionnaire.html", error=None, goals=GOALS, equipment=EQUIPMENT_LABELS, injuries=INJURY_LABELS)


@app.post("/questionnaire", response_class=HTMLResponse)
def questionnaire(request: Request, age: int = Form(...), height_cm: float = Form(...), weight_kg: float = Form(...), sessions_per_week: int = Form(...), experience: str = Form(...), goal: str = Form(...), equipment: list[str] = Form(default=[]), injuries: list[str] = Form(default=[]), consent: str = Form(default="")):
    try:
        user = current_user(request)
        if consent != "yes":
            raise RuntimeError("Подтвердите согласие на обработку сведений из анкеты.")
        if age < 14 or age > 100 or not 120 <= height_cm <= 230 or not 30 <= weight_kg <= 250:
            raise RuntimeError("Проверьте возраст, рост и вес: значения за пределами допустимого диапазона.")
        if age < 18:
            sessions_per_week = min(sessions_per_week, 3)
        if goal not in GOALS or experience not in ("beginner", "intermediate") or not 2 <= sessions_per_week <= 4:
            raise RuntimeError("Проверьте выбранные цель, опыт и число тренировок.")
        equipment = [x for x in equipment if x in EQUIPMENT_LABELS] or ["bodyweight"]
        injuries = [x for x in injuries if x in INJURY_LABELS]
        token = token_for(request)
        profile = {"user_id": user["id"], "age": age, "height_cm": height_cm, "weight_kg": weight_kg, "sessions_per_week": sessions_per_week, "experience": experience, "goal": goal, "equipment": equipment, "injuries": injuries, "consent_health_data": True}
        program = make_program(profile)
        api_request("/rest/v1/rpc/save_python_program", method="POST", token=token, data={"p_profile": profile, "p_program": program})
        request.session["notice"] = "Анкета сохранена, создана новая программа под выбранную цель."
        return RedirectResponse("/", status_code=303)
    except (RuntimeError, httpx.HTTPError) as exc:
        return page(request, "questionnaire.html", error=str(exc), goals=GOALS, equipment=EQUIPMENT_LABELS, injuries=INJURY_LABELS)


@app.get("/health")
def health():
    return {"status": "ok", "supabase_configured": configured()}


if SERVE_LOCAL_ASSETS:
    app.mount("/", StaticFiles(directory=str(PUBLIC_DIR)), name="public")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    print(f"FitAI на этом компьютере: http://127.0.0.1:{port}")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route_probe:
            route_probe.connect(("192.0.2.1", 80))
            mobile_ip = route_probe.getsockname()[0]
        if not mobile_ip.startswith("127."):
            print(f"FitAI на телефоне в той же сети: http://{mobile_ip}:{port}")
    except OSError:
        print("Чтобы открыть FitAI на телефоне, узнай IPv4 компьютера командой ipconfig.")
    uvicorn.run(app, host=host, port=port)

