"""The architect exam marks by the option's text, not by the letter it had in the file."""
import importlib.util
import sys
from pathlib import Path

PATH = Path(__file__).parent.parent / "evals" / "architect" / "exam.py"
spec = importlib.util.spec_from_file_location("architect_exam", PATH)
exam = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = exam           # pydantic looks its classes up here
spec.loader.exec_module(exam)


def question(n):
    return {"id": f"P{n}", "domain": 1 + n % 2, "statement": "1.1", "scenario": "s",
            "question": "q", "options": {k: f"text {k}" for k in "ABCD"}, "answer": "A"}


def test_right_wrong_and_missing_answers_are_marked_after_the_shuffle():
    questions = [question(n) for n in range(40)]
    moved = {q["id"]: exam.shuffled(q, 1) for q in questions}
    assert {letter for _, letter in moved.values()} == set("ABCD")
    assert all(options[letter] == "text A" for options, letter in moved.values())

    given = {k: letter for k, (_, letter) in moved.items()}
    assert exam.score(questions, given, 1)["right"] == 40
    given["P0"] = next(x for x in "ABCD" if x != moved["P0"][1])
    del given["P1"]
    marked = exam.score(questions, given, 1)
    assert (marked["right"], marked["unanswered"]) == (38, 1)
    assert marked["domains"] == {1: (19, 20), 2: (19, 20)}
    assert [m["id"] for m in marked["misses"]] == ["P0", "P1"]


def test_a_reply_that_is_not_the_asked_json_gives_no_answers():
    assert exam.read_answers('Here: {"answers": [{"id": "P1", "answer": "b"}]}') == {"P1": "B"}
    assert exam.read_answers("I think B") == {} == exam.read_answers('{"answers": "B"}')


def test_the_range_is_the_one_quoted_for_297_of_300():
    low, high = exam.interval(297, 300)
    assert round(low, 3) == 0.971 and round(high, 4) == 0.9966
