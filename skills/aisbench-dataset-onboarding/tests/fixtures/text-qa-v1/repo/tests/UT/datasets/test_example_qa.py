import tempfile
import unittest
from pathlib import Path

from ais_bench.benchmark.configs.datasets.example_qa import load


class ExampleQATest(unittest.TestCase):
    def test_configuration_reads_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.jsonl"
            path.write_text('{"id":"example","question":"2+2?","answer":"4"}\n', encoding="utf-8")
            self.assertEqual(load(path), [{"id": "example", "question": "2+2?", "answer": "4"}])
