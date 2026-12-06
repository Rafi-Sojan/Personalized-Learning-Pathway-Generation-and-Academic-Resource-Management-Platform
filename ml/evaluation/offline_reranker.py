"""Score question/topic pairs with an explicitly supplied local ONNX cross-encoder."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ml.concept_mapping.semantic_matcher import ConceptDocument


class OfflineTopicReranker:
    def __init__(self, model_dir: Path) -> None:
        """Open the local tokenizer and model without fetching dependencies or documents."""
        try:
            import numpy
            import onnxruntime
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise ValueError("Install onnxruntime and tokenizers in the offline evaluation environment") from exc

        model = model_dir / "model.onnx"
        tokenizer = model_dir / "tokenizer.json"
        if not model.is_file() or not tokenizer.is_file():
            raise ValueError("The reranker directory must contain model.onnx and tokenizer.json")

        self._tokenizer = Tokenizer.from_file(str(tokenizer))
        padding = self._tokenizer.token_to_id("[PAD]")
        if padding is None:
            raise ValueError("The reranker tokenizer must supply a [PAD] token")

        self._tokenizer.enable_truncation(max_length=256)
        self._tokenizer.enable_padding(pad_id=padding, pad_token="[PAD]")
        self._numpy = numpy
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        self._model = onnxruntime.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
        self._inputs = {input_.name for input_ in self._model.get_inputs()}
        if not {"input_ids", "attention_mask"} <= self._inputs <= {"input_ids", "attention_mask", "token_type_ids"}:
            raise ValueError("Expected a cross-encoder with named token ID and attention mask inputs")
        with model.open("rb") as stream:
            self.model_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        with tokenizer.open("rb") as stream:
            self.tokenizer_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()

    def __call__(self, prompt: str, topics: list[ConceptDocument]) -> list[float]:
        """Return one finite relevance score for each topic in the original input order."""
        scores: list[float] = []
        for offset in range(0, len(topics), 32):
            batch = topics[offset:offset + 32]
            descriptions = [". ".join(part for part in (topic.parent_name, topic.name) if part) for topic in batch]
            tokens = self._tokenizer.encode_batch([(prompt, description) for description in descriptions])
            features = {
                "input_ids": [item.ids for item in tokens],
                "attention_mask": [item.attention_mask for item in tokens],
                "token_type_ids": [item.type_ids for item in tokens],
            }
            inputs = {name: self._numpy.asarray(features[name], dtype=self._numpy.int64) for name in self._inputs}
            output = self._model.run(None, inputs)[0].reshape(-1)
            if len(output) != len(batch) or not self._numpy.isfinite(output).all():
                raise ValueError("The reranker must emit one finite relevance score per question/topic pair")
            scores.extend(float(score) for score in output)
        return scores
