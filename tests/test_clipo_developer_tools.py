import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ClipoDeveloperToolsTests(unittest.TestCase):
    def test_cli_and_mcp_syntax(self):
        for path in ("scripts/clipo_cli.py", "scripts/clipo_mcp.py"):
            result = subprocess.run([sys.executable, "-m", "py_compile", path], cwd=ROOT,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_help_exposes_local_render_export_and_cloud_submit(self):
        result = subprocess.run([sys.executable, "scripts/clipo_cli.py", "--help"], cwd=ROOT,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in ("render-longform", "package", "submit-longform", "plan-series", "attach-series-script", "approve-series-episode", "run-series-worker", "queue-series-render", "claim-series-render", "complete-series-render", "fail-series-render", "review-series-render", "release-prepare", "release-approve", "release-upload-private"):
            self.assertIn(command, result.stdout)

    def test_mcp_initialize_and_tool_discovery(self):
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"},
        ]
        result = subprocess.run([sys.executable, "scripts/clipo_mcp.py"], cwd=ROOT,
                                input="\n".join(json.dumps(x) for x in messages) + "\n",
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        responses = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        self.assertEqual([x["id"] for x in responses], [1, 2, 3])
        self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "clipo")
        names = {x["name"] for x in responses[1]["result"]["tools"]}
        self.assertEqual(names, {"clipo_render_longform", "clipo_package_video", "clipo_submit_longform", "clipo_plan_series", "clipo_attach_series_script", "clipo_run_series_worker", "clipo_approve_series_episode", "clipo_queue_series_render", "clipo_claim_series_render", "clipo_complete_series_render", "clipo_fail_series_render", "clipo_review_series_render"})

    def test_mcp_unknown_method_returns_json_rpc_error(self):
        message = {"jsonrpc": "2.0", "id": 9, "method": "unknown/method"}
        result = subprocess.run([sys.executable, "scripts/clipo_mcp.py"], cwd=ROOT,
                                input=json.dumps(message) + "\n", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        response = json.loads(result.stdout.strip())
        self.assertEqual(response["id"], 9)
        self.assertIn("error", response)


if __name__ == "__main__":
    unittest.main()
