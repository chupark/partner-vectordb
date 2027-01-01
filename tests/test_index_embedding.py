"""실제 모델이나 OpenSearch 없이 인덱스별 Insert 동작을 검증한다."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest


def index_mapping(*models):
    method = {
        "name": "hnsw", "engine": "nmslib", "space_type": "l2",
        "parameters": {"ef_construction": 512, "m": 16},
    }
    properties = {"vector": {"type": "knn_vector", "dimension": 1024, "method": method}}
    for model in models:
        properties["emb-model--" + model] = {"type": "text"}
    return {
        "mappings": {"properties": properties},
        "settings": {"index": {"knn.algo_param": {"ef_search": 512}}},
    }


class IndexEmbeddingTest(unittest.TestCase):
    def test_insert_uses_index_model_and_preserves_sidebar(self):
        helper = Mock()
        helper.get_indices.return_value = {
            "existing": index_mapping("BGE_M3"),
            "missing": index_mapping(),
            "unsupported": index_mapping("other"),
            "ambiguous": index_mapping("BGE_M3", "clir-sts-dolphin"),
        }
        helper.get_document_count.return_value = {"count": 0}
        models = SimpleNamespace(list=lambda: ["clir-sts-dolphin", "BGE_M3"])
        page = Path(__file__).resolve().parents[1] / "streamlit_chat/pages/create_index.py"
        with patch.dict(sys.modules, {
            "modules.OpenSearch": SimpleNamespace(OpenSearchHelper=lambda: helper),
            "modules.EmbeddingModel": SimpleNamespace(EmbeddingModels=models),
        }):
            app = AppTest.from_file(str(page)).run()
            self.assertFalse(app.exception)
            buttons = [button for button in app.button if button.label == "Insert"]
            self.assertEqual([b.disabled for b in buttons], [False, True, True, True])
            buttons[0].click().run()
            self.assertFalse(app.exception)
            helper.load_sc2_data.assert_called_once_with(index="existing", model_name="BGE_M3")
            self.assertEqual(app.session_state["embedding_model_name"], "clir-sts-dolphin")
