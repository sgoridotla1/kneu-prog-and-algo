"""Варіант 64. Контроль партій деталей"""
import functools
import inspect
import json
import time
from dataclasses import dataclass

DATABASE = "lab10_database.json"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

DICT = {
    "groups": {
        "A": "Деталі корпусу",
        "B": "Кріпильні деталі",
        "C": "Рухомі деталі",
        "TEAM": "Робоча добірка",
        "CHECK": "На перевірці",
        "NEW": "Нові записи"
    },
    "fields": {
        "id": "Ідентифікатор",
        "group": "Група",
        "a": "Загальна кількість перевірених одиниць",
        "b": "Кількість непридатних одиниць",
        "s": "Цілий відсоток придатних одиниць"
    }
}

MESSAGES = {
    "OK": "виконано.",
    "ДАНІ": "відхилено. Некоректні дані команди.",
    "ДУБЛЬ": "відхилено. Запис із таким ідентифікатором уже існує.",
    "НЕМАЄ": "відхилено. Запис із таким ідентифікатором відсутній.",
    "МЕЖІ": "відхилено. Порушено допустимі межі запису або реєстру."
}


@dataclass
class Record:
    id: int
    group: str
    a: int
    b: int


def good_id(x) -> bool:
    return type(x) == int and 1 <= x <= 9999


def good_group(x) -> bool:
    if type(x) != str or len(x) < 1 or len(x) > 8:
        return False
    if x[0] not in LETTERS:
        return False
    for c in x:
        if c not in LETTERS and c not in "0123456789_":
            return False
    return True


def good_ab(a, b) -> bool:
    if type(a) != int or type(b) != int:
        return False
    return 0 <= a <= 10000 and 0 <= b <= a


def good_record(r: Record) -> bool:
    return good_id(r.id) and good_group(r.group) and good_ab(r.a, r.b)


def make_record(d) -> Record:
    if type(d) != dict or sorted(d.keys()) != ["a", "b", "group", "id"]:
        raise ValueError("ДАНІ")
    r = Record(d["id"], d["group"], d["a"], d["b"])
    if not good_record(r):
        raise ValueError("ДАНІ")
    return r


def percent(r: Record) -> int:
    if r.a == 0:
        return 0
    return (r.a - r.b) * 100 // r.a


def group_name(code: str, dictionary: dict) -> str:
    if code in dictionary["groups"]:
        return code + " (" + dictionary["groups"][code] + ")"
    return code


class Registry:
    def __init__(self, records: list[Record]):
        if len(records) > 200:
            raise ValueError("ДАНІ")
        ids = []
        for r in records:
            if not good_record(r) or r.id in ids:
                raise ValueError("ДАНІ")
            ids.append(r.id)
        self.records = [Record(r.id, r.group, r.a, r.b) for r in records]

    def snapshot(self) -> list[Record]:
        return [Record(r.id, r.group, r.a, r.b) for r in self.records]


def load_registry(path: str) -> Registry:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if type(data) != list:
        raise ValueError("ДАНІ")
    records = []
    for d in data:
        records.append(make_record(d))
    return Registry(records)


def save_registry(registry: Registry, path: str) -> None:
    data = []
    for r in sorted(registry.records, key=lambda r: r.id):
        data.append({"id": r.id, "group": r.group, "a": r.a, "b": r.b})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def linear_search(records: list[Record], q: int) -> Record | None:
    for r in records:
        if r.id == q:
            return r
    return None


def binary_search(records: list[Record], q: int) -> Record | None:
    l = 0
    r = len(records) - 1
    while l <= r:
        mid = (l + r) // 2
        if records[mid].id == q:
            return records[mid]
        elif records[mid].id < q:
            l = mid + 1
        else:
            r = mid - 1
    return None


def timed(label: str, log: list, clock=time.perf_counter):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = clock()
            try:
                result = func(*args, **kwargs)
            except Exception:
                log.append((label, False, clock() - start))
                raise
            log.append((label, True, clock() - start))
            return result
        return wrapper
    return decorator


journal: list = []


def apply_command(registry: Registry, raw: str) -> str:
    """Зміна реєстру."""
    try:
        cmd = json.loads(raw)
    except ValueError:
        raise ValueError("ДАНІ")
    if type(cmd) != dict:
        raise ValueError("ДАНІ")
    op = cmd.get("op")
    keys = sorted(cmd.keys())
    records = registry.records

    if op == "ADD":
        if keys != ["op", "record"]:
            raise ValueError("ДАНІ")
        new = make_record(cmd["record"])
        if linear_search(records, new.id) != None:
            raise ValueError("ДУБЛЬ")
        if len(records) >= 200:
            raise ValueError("МЕЖІ")
        records.append(new)
        return "OK"

    if op == "ADJUST":
        if keys != ["da", "db", "id", "op"] or not good_id(cmd["id"]):
            raise ValueError("ДАНІ")
        da = cmd["da"]
        db = cmd["db"]
        if type(da) != int or type(db) != int:
            raise ValueError("ДАНІ")
        if da < -10000 or da > 10000 or db < -10000 or db > 10000:
            raise ValueError("ДАНІ")
        rec = linear_search(records, cmd["id"])
        if rec == None:
            raise ValueError("НЕМАЄ")
        if not good_ab(rec.a + da, rec.b + db):
            raise ValueError("МЕЖІ")
        rec.a = rec.a + da
        rec.b = rec.b + db
        return "OK"

    if op == "MOVE":
        if keys != ["group", "id", "op"] or not good_id(cmd["id"]) or not good_group(cmd["group"]):
            raise ValueError("ДАНІ")
        rec = linear_search(records, cmd["id"])
        if rec == None:
            raise ValueError("НЕМАЄ")
        rec.group = cmd["group"]
        return "OK"

    if op == "DELETE":
        if keys != ["id", "op"] or not good_id(cmd["id"]):
            raise ValueError("ДАНІ")
        rec = linear_search(records, cmd["id"])
        if rec == None:
            raise ValueError("НЕМАЄ")
        records.remove(rec)
        return "OK"

    raise ValueError("ДАНІ")


original_apply_command = apply_command
apply_command = timed("change", journal)(apply_command)


def analyze(registry: Registry, group: str, threshold: int, search_id: int, dictionary: dict) -> list[str]:
    """Аналіз реєстру."""
    records = registry.snapshot()
    found = linear_search(records, search_id)
    found2 = binary_search(sorted(records, key=lambda r: r.id), search_id)
    if found != found2:
        raise RuntimeError("Пошук дав різні результати")

    f = dictionary["fields"]
    lines = []
    if found == None:
        lines.append("Запис із заданим ідентифікатором не знайдено.")
    else:
        lines.append(f"Знайдений запис. {f['id']} - {found.id}. {f['group']} - {group_name(found.group, dictionary)}. "
                     f"{f['a']} - {found.a}. {f['b']} - {found.b}. {f['s']} - {percent(found)}.")

    selected = []
    for r in records:
        if (group == "*" or r.group == group) and percent(r) >= threshold:
            selected.append(r)
    selected.sort(key=lambda r: (-percent(r), r.group, r.id))

    if len(selected) == 0:
        lines.append("За умовою відбору записів немає.")
        lines.append("Сума показників відібраних записів - 0.")
        lines.append("Підсумків за групами немає.")
        return lines

    nums = []
    total = 0
    for r in selected:
        nums.append("№" + str(r.id))
        total += percent(r)
    lines.append("Відібрані записи - " + ", ".join(nums) + ".")
    lines.append(f"Сума показників «{f['s']}» - {total}.")

    groups = {}
    for r in selected:
        p = percent(r)
        if r.group not in groups:
            groups[r.group] = [0, 0, p]
        groups[r.group][0] += 1
        groups[r.group][1] += p
        groups[r.group][2] = max(groups[r.group][2], p)
    for code in sorted(groups):
        count, s, mx = groups[code]
        lines.append(f"Група {group_name(code, dictionary)}. Записів - {count}. Сума показників - {s}. Найбільший показник - {mx}.")
    return lines


def check_metadata(original, wrapped) -> bool:
    return (getattr(wrapped, "__wrapped__", None) is original
            and original.__name__ == wrapped.__name__
            and original.__doc__ == wrapped.__doc__
            and original.__annotations__ == wrapped.__annotations__
            and inspect.signature(original) == inspect.signature(wrapped))


def check_call(original, wrapped, before: Registry, after: Registry, args: tuple, observed: tuple) -> bool:
    if not check_metadata(original, wrapped):
        return False
    copy = Registry(before.snapshot())
    try:
        expected = (True, original(copy, *args))
    except Exception as e:
        expected = (False, (type(e), str(e)))
    same = sorted(copy.records, key=lambda r: r.id) == sorted(after.records, key=lambda r: r.id)
    return expected == observed and same


def main() -> None:
    ops_file = input().strip()
    group = input().strip()
    threshold = int(input())
    search_id = int(input())
    journal.clear()

    try:
        registry = load_registry(DATABASE)
    except FileNotFoundError:
        print("Помилка. Файл бази відсутній.")
        return
    except json.JSONDecodeError:
        print("Помилка. Файл бази містить некоректний JSON.")
        return
    except ValueError:
        print("Помилка. База містить недопустиму структуру або записи.")
        return

    with open(ops_file, encoding="utf-8") as f:
        commands = f.read().splitlines()

    calls = 0
    good = 0
    all_ok = True
    for i in range(len(commands)):
        before = Registry(registry.snapshot())
        try:
            observed = (True, apply_command(registry, commands[i]))
            code = "OK"
        except ValueError as e:
            observed = (False, (type(e), str(e)))
            code = str(e)
        calls += 1
        print(f"Команда {i + 1} - {MESSAGES[code]}")

        label, ok, elapsed = journal[-1]
        if label == "change" and ok == observed[0] and elapsed >= 0:
            good += 1
        if not check_call(original_apply_command, apply_command, before, registry, (commands[i],), observed):
            all_ok = False

    lines = analyze(registry, group, threshold, search_id, DICT)
    save_registry(registry, DATABASE)

    print(f"У реєстрі записів - {len(registry.records)}.")
    for line in lines:
        print(line)

    text = f"Перевірка декоратора. Викликів - {calls}. Коректних записів журналу - {good}. "
    if calls > 0:
        if all_ok:
            text += "Метадані й поведінку збережено."
        else:
            text += "Метадані або поведінка змінилися."
    else:
        if check_metadata(original_apply_command, apply_command):
            text += "Метадані збережено."
        else:
            text += "Метадані змінилися."
    print(text)


if __name__ == "__main__":
    main()
