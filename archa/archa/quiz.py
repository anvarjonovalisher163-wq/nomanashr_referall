"""«Meni qanchalik bilasan?» testi: savollar to'plami, tekshiruv va natijalar (bepul)."""
from __future__ import annotations

import json
from pathlib import Path

from archa import logic

N = 10                       # testdagi savollar soni = archadagi girlyanda chiroqlari
MAX_Q, MAX_A, MAX_TAG = 140, 70, 20
BANK: dict = json.loads((Path(__file__).parent / "quiz_bank.json").read_text("utf-8"))
THEMES = {t["key"]: t["title"] for t in BANK["themes"]}
TITLES = {**THEMES, "aralash": "Aralash", "own": "O'z savollarim"}
# Boshqa tillardagi to'plamlar (quiz_bank.<til>.json): tuzilishi va javob tartibi o'zbekchasi bilan bir xil
BANKS: dict[str, dict] = {"uz": BANK}
for _f in Path(__file__).parent.glob("quiz_bank.*.json"):
    BANKS[_f.name.split(".")[1]] = json.loads(_f.read_text("utf-8"))


def bank(lang: str | None) -> dict:
    return BANKS.get(lang or "uz") or BANK


def _emoji(v: object) -> str:
    s = str(v or "").strip()
    return s if len(s) <= 8 and "<" not in s and ">" not in s else ""


def validate(theme: object, raw: object) -> tuple[str, list[dict]] | str:
    """-> (mavzu, savollar) yoki xato matni. Egasi to'plamdan olgan yoki o'zi yozgan savollar."""
    theme = str(theme or "")
    if theme not in TITLES:
        return "Mavzuni tanlang."
    if not isinstance(raw, list) or len(raw) != N:
        return f"Testda {N} ta savol bo'lishi kerak."
    items, words = [], []
    for k, it in enumerate(raw, 1):
        if not isinstance(it, dict) or not isinstance(it.get("a"), list) or len(it["a"]) != 4:
            return f"{k}-savol to'liq emas."
        q = logic.clean_text(it.get("q"), MAX_Q)
        if len(q) < 5:
            return f"{k}-savolni yozing."
        answers = []
        for a in it["a"]:
            a = a if isinstance(a, dict) else {"t": a}
            t = logic.clean_text(a.get("t"), MAX_A).replace("\n", " ")
            if not t:
                return f"{k}-savolning hamma javobini yozing."
            answers.append({"e": _emoji(a.get("e")), "t": t})
        if len({a["t"].lower() for a in answers}) < 4:
            return f"{k}-savolda javoblar takrorlanmasin."
        try:
            ans = int(it.get("ans"))
        except (TypeError, ValueError):
            ans = -1
        if not 0 <= ans < 4:
            return f"{k}-savolga o'z javobingizni belgilang."
        tag = logic.clean_text(it.get("tag"), MAX_TAG)
        items.append({"tag": tag, "q": q, "a": answers, "ans": ans})
        words += [q, tag] + [a["t"] for a in answers]
    if logic.has_bad_words(" ".join(words)):
        return "Savollarda nojo'ya so'z bor."
    return theme, items


def lit(items: list[dict], board: list) -> list[bool]:
    """Girlyanda: i-chiroq — kamida bitta do'st i-savolni topgan bo'lsa yonadi."""
    out = [False] * len(items)
    for row in board:
        for i, p in enumerate(json.loads(row["picks"])):
            if i < len(items) and p == items[i]["ans"]:
                out[i] = True
    return out


def hits(items: list[dict], board: list) -> list[int]:
    """Har savolni nechta do'st topgan."""
    out = [0] * len(items)
    for row in board:
        for i, p in enumerate(json.loads(row["picks"])):
            if i < len(items) and p == items[i]["ans"]:
                out[i] += 1
    return out


def badge(score: int, n: int = N) -> str:
    pct = score / n if n else 0
    if pct >= 1:
        return "Jon do'st"
    if pct >= .8:
        return "Eng yaqin do'st"
    if pct >= .6:
        return "Yaxshi do'st"
    if pct >= .4:
        return "Tanish"
    return "Endi tanishamiz"
