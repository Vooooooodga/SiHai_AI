"""Verify a single historical Mac queue transaction, independently of its producer.

Only the settlement interval has a durable queue item ID. A similar-looking
proposal, a serialized header, or a later ship event cannot attribute it.
"""
import argparse
import json
from pathlib import Path
import re


def check(condition, what):
    if not condition:
        raise ValueError(what)


def numbers(text):
    check(len(text) <= 16384 and re.fullmatch(r"[\[\]0-9, ()-]+", text), "bad resource list")
    values = json.loads(text.replace("(", "[").replace(")", "]"))
    check(isinstance(values, list), "expected a list")
    return values


def read(path):
    rows = []
    with path.open(encoding="utf-8", errors="replace") as trace:
        for line in trace:
            if line.startswith("SIHAI "):
                check(line.endswith("\n") and len(rows) < 128, "incomplete or multiple traces")
                rows.append(line[6:].rstrip())
    check(sum(s.startswith("QUEUE_BEFORE ") for s in rows) == 1, "expected one queue transaction")
    start = next(i for i, s in enumerate(rows) if s.startswith("QUEUE_BEFORE "))
    interval = iter(rows[start:])

    def take(pattern):
        match = re.fullmatch(pattern, next(interval, ""), re.ASCII)
        check(match, "missing or misordered " + pattern.split()[0])
        return match.groups()

    before, payer, queue = take(r"QUEUE_BEFORE (.+) country (\d+) queue (\d+)")
    item, = take(r"INSERTED (\d+) same payload in new item")
    ident, owner, count, quote = take(r"ORDER_COST (\d+) payer (\d+) lines (\d+) nonzero (.+)")
    checked, = take(r"DEBIT_INPUT checked (\d+)")
    diff, = take(r"DEBIT_CALC resource differences (.+) matches order cost True")
    after, returned, inserted, charged = take(r"QUEUE_AFTER (.+) returned (\d+) item (\d+) payer (\d+)")
    seen, yard, source = take(r"INSERTION_CONFIRMED (\d+) queue (\d+) type ordinary payer (\d+)")
    balances, = take(r"ACTUAL resource index/cost/before/after (.+)")
    debited, account = take(r"ORDER_DEBIT_OBSERVED True item (\d+) payer (\d+) requested debit, computed change, stored change")
    take(r"DETACH True None")
    check(next(interval, None) is None, "extra record after settlement")
    check(item == ident == returned == inserted == seen == debited and
          payer == owner == charged == source == account and queue == yard and
          all(0 <= int(k) < 0xffffffff for k in (item, payer, queue)), "identity mismatch")
    old, new = numbers(before), numbers(after)
    check(all(type(k) is int and 0 <= k < 0xffffffff for k in old) and
          int(item) not in old and new == old + [int(item)], "not a unique append")
    prices, actual = numbers(quote), numbers(balances)
    check(count == checked and 0 < int(count) <= 256 and prices and
          prices == numbers(diff) and len(prices) == len(actual), "incomplete price comparison")
    indices = set()
    for pair, row in zip(prices, actual):
        check(isinstance(row, list) and len(row) == 4 and all(type(n) is int for n in row)
              and row[:2] == pair, "resource mismatch")
        index, cost, initial, final = row
        check(0 <= index < int(count) and index not in indices and cost > 0 and
              initial - final == cost and final >= 0, "missing or inconsistent debit")
        indices.add(index)
    return dict(item=int(item), payer=int(payer), queue=int(queue), inserted=True,
                price_rows=int(count), debit_raw=prices, charged=True,
                proposal_link=None, sihai_attribution=None, delivery=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    try:
        print(json.dumps(read(parser.parse_args().trace), sort_keys=True))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
