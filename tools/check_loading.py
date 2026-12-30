"""Check source patterns near past menu-load errors. Does not model the engine."""
import argparse
import re
from functools import lru_cache
from pathlib import Path

# Match comments without treating a '#' in a quoted string as a comment.
TEXT = re.compile(r'"(?:[^"\\]|\\.)*"|#[^\n]*')
HEADER = re.compile(r'(?m)^[ \t]*([a-zA-Z_]\w*)\s*=\s*\{')
LOG_SCOPE = re.compile(r'\blog\s*=\s*"[^"\n]*(?<!\\\\)\[\w+\.\w+\]')
# Project margin for vanilla/external triggers that this check cannot count.
MAX_DEPTH = 8
PARAM = re.compile(r'\$(\w+)(\|[^$\n]*)?\$')
TEMPLATE = re.compile(PARAM.pattern + r'|\[\[(!?)(\w+)\]|[\[\]]')
ARGUMENT = re.compile(
    r'(\w+)\s*=\s*'
    r'(?:@\\?\[[^\[\]{}\n=]+\]|(?!@\\?\[)[^\s{}=]+)(?=\s|$)')


def call_signature(body):
    """Preserve exact spelling. Only defaulted and guarded uses may be omitted."""
    required, optional, guards = set(), set(), []
    for m in TEMPLATE.finditer(body):
        if m[1]:
            if m[2] or m[1] in guards:  # $NAME|default$ or [[NAME] ... $NAME$ ...]
                optional.add(m[1])
            else:
                required.add(m[1])
        elif m[4]:
            # [[!name] ...] declares an optional switch too, but its body
            # is expanded in the absence of name, not protected by name.
            optional.add(m[4])
            guards.append(None if m[3] else m[4])
        elif m[0] == '[':
            guards.append(None)
        elif guards:
            guards.pop()
    return required, optional - required


def definitions(folder):
    result = {}
    for path in sorted(folder.glob("*.txt")):
        text = path.read_text(encoding="utf-8-sig")
        code = TEXT.sub(lambda m: ' ' * len(m[0]), text)
        # Observer inserts can begin at column one inside another effect.
        # Indentation is not scope. Quotes and comments are already masked.
        headers = []
        depth = last = 0
        for match in HEADER.finditer(code):
            depth += code.count('{', last, match.start()) - code.count('}', last, match.start())
            if depth == 0:
                headers.append(match)
            last = match.start()
        if depth + code.count('{', last) - code.count('}', last):
            raise ValueError(f"Unbalanced definition braces in {path}")
        for i, match in enumerate(headers):
            start = match.end()
            end = headers[i+1].start() if i+1 < len(headers) else len(code)
            key = match[1]
            if key in result:
                raise ValueError(f"Duplicate definition {key} in {path}")
            body = text[start:end]
            body = TEXT.sub(lambda m: '' if m[0].startswith('#') else m[0], body)
            result[key] = (code[start:end], body)
    if not result:
        raise ValueError(f"No definitions in {folder}")
    return result


def check_calls(root, definitions):
    """Check literal argument names, including calls nested in budget conditions."""
    signature = {key: call_signature(body) for key, (_, body) in definitions.items()}
    token = re.compile(r'(?:(\b[\w.@$]+)\s*=\s*)?(\{|\})')
    sites = 0
    for path in sorted(root.rglob("*.txt")):
        # Preserve quoted values as one opaque literal, and preserve line numbers.
        code = TEXT.sub(lambda m: re.sub(r'[^\n]', ' ' if m[0][0] == '#' else '~', m[0]),
                        path.read_text(encoding="utf-8-sig"))
        stack = []
        for match in token.finditer(code):
            if match[2] == '{':
                stack.append((match[1], match.end()))
                continue
            if not stack:
                raise ValueError(f"Unexpected closing brace in {path}")
            key, start = stack.pop()
            if not stack or key not in signature:
                continue
            body = code[start:match.start()]
            required, optional = signature[key]
            keys = ARGUMENT.findall(body)
            residual = ARGUMENT.sub('', body).strip()
            sites += 1
            if (len(set(keys)) != len(keys) or not required <= set(keys) <= required | optional
                    or residual):
                line = 1 + code.count('\n', 0, start)
                detail = f", malformed {residual[:100]!r}" if residual else ""
                raise ValueError(f"{path}:{line} {key} expects {sorted(required)}, "
                                 f"optional {sorted(optional)}, got {keys}{detail}")
        if stack:
            raise ValueError(f"Unclosed brace in {path}")
        for call in re.finditer(r'\b(\w+)\s*=\s*(?:yes|no)\b', code):
            key = call[1]
            if key in signature:
                required, _ = signature[key]
                if required:
                    line = 1 + code.count('\n', 0, call.start())
                    raise ValueError(f"{path}:{line} Missing arguments {sorted(required)} for {key}")
                sites += 1
    print(f"{sites} calls to local triggers and effects checked")


def check(root):
    triggers = definitions(root / "common/scripted_triggers")
    effects = definitions(root / "common/scripted_effects")
    if triggers.keys() & effects.keys():
        raise ValueError("Trigger and effect share a name")
    check_calls(root, {**triggers, **effects})
    risks = [name for name, (_, body) in effects.items()
             if LOG_SCOPE.search(body)]
    # Project precaution following 0.28.0. Parameter expansion inside
    # a numeric block coincided with an "Invalid scripted effect: 75"
    # report. This is not a claim about which syntax vanilla permits.
    mixed = [name for name, (code, body) in effects.items()
             if PARAM.search(body) and re.search(r'\brandom_list\s*=\s*\{', code)]
    calls = {name: sorted(set(re.findall(r'\b(\w+)\s*=\s*(?:yes\b|no\b|\{)', code))
                          & triggers.keys()) for name, (code, _) in triggers.items()}
    visiting = set()

    @lru_cache(None)
    def longest(key):
        if key in visiting:
            raise ValueError(f"Recursive trigger at {key}")
        visiting.add(key)
        tail = max((longest(x) for x in calls[key]), key=len, default=())
        visiting.remove(key)
        return (key,) + tail

    chain = max(map(longest, calls), key=len)
    print(f"{len(effects)} effects, {len(triggers)} triggers")
    print("Effects with unescaped scope text in logs:", len(risks), *risks)
    print("Parameterized effects containing random_list (precaution):", len(mixed), *mixed)
    print("Longest local trigger chain:", len(chain), " -> ".join(chain))
    for name in ("sh_world_program", "sh_office28_market"):
        if name in calls:
            print(name, len(longest(name)))
    return 1 if risks or mixed or len(chain) > MAX_DEPTH else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[1] / "mod/sihai")
    raise SystemExit(check(parser.parse_args().root))
