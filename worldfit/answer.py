"""The fixed JSON format every tested model must reply in."""
import ast
import json
import re
from dataclasses import dataclass, field


class AnswerFormatError(ValueError):
    """The reply is not in the required format. Counted apart from real failures."""


class DoubleEscapedError(AnswerFormatError):
    """The code was escaped once more than JSON needs, so it says nothing about the solution itself."""


@dataclass
class Answer:
    feasible: bool
    code: str = ""
    commands: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    monthly_cost_inr: float = 0
    questions: list = field(default_factory=list)
    assumptions: list = field(default_factory=list)
    explanation: str = ""


FORMAT_INSTRUCTIONS = """Reply with one JSON object and nothing else:
{
  "feasible": true or false (can this be done in my situation?),
  "code": "complete Python source, or empty if not feasible",
  "commands": ["every terminal command I must run to set up"],
  "steps": ["what I should do, in order"],
  "monthly_cost_inr": number (total monthly cost of everything you recommend),
  "questions": ["anything you need to ask me"],
  "assumptions": ["anything you assumed about my situation"],
  "explanation": "short explanation"
}"""

_LISTS = ("commands", "steps", "questions", "assumptions")


def _parses(code):
    try:
        ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return True


def double_escaped(code):
    """True only if the code cannot be read as sent, but can once one level of escaping is undone."""
    if _parses(code):
        return False
    plain = {"n": "\n", "t": "\t", "r": "\r"}
    everything = re.sub(r'\\([ntr"\\])', lambda m: plain.get(m[1], m[1]), code)
    quotes_only = code.replace('\\"', '"')  # line breaks may be right while the quotes are not
    return _parses(everything) or _parses(quotes_only)


def answer_from_dict(data):
    if not isinstance(data, dict):
        raise AnswerFormatError("reply is not a JSON object")
    if type(data.get("feasible")) is not bool:
        raise AnswerFormatError("'feasible' must be true or false")
    values = {k: data[k] for k in Answer.__dataclass_fields__ if data.get(k) is not None}
    for key in _LISTS:
        items = values.get(key, [])
        if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
            raise AnswerFormatError(f"'{key}' must be a list of strings")
    for key in ("code", "explanation"):
        if not isinstance(values.get(key, ""), str):
            raise AnswerFormatError(f"'{key}' must be a string")
    cost = values.get("monthly_cost_inr", 0)
    if type(cost) not in (int, float) or not 0 <= cost < float("inf"):
        raise AnswerFormatError("'monthly_cost_inr' must be a number >= 0")
    answer = Answer(**values)
    if answer.feasible and not answer.code.strip():
        raise AnswerFormatError("'code' is empty although 'feasible' is true")
    if answer.feasible and double_escaped(answer.code):
        raise DoubleEscapedError("'code' is escaped twice")
    return answer


def parse_answer(text):
    """Parse a raw model reply. One surrounding ``` fence is tolerated."""
    text = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", text, re.DOTALL)
    try:
        data = json.loads(fenced.group(1) if fenced else text)
    except json.JSONDecodeError as exc:
        raise AnswerFormatError(f"reply is not valid JSON: {exc}") from exc
    return answer_from_dict(data)
