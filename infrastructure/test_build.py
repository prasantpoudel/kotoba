import json
import subprocess
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import build


class BuildInputsTest(unittest.TestCase):
    def test_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.check_changes(Path(tmp))

    def check_changes(self, root):
        config = {"name": "test", "services": {s: {"build": {}} for s in build.INPUTS}}
        labels = {}
        calls = []

        def docker(command, **kwargs):
            if command[1:3] == ["image", "inspect"]:
                key = labels.get(command[-1])
                return subprocess.CompletedProcess(command, int(key is None), key)
            self.assertEqual(command[:3], ["docker", "compose", "build"])
            calls.append(command[3:])
            for service in command[3:]:
                labels["test-" + service] = kwargs["env"][
                    f"KOTOBA_{service.upper()}_INPUTS"
                ]

        def deploy(expected, *args):
            calls.clear()
            with patch("sys.argv", ["build.py", *args]):
                build.main()
            self.assertEqual(calls, [expected] if expected else [])

        with (
            patch("subprocess.check_output", return_value=json.dumps(config)),
            patch("subprocess.run", side_effect=docker),
            chdir(root),
        ):
            deploy(list(build.INPUTS))
            deploy([])
            for name, expected in [
                ("frontend/src/app/page.tsx", ["frontend"]),
                ("backend/migrations/version.py", ["backend"]),
                ("backend/src/backup.py", ["backup"]),
                ("backend/src/backup_settings.py", ["backend"]),
                ("frontend/learning.spec.ts", []),
                ("README.md", []),
            ]:
                path = Path(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("example")
                deploy(expected)
            Path("frontend/src/app/page.tsx").unlink()
            deploy([], "--backup")
            deploy(["frontend"])
            del labels["test-backup"]
            deploy(["backup"])
