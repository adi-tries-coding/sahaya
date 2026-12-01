from app.services.language.xlit_ct2 import Ct2XlitEngine, load_ct2_engine


class _FakeTranslator:
    def translate_batch(self, batch, beam_size=4, num_hypotheses=4):
        class _Result:
            hypotheses = [["न", "म", "स", "्", "त", "े"], ["न", "म", "स", "त", "े"]]

        assert batch and batch[0][0] == "__hi__"
        return [_Result()]


def test_ct2_joins_character_hypotheses():
    engine = Ct2XlitEngine.__new__(Ct2XlitEngine)
    engine._translator = _FakeTranslator()
    engine._reverse = False
    payload = engine.translit_word("namaste", lang_code="hi", topk=4)
    assert "नमस्ते" in payload["hi"]


def test_ct2_load_returns_none_when_folder_missing(tmp_path):
    assert load_ct2_engine(str(tmp_path / "missing")) is None
