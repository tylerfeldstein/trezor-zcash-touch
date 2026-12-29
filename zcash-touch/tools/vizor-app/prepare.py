"""Prepare a checkout of Vizor for the capture: python prepare.py <checkout>"""

import re
import sys
from pathlib import Path

app = Path(sys.argv[1])


def replace(name: str, *changes: "tuple[str, str]") -> None:
    path = app / name
    text = path.read_text()
    for pattern, new in changes:
        text, count = re.subn(pattern, lambda _: new, text, flags=re.DOTALL)
        assert count, f"{pattern!r} is not in {name}"
    path.write_text(text)


# Sign for this computer only, without the certificate of Vizor's developers.
replace(
    "macos/Runner.xcodeproj/project.pbxproj",
    ('= "Apple Development";', '= "-";'),
    ("DEVELOPMENT_TEAM = [A-Z0-9]+;", 'DEVELOPMENT_TEAM = "";'),
    ("CODE_SIGN_STYLE = Automatic;", "CODE_SIGN_STYLE = Manual;"),
)
replace(
    "macos/Runner/DebugProfile.entitlements",
    (
        r"\t<key>com.apple.application-identifier</key>.*?"
        r"(?=\t<key>com.apple.security.app-sandbox)",
        "",
    ),
)
support = "import 'support/speculos_review.dart';\n"
setup = "  setUpAll(initializeZcashWalletRuntime);\n"
replace(
    "integration_test/ledger_speculos_desktop_test.dart",
    (
        re.escape(support),
        "import 'dart:ui' as ui;\nimport 'package:flutter/rendering.dart';\n"
        f"{support}\npart 'capture.dart';\n",
    ),
    (
        re.escape(setup),
        f"{setup}\n  testWidgets('capture', _capture, "
        "timeout: const Timeout(Duration(minutes: 5)));\n",
    ),
)
