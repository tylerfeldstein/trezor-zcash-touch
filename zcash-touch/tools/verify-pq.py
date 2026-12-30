"""Check post-quantum signatures from the device with the independent Python verifier.

Run by check-zcash.sh. Arguments: verify.py of the reference project, public key as hex,
folder with the transactions and signatures.
"""

import importlib.util
import json
import sys
from pathlib import Path

verifier, public_key, folder = sys.argv[1:]
spec = importlib.util.spec_from_file_location("verifier", verifier)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
key = bytes.fromhex(public_key)

count = 0
for path in sorted(Path(folder).glob("*.signatures.json")):
    tx = json.loads((path.parent / path.name.replace(".signatures", "")).read_text())
    for item in json.loads(path.read_text()):
        if item["type"] != "PQ_INPUT":
            continue
        signature = bytes.fromhex(item["signature"])
        digest = bytes.fromhex(tx["sighashes"]["PQ_INPUT"][item["index"]])
        if not module.verify(key, digest, signature, b"ZcashT"):
            sys.exit(f"FAIL  {path.stem}: invalid post-quantum signature")
        if module.verify(key, digest[::-1], signature, b"ZcashT"):
            sys.exit("FAIL  the verifier accepts everything")
        count += 1
if not count:
    sys.exit("FAIL  no post-quantum signatures")
print(f"OK    {count} post-quantum signatures, independent verifier")
