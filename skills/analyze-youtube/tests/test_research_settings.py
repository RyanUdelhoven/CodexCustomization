import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import research_settings as settings


class WorkspaceTests(unittest.TestCase):
    def test_catalog_and_evidence_must_be_separate(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            catalog = base / "catalog"
            catalog.mkdir()
            (catalog / settings.MARKER_FILE).write_text(json.dumps(settings.MARKER))
            config = base / "settings.json"
            config.write_text(json.dumps({"root": str(catalog), "library": str(base / "evidence")}))
            with patch.dict(os.environ, {"INTERVIEW_RESEARCH_CONFIG": str(config)}, clear=True):
                self.assertEqual(settings.configured_root(), catalog)
                with patch.dict(os.environ, {"YOUTUBE_RESEARCH_HOME": str(catalog / "raw")}):
                    with self.assertRaises(ValueError):
                        settings.workspace()
                with patch.dict(os.environ, {"YOUTUBE_RESEARCH_HOME": "relative"}):
                    with self.assertRaises(ValueError):
                        settings.evidence_root()
                (catalog / settings.MARKER_FILE).unlink()
                with self.assertRaises(ValueError):
                    settings.workspace()
