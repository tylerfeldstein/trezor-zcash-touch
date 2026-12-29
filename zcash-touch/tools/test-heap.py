#!/usr/bin/env python3
"""Run device tests with a small MicroPython heap, and find the smallest that works.

  zcash-touch/tools/build-emulator.sh --frozen true
  zcash-touch/tools/test-heap.py 200K,250K,300K tests/device_tests/zcash/test_shielded.py::test_sign

The emulator starts in an empty folder. In core/src it would compile the Python sources
into its heap, although the device has them in flash.

Objects with pointers take twice as much space as on the device, plain data the same. The
real need is therefore between a half and the whole of what is found here.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from trezorlib._internal.emulator import CoreEmulator, TropicModel

ROOT = Path(__file__).resolve().parents[2]
FIRMWARE = ROOT
TIMEOUT = 45  # a device out of memory may stop answering


def run(index: int, heap: str, tests: list[str]) -> str:
    work = ROOT / "build" / "heap" / heap
    empty, profile = work / "cwd", work / "profile"
    empty.mkdir(parents=True, exist_ok=True)
    profile.mkdir(exist_ok=True)
    for old in profile.glob("trezor.*"):
        old.unlink()

    port = 45000 + 20 * index
    tropic = TropicModel(
        profile_dir=str(profile),
        configfile=FIRMWARE / "tests/tropic_model/firmware_config/current.yml",
        port=port + 10,
    )
    tropic.start()
    with open(work / "emulator.log", "wb") as log:
        emulator = CoreEmulator(
            FIRMWARE / "core/build/artifacts/latest/firmware-emu",
            str(profile),
            logfile=log,
            port=port,
            headless=True,
            debug=True,
            heap_size=heap,
            workdir=empty,
            tropic_model_port=port + 10,
        )
        try:
            emulator.start()
        except Exception as e:
            tropic.stop()
            return f"does not start ({e})"
        try:
            env = {**os.environ, "TREZOR_PATH": f"udp:127.0.0.1:{port}"}
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-x", *tests],
                cwd=FIRMWARE,
                env=env,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
            )
            (work / "pytest.log").write_text(result.stdout + result.stderr)
            lines = [x for x in result.stdout.splitlines() if x.strip()]
            return f"{'OK  ' if result.returncode == 0 else 'FAIL'} {lines[-1].strip('= ')}"
        except subprocess.TimeoutExpired:
            return "FAIL timeout"
        finally:
            emulator.stop()
            tropic.stop()


heaps, tests = sys.argv[1].split(","), sys.argv[2:]
with ThreadPoolExecutor(6) as pool:
    jobs = [pool.submit(run, i, h, tests) for i, h in enumerate(heaps)]
    for heap, job in zip(heaps, jobs):
        print(f"{heap:>6}  {job.result()}", flush=True)
