"""“Qanday yoziladi” darslari: email va esse qoidalari, qolipi, iboralari, namunasi va mashqi. Qoidasi core/writing_guide.py da, ko‘rinishi js/writing.js da."""
from __future__ import annotations

from core import content, writing_guide
from core.exercises import PASS_SCORE
from core.writing_guide import FRAME, PHRASES, PRACTICE, RULES, SAMPLE, WRITE, Guide
from mobile import views
from mobile.state import State, api
from mobile.state import level as now_level


def guide_of(kind: str, level: str, number: int) -> Guide:
    found = writing_guide.guide(level or now_level(), kind, number)
    if found is None:
        raise ValueError("Bu yozish darsi topilmadi.")
    return found


def guide_steps(one: Guide) -> dict:
    """Bosqichlar, bajarilganlari va navbatdagisi: sahifa ochilganda ham, bosqich tugaganda ham."""
    done = writing_guide.done(State.db, one)
    passed = {step for step in done if step != PRACTICE or done[step] >= PASS_SCORE}
    return {"steps": views.steps(one.steps, passed), "next": writing_guide.next_step(State.db, one), "finished": writing_guide.finished(State.db, one),
            "best": done.get(PRACTICE, 0), "written": done.get(WRITE, 0)}


@api
def guide_list(kind: str, level: str = "") -> dict:
    """Darajadagi darslar. levels: o‘tilgan va hozirgi darajalardan darsi borlari."""
    levels = [name for name in content.levels_up_to(now_level()) if writing_guide.guides(name, kind)]
    level = level if level in levels else levels[-1] if levels else now_level()
    following = writing_guide.suggestion(State.db, level, kind)
    return {"level": level, "levels": levels, "next": following.number if following else 0, "guides": [
        {"number": one.number, "title": one.title, "title_de": one.title_de, "finished": writing_guide.finished(State.db, one),
         "done": len([step for step in guide_steps(one)["steps"] if step["done"]]), "total": len(one.steps)} for one in writing_guide.guides(level, kind)]}


@api
def guide(kind: str, number: int, level: str = "") -> dict:
    one = guide_of(kind, level, number)
    following = writing_guide.guide(one.level, kind, number + 1)
    return {"kind": kind, "level": one.level, "number": number, "title": one.title, "title_de": one.title_de, "goals": list(one.goals), "pass_score": PASS_SCORE,
            "blocks": {step: [views.block(row) for row in one.blocks(step)] for step in (RULES, FRAME, PHRASES, SAMPLE)},
            "sample": "\n".join(line.de for line in one.sample), "following": following and {"number": following.number, "title": following.title},
            "has_key": State.client.has_any_key(), **guide_steps(one)}


@api
def guide_finish(kind: str, number: int, step: str, level: str = "") -> dict:
    """O‘qiladigan bosqichlar. Mashq bali exercise_finish da, yozma ish bali writing_grade da saqlanadi."""
    if step not in (RULES, FRAME, PHRASES, SAMPLE):
        raise ValueError("Bu bosqich natija bilan yakunlanadi.")
    one = guide_of(kind, level, number)
    writing_guide.save(State.db, one, step)
    return guide_steps(one)


def sheet(task: dict, kind: str) -> dict | None:
    """Yozayotganda yonda turadigan qolip va iboralar, topshiriqning uslubiga mos darsdan."""
    one = writing_guide.for_task(task, kind)
    return one and {"title": one.title, "outline": one.outline, "frame": [views.block(row) for row in one.blocks(FRAME)],
                    "phrases": [views.block(row) for row in one.blocks(PHRASES)]}
