"""Варіант 64. Контроль партій деталей"""
import functools
import inspect
import json
import time
from dataclasses import dataclass
from typing import Callable, TypeGuard

DATABASE = "lab10_database.json"
MAX_RECORDS = 200
GROUP_ORDER = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
GROUP_FIRST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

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


def is_int(x: object) -> TypeGuard[int]:
    return type(x) is int


def valid_id(x: object) -> bool:
    return is_int(x) and 1 <= x <= 9999


def valid_group(x: object) -> bool:
    if type(x) is not str or len(x) < 1 or len(x) > 8:
        return False
    if x[0] not in GROUP_FIRST:
        return False
    for c in x[1:]:
        if c not in GROUP_ORDER:
            return False
    return True


def valid_values(a: object, b: object) -> bool:
    if not is_int(a) or not is_int(b):
        return False
    return 0 <= a <= 10000 and 0 <= b <= 10000 and b <= a


def valid_record(r: object) -> bool:
    if not isinstance(r, Record):
        return False
    return valid_id(r.id) and valid_group(r.group) and valid_values(r.a, r.b)


def record_from_dict(d: object) -> Record:
    if type(d) is not dict or set(d.keys()) != {"id", "group", "a", "b"}:
        raise ValueError("ДАНІ")
    r = Record(d["id"], d["group"], d["a"], d["b"])
    if not valid_record(r):
        raise ValueError("ДАНІ")
    return r


def copy_record(r: Record) -> Record:
    return Record(r.id, r.group, r.a, r.b)


def score(r: Record) -> int:
    if r.a == 0:
        return 0
    return (r.a - r.b) * 100 // r.a


def group_key(code: str) -> list[int]:
    return [GROUP_ORDER.index(c) for c in code]


def group_title(code: str, dictionary: dict) -> str:
    if code in dictionary["groups"]:
        return f"{code} ({dictionary['groups'][code]})"
    return code


class Registry:
    def __init__(self, records: list[Record]):
        if type(records) is not list or len(records) > MAX_RECORDS:
            raise ValueError("ДАНІ")
        ids = set()
        for r in records:
            if not valid_record(r) or r.id in ids:
                raise ValueError("ДАНІ")
            ids.add(r.id)
        self.records = [copy_record(r) for r in records]

    def snapshot(self) -> list[Record]:
        return [copy_record(r) for r in self.records]


def reject_constant(name: str) -> None:
    raise json.JSONDecodeError("Invalid constant", name, 0)


def parse_json(text: str) -> object:
    return json.loads(text, parse_constant=reject_constant)


def load_registry(path: str) -> Registry:
    with open(path, "rb") as f:
        data = f.read()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise json.JSONDecodeError("Invalid UTF-8", "", 0)
    items = parse_json(text)
    if type(items) is not list:
        raise ValueError("ДАНІ")
    records = [record_from_dict(d) for d in items]
    return Registry(records)


def save_registry(registry: Registry, path: str) -> None:
    records = sort_records(registry.snapshot(), lambda r: r.id)
    data = [{"id": r.id, "group": r.group, "a": r.a, "b": r.b} for r in records]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def sort_records(records: list[Record], key: Callable) -> list[Record]:
    res = list(records)
    for i in range(1, len(res)):
        cur = res[i]
        j = i - 1
        while j >= 0 and key(res[j]) > key(cur):
            res[j + 1] = res[j]
            j = j - 1
        res[j + 1] = cur
    return res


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


def timed(label: str, log: list, clock: Callable[[], float] = time.perf_counter) -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = clock()
            try:
                result = func(*args, **kwargs)
            except BaseException:
                log.append((label, False, max(0, clock() - start)))
                raise
            log.append((label, True, max(0, clock() - start)))
            return result
        return wrapper
    return decorator


journal: list = []


def find_index(records: list[Record], q: int) -> int:
    for i in range(len(records)):
        if records[i].id == q:
            return i
    return -1


def apply_command(registry: Registry, raw: str) -> str:
    """Зміна реєстру."""
    if type(raw) is not str or len(raw) < 1 or len(raw) > 1000:
        raise ValueError("ДАНІ")
    try:
        cmd = parse_json(raw)
    except ValueError:
        raise ValueError("ДАНІ")
    if type(cmd) is not dict:
        raise ValueError("ДАНІ")
    op = cmd.get("op")
    keys = set(cmd.keys())
    records = registry.records

    if op == "ADD":
        if keys != {"op", "record"}:
            raise ValueError("ДАНІ")
        rec = record_from_dict(cmd["record"])
        if find_index(records, rec.id) != -1:
            raise ValueError("ДУБЛЬ")
        if len(records) >= MAX_RECORDS:
            raise ValueError("МЕЖІ")
        records.append(rec)
        return "OK"

    if op == "ADJUST":
        if keys != {"op", "id", "da", "db"} or not valid_id(cmd["id"]):
            raise ValueError("ДАНІ")
        da = cmd["da"]
        db = cmd["db"]
        if not is_int(da) or not is_int(db) or not -10000 <= da <= 10000 or not -10000 <= db <= 10000:
            raise ValueError("ДАНІ")
        i = find_index(records, cmd["id"])
        if i == -1:
            raise ValueError("НЕМАЄ")
        if not valid_values(records[i].a + da, records[i].b + db):
            raise ValueError("МЕЖІ")
        records[i].a = records[i].a + da
        records[i].b = records[i].b + db
        return "OK"

    if op == "MOVE":
        if keys != {"op", "id", "group"} or not valid_id(cmd["id"]) or not valid_group(cmd["group"]):
            raise ValueError("ДАНІ")
        i = find_index(records, cmd["id"])
        if i == -1:
            raise ValueError("НЕМАЄ")
        records[i].group = cmd["group"]
        return "OK"

    if op == "DELETE":
        if keys != {"op", "id"} or not valid_id(cmd["id"]):
            raise ValueError("ДАНІ")
        i = find_index(records, cmd["id"])
        if i == -1:
            raise ValueError("НЕМАЄ")
        records.pop(i)
        return "OK"

    raise ValueError("ДАНІ")


original_apply_command = apply_command
apply_command = timed("change", journal)(apply_command)


def analyze(registry: Registry, group: str, threshold: int, search_id: int, dictionary: dict) -> list[str]:
    """Аналіз реєстру."""
    records = registry.snapshot()
    by_id = sort_records(records, lambda r: r.id)
    found1 = linear_search(records, search_id)
    found2 = binary_search(by_id, search_id)
    if found1 != found2:
        raise RuntimeError("Результати пошуку не збігаються")

    f = dictionary["fields"]
    lines = []
    if found1 is None:
        lines.append("Запис із заданим ідентифікатором не знайдено.")
    else:
        lines.append(
            f"Знайдений запис. {f['id']} - {found1.id}. {f['group']} - {group_title(found1.group, dictionary)}. "
            f"{f['a']} - {found1.a}. {f['b']} - {found1.b}. {f['s']} - {score(found1)}."
        )

    selected = []
    for r in records:
        if (group == "*" or r.group == group) and score(r) >= threshold:
            selected.append(r)
    selected = sort_records(selected, lambda r: (-score(r), group_key(r.group), r.id))

    if len(selected) == 0:
        lines.append("За умовою відбору записів немає.")
        lines.append("Сума показників відібраних записів - 0.")
        lines.append("Підсумків за групами немає.")
        return lines

    lines.append("Відібрані записи - " + ", ".join("№" + str(r.id) for r in selected) + ".")
    total = 0
    for r in selected:
        total += score(r)
    lines.append(f"Сума показників «{f['s']}» - {total}.")

    groups = {}
    for r in selected:
        s = score(r)
        if r.group not in groups:
            groups[r.group] = [0, 0, s]
        groups[r.group][0] += 1
        groups[r.group][1] += s
        if s > groups[r.group][2]:
            groups[r.group][2] = s
    codes = sorted(groups.keys(), key=group_key)
    for code in codes:
        count, s_sum, s_max = groups[code]
        lines.append(
            f"Група {group_title(code, dictionary)}. Записів - {count}. "
            f"Сума показників - {s_sum}. Найбільший показник - {s_max}."
        )
    return lines


def check_metadata(original: Callable, wrapped: Callable) -> bool:
    try:
        return (
            getattr(wrapped, "__wrapped__", None) is original
            and original.__name__ == wrapped.__name__
            and original.__doc__ == wrapped.__doc__
            and original.__annotations__ == wrapped.__annotations__
            and inspect.signature(original) == inspect.signature(wrapped)
        )
    except (AttributeError, TypeError, ValueError):
        return False


def same_state(x: list[Record], y: list[Record]) -> bool:
    return sort_records(x, lambda r: r.id) == sort_records(y, lambda r: r.id)


def check_call(original: Callable, wrapped: Callable, before: Registry, after: Registry, args: tuple, observed: tuple) -> bool:
    if not check_metadata(original, wrapped):
        return False
    copy = Registry(before.snapshot())
    try:
        expected = (True, original(copy, *args))
    except Exception as e:
        expected = (False, (type(e), str(e)))
    return expected == observed and same_state(copy.snapshot(), after.snapshot())


def read_commands(path: str) -> list[str]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    if text == "":
        return []
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    res = []
    for line in lines:
        if line.endswith("\r"):
            line = line[:-1]
        res.append(line)
    return res


def valid_entry(entry: object, success: bool) -> bool:
    if type(entry) is not tuple or len(entry) != 3:
        return False
    label, ok, elapsed = entry
    if label != "change" or ok is not success:
        return False
    if type(elapsed) not in (int, float):
        return False
    return elapsed >= 0


def main() -> None:
    ops_path = input().strip()
    group = input().strip()
    threshold = int(input().strip())
    search_id = int(input().strip())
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

    commands = read_commands(ops_path)
    calls = 0
    results = []
    all_ok = True
    for i in range(len(commands)):
        raw = commands[i]
        before = Registry(registry.snapshot())
        try:
            observed = (True, apply_command(registry, raw))
            code = "OK"
        except ValueError as e:
            observed = (False, (type(e), str(e)))
            code = str(e)
        calls += 1
        results.append(observed[0])
        print(f"Команда {i + 1} - {MESSAGES[code]}")
        if not check_call(original_apply_command, apply_command, before, registry, (raw,), observed):
            all_ok = False

    lines = analyze(registry, group, threshold, search_id, DICT)
    save_registry(registry, DATABASE)

    print(f"У реєстрі записів - {len(registry.records)}.")
    for line in lines:
        print(line)

    entries = 0
    for k in range(min(len(journal), len(results))):
        if valid_entry(journal[k], results[k]):
            entries += 1
    text = f"Перевірка декоратора. Викликів - {calls}. Коректних записів журналу - {entries}. "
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
