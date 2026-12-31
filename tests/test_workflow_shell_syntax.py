"""Regression tests for shell syntax embedded in production GitHub Actions workflows."""
import re
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = (
    ROOT / ".github/workflows/wealth-factory-cloud.yml",
    ROOT / ".github/workflows/wealth-factory-market-cloud.yml",
    ROOT / ".github/workflows/wealth-factory-savings-cloud.yml",
)


@unittest.skipUnless(shutil.which("bash"), "bash is required to validate GitHub Actions shell blocks")
class ProductionWorkflowShellTests(unittest.TestCase):
    def test_every_block_run_script_parses_as_bash(self):
        for workflow in WORKFLOWS:
            source = workflow.read_text(encoding="utf-8")
            blocks = re.findall(
                r"(?m)^        run: \|\n((?:^          .*\n|^\n)*)",
                source,
            )
            self.assertTrue(blocks, f"No block run scripts found in {workflow.name}")
            for index, block in enumerate(blocks, start=1):
                script = textwrap.dedent(block)
                result = subprocess.run(
                    ["bash", "-n"],
                    input=script,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(
                    result.returncode,
                    0,
                    f"{workflow.name} run block {index} has invalid shell syntax:\n{result.stderr}",
                )


if __name__ == "__main__":
    unittest.main()
