"""Модель данных, имитация браслета и статистика приложения «Ритм»."""
from copy import deepcopy
from functools import wraps
from datetime import date, datetime, time, timedelta
from pathlib import Path
import hashlib
import json
import math
import os
import random

DEFAULT_PROFILE = dict(name="Пользователь", age=25, height_cm=170,
                       weight_kg=70.0, step_goal=10000, sleep_goal=8.0)


def transactional(method):
    """Ошибочная запись не оставляет в памяти несохранённые изменения."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        previous = deepcopy(self.data)
        try:
            return method(self, *args, **kwargs)
        except Exception:
            self.data = previous
            raise
    return wrapped


def number(value, label, low, high, integer=False):
    try:
        result = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError(f"{label}: введите число") from None
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{label}: допустимо от {low} до {high}")
    if integer and result != int(result):
        raise ValueError(f"{label}: требуется целое число")
    return int(result) if integer else result


def validate_profile(values):
    name = str(values.get("name", "")).strip()
    if not 1 <= len(name) <= 50 or any(ord(c) < 32 for c in name):
        raise ValueError("Имя: введите от 1 до 50 символов")
    return dict(name=name,
                age=number(values.get("age"), "Возраст", 1, 120, True),
                height_cm=number(values.get("height_cm"), "Рост, см", 50, 250),
                weight_kg=number(values.get("weight_kg"), "Вес, кг", 10, 400),
                step_goal=number(values.get("step_goal"), "Цель шагов", 500, 100000, True),
                sleep_goal=number(values.get("sleep_goal"), "Цель сна, ч", 1, 16))


def simulate_day(day, now):
    """Одна и та же дата даёт одну и ту же историю: синхронизация не перебрасывает числа."""
    seed = int.from_bytes(hashlib.sha256(("ritm-v1:"+day.isoformat()).encode()).digest()[:8], "big")
    rng = random.Random(seed)
    weekend = day.weekday() >= 5
    planned_steps = round(rng.randint(6500, 11500) * (1.35 if weekend else 1.0))
    sleep = round(min(10.0, max(5.3, rng.gauss(8.1 if weekend else 7.25, .65))), 1)
    pulse = []
    for slot in range(48):
        hour = slot / 2
        night = hour < 7 or hour >= 22
        active = 12 <= hour < 14 or 17 <= hour < 19
        bpm = round(rng.gauss(59 if night else (89 if active else 74), 3.5))
        pulse.append(dict(time=f"{slot//2:02d}:{slot%2*30:02d}", bpm=max(48, min(115, bpm))))
    if day == now.date():
        count = now.hour*2 + now.minute//30 + 1
        pulse = pulse[:count]
        # Активность распределена по дню: ночью шагов почти нет.
        knots = [(0, 0), (6, .015), (9, .18), (13, .43),
                 (18, .72), (22, .97), (24, 1.0)]
        hour = now.hour + now.minute/60 + now.second/3600
        fraction = 0.0
        for (a, fa), (b, fb) in zip(knots, knots[1:]):
            if a <= hour <= b:
                fraction = fa+(fb-fa)*(hour-a)/(b-a)
                break
        steps = round(planned_steps*fraction)
    else:
        steps = planned_steps
    return dict(steps=steps, pulse=pulse, sleep_hours=sleep,
                water_ml=0, weight_kg=None, complete=(day < now.date()))


class FitnessStore:
    def __init__(self, path):
        self.path = Path(path)
        self.data = dict(version=1, profile=deepcopy(DEFAULT_PROFILE), days={}, last_sync=None)
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                self._validate_file(loaded)
                self.data = loaded
            except (ValueError, KeyError, TypeError, OSError) as exc:
                raise ValueError(f"Не удалось прочитать {self.path.name}. "
                                 "Исходный файл сохранён без изменений. "
                                 f"Причина: {exc}") from exc

    @staticmethod
    def _validate_file(data):
        if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("days"), dict):
            raise ValueError("неподдерживаемая структура JSON")
        data["profile"] = validate_profile(data["profile"])
        for key, day in data["days"].items():
            date.fromisoformat(key)
            day["steps"] = number(day["steps"], "Шаги", 0, 200000, True)
            day["sleep_hours"] = number(day["sleep_hours"], "Сон", 0, 24)
            day["water_ml"] = number(day.get("water_ml", 0), "Вода", 0, 20000, True)
            if day.get("weight_kg") is not None:
                day["weight_kg"] = number(day["weight_kg"], "Вес", 10, 400)
            if not isinstance(day["pulse"], list) or not 1 <= len(day["pulse"]) <= 48:
                raise ValueError("неверный список пульса")
            previous = -1
            for sample in day["pulse"]:
                slot_time = time.fromisoformat(sample["time"])
                minute = slot_time.hour*60+slot_time.minute
                expected = 0 if previous < 0 else previous+30
                if minute != expected:
                    raise ValueError("измерения пульса должны идти с шагом 30 минут")
                previous = minute
                sample["bpm"] = number(sample["bpm"], "Пульс", 30, 240, True)

    @property
    def profile(self):
        return self.data["profile"]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".json.tmp")
        try:
            with temporary.open("w", encoding="utf-8") as stream:
                json.dump(self.data, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary.exists():
                temporary.unlink()

    @transactional
    def sync(self, now=None):
        now = now or datetime.now()
        today = now.date()
        days = self.data["days"]
        start = today-timedelta(days=29)
        if days:
            last = max(date.fromisoformat(key) for key in days)
            if last < today:
                start = min(start, last+timedelta(days=1))
        added = 0
        cursor = start
        while cursor <= today:
            key = cursor.isoformat()
            if key not in days or cursor == today:
                generated = simulate_day(cursor, now)
                if key in days:
                    generated["water_ml"] = days[key].get("water_ml", 0)
                    generated["weight_kg"] = days[key].get("weight_kg")
                else:
                    added += 1
                days[key] = generated
            cursor += timedelta(days=1)
        # Вчерашняя частичная запись становится полными данными завершённого дня.
        for key in list(days):
            day = date.fromisoformat(key)
            if day < today and not days[key].get("complete", False):
                old = days[key]
                days[key] = simulate_day(day, now)
                days[key]["water_ml"] = old.get("water_ml", 0)
                days[key]["weight_kg"] = old.get("weight_kg")
        self.data["last_sync"] = now.isoformat(timespec="seconds")
        self.save()
        return added

    @transactional
    def update_profile(self, values, today=None):
        profile = validate_profile(values)
        today = today or date.today()
        if today.isoformat() not in self.data["days"]:
            raise ValueError("Сначала синхронизируйте данные за сегодня")
        self.data["profile"] = profile
        self.data["days"][today.isoformat()]["weight_kg"] = profile["weight_kg"]
        self.save()

    @transactional
    def save_manual(self, weight, water, today=None):
        today = today or date.today()
        parsed_weight = None if str(weight).strip() == "" else number(weight, "Вес, кг", 10, 400)
        parsed_water = number(water, "Вода, мл", 0, 20000, True)
        key = today.isoformat()
        if key not in self.data["days"]:
            raise ValueError("Сначала синхронизируйте данные за сегодня")
        self.data["days"][key]["weight_kg"] = parsed_weight
        self.data["days"][key]["water_ml"] = parsed_water
        if parsed_weight is not None:
            self.profile["weight_kg"] = parsed_weight
        self.save()

    def period(self, days=7, today=None):
        today = today or date.today()
        start = today-timedelta(days=days-1)
        return [(key, value) for key, value in sorted(self.data["days"].items())
                if start <= date.fromisoformat(key) <= today]

    def today_summary(self, today=None):
        today = today or date.today()
        day = self.data["days"].get(today.isoformat())
        if day is None:
            return None
        profile = self.profile
        weight = day.get("weight_kg") or profile["weight_kg"]
        heart = [p["bpm"] for p in day["pulse"]]
        return dict(steps=day["steps"], km=day["steps"]*profile["height_cm"]*.415/100000,
                    calories=day["steps"]*.04*(weight/70),
                    pulse=sum(heart)/len(heart), sleep=day["sleep_hours"],
                    water=day["water_ml"], percent=day["steps"]/profile["step_goal"]*100)

    def statistics(self, days=7, today=None):
        today = today or date.today()
        records = self.period(days, today)
        if not records:
            return None
        def aggregate(values):
            return dict(mean=sum(values)/len(values), min=min(values), max=max(values))
        heart = [point["bpm"] for _, value in records for point in value["pulse"]]
        best = max(records, key=lambda pair: pair[1]["steps"])
        result = dict(steps=aggregate([v["steps"] for _, v in records]),
                      pulse=aggregate(heart),
                      sleep=aggregate([v["sleep_hours"] for _, v in records]),
                      best_date=best[0], best_steps=best[1]["steps"], count=len(records))
        cursor = today
        if self.data["days"].get(cursor.isoformat(), {}).get("steps", -1) < self.profile["step_goal"]:
            cursor -= timedelta(days=1)
        last_day, streak = cursor, 0
        while self.data["days"].get(cursor.isoformat(), {}).get("steps", -1) >= self.profile["step_goal"]:
            streak += 1
            cursor -= timedelta(days=1)
        result.update(streak=streak, streak_end=last_day.isoformat())
        return result
