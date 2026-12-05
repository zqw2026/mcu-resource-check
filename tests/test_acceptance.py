import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from mcucheck.checker import check_resources
from mcucheck.netlist import parse_netlist


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples" / "fixtures"


class AcceptanceTests(unittest.TestCase):
    def run_case(self, netlist_name, config_name, expected_exit):
        command = [
            sys.executable,
            "-m",
            "mcucheck",
            "check",
            "--netlist",
            str(FIXTURES / netlist_name),
            "--config",
            str(FIXTURES / config_name),
            "--format",
            "json",
        ]
        result = subprocess.run(
            command,
            cwd=ROOT,
            env={**os.environ, "PYTHONUTF8": "1"},
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_valid_connections_with_one_dma_request_pass(self):
        report = self.run_case("sample-good.net", "normal.json", 0)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["findings"], [])

    def test_changed_schematic_pin_is_reported_by_network(self):
        report = self.run_case("sample-wrong-pin.net", "normal.json", 1)

        self.assertEqual(report["status"], "issues")
        self.assertEqual(len(report["findings"]), 1)
        finding = report["findings"][0]
        self.assertEqual(finding["code"], "pin_mismatch")
        self.assertEqual(finding["actual_pins"], [29])
        self.assertEqual(finding["actual_gpios"], ["PA8"])
        self.assertEqual(finding["expected_pin"], 30)
        self.assertEqual(finding["expected_gpio"], "PA9")

    def test_two_concurrent_dma_requests_on_channel_3_are_reported(self):
        report = self.run_case("sample-good.net", "shared-dma.json", 1)

        self.assertEqual(report["status"], "issues")
        self.assertEqual(len(report["findings"]), 1)
        finding = report["findings"][0]
        self.assertEqual(finding["code"], "dma_conflict")
        self.assertEqual(finding["channel"], "DMA0_CH3")

    def test_missing_target_network_never_passes(self):
        config_text = (FIXTURES / "normal.json").read_text(encoding="utf-8")
        config = json.loads(config_text)
        nets = {"UART_TX": {"U1-30", "J1-1"}}

        report = check_resources(config, nets)

        self.assertEqual(report["status"], "incomplete")
        self.assertEqual([finding["code"] for finding in report["findings"]], ["net_missing"])

    def test_unclosed_netlist_block_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_netlist("(\n UART_TX\n U1-30\n J1-1\n")

    def test_separate_dma_groups_do_not_prove_mutual_exclusion(self):
        config = json.loads((FIXTURES / "shared-dma.json").read_text(encoding="utf-8"))
        config["signals"][1]["concurrent_group"] = "other_task"
        nets = parse_netlist((FIXTURES / "sample-good.net").read_text(encoding="utf-8"))

        report = check_resources(config, nets)

        self.assertEqual(report["status"], "incomplete")
        self.assertEqual([finding["code"] for finding in report["findings"]], ["dma_overlap_unknown"])


if __name__ == "__main__":
    unittest.main()
