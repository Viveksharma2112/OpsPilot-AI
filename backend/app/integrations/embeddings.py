from pathlib import Path


class LocalMiniLM:
    name = "all-MiniLM-L6-v2-onnx"

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self._model = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
            self._model = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])
            self._model.DOWNLOAD_PATH = self.cache_dir
        return [vector.tolist() for vector in self._model(input=texts)]
