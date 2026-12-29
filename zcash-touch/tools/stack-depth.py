#!/usr/bin/env python3
"""Worst-case stack use of functions in a device ELF, from the call graph.

  zcash-touch/tools/stack-depth.py build/device/firmware.elf zcash_verify_action zcash_sign

Calls through pointers are not followed, and recursion is counted once.
"""
import re
import subprocess
import sys

LLVM = "/opt/homebrew/opt/llvm/bin/"
elf, *names = sys.argv[1:]


def run(tool: str, *args: str) -> list[str]:
    return subprocess.check_output([LLVM + tool, *args, elf], text=True).splitlines()


def count_registers(text: str) -> int:
    count = 0
    for item in text.split(","):
        first, _, last = item.strip().partition("-")
        count += int(last.strip()[1:]) - int(first[1:]) + 1 if last else 1
    return count


disassembly = run("llvm-objdump", "-d", "--no-show-raw-insn")
calls: dict[str, set[str]] = {}
frames: dict[str, int] = {}
current = ""
for line in disassembly:
    if m := re.match(r"[0-9a-f]+ <(.+)>:$", line):
        current = m[1]
        calls.setdefault(current, set())
        frames.setdefault(current, 0)
    elif m := re.search(r"\t(?:bl|b|b\.w|blx|bl\.w)\t0x[0-9a-f]+ <([^>+]+)>", line):
        if m[1] != current:
            calls[current].add(m[1])
    elif m := re.search(r"\tpush(?:\.w)?\t\{(.*)\}", line):
        frames[current] += 4 * count_registers(m[1])
    elif m := re.search(r"\tsub(?:\.w|w)?\tsp,(?: sp,)? #(0x[0-9a-f]+|\d+)", line):
        frames[current] += int(m[1], 0)
    elif m := re.search(r"\tvpush\t\{(.*)\}", line):
        frames[current] += 8 * count_registers(m[1])

memo: dict[str, tuple[int, list[str]]] = {}


def depth(name: str, active: frozenset) -> tuple[int, list[str]]:
    if name in memo:
        return memo[name]
    if name in active:
        return 0, []
    best = max(
        (depth(c, active | {name}) for c in calls.get(name, ())),
        default=(0, []),
        key=lambda x: x[0],
    )
    memo[name] = frames.get(name, 0) + best[0], [name, *best[1]]
    return memo[name]


sys.setrecursionlimit(10000)
for wanted in names:
    for name in [n for n in calls if wanted in n]:
        total, chain = depth(name, frozenset())
        print(f"{total:6} bytes  {name}")
        for f in chain:
            print(f"        {frames.get(f, 0):6}  {f[:130]}")
