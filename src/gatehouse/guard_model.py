"""Gatehouse guard model: EmbeddingGemma (Google) plus LionGuard 2 Lite (GovTech).

Input: a table with one column "text".
Output: one safety score (0 to 1) per category, per text.

Both models load from the files packed inside this MLflow model.
The model makes no call to Hugging Face or to any other service.
"""
import mlflow
import pandas as pd

# The prompt that LionGuard 2 Lite was trained with
PROMPT = "task: classification | query: {text}"


class GatehouseGuard(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        from sentence_transformers import SentenceTransformer
        from transformers import AutoModel

        # EmbeddingGemma does not support float16. It runs in float32 on CPU.
        self.embedder = SentenceTransformer(context.artifacts["gemma"], device="cpu")
        # The path is a local folder inside this MLflow model, not a Hugging Face repo name.
        # The files were downloaded at a pinned commit hash (task stage_model_files), and
        # local_files_only=True stops any download. trust_remote_code runs the LionGuard
        # model code from that same pinned commit.
        self.classifier = AutoModel.from_pretrained(  # nosec B615
            context.artifacts["lionguard"],
            trust_remote_code=True,
            local_files_only=True,
        )
        self.classifier.eval()

    def predict(self, context, model_input: pd.DataFrame, params=None) -> pd.DataFrame:
        texts = model_input["text"].fillna("").astype(str).tolist()
        embeddings = self.embedder.encode([PROMPT.format(text=t) for t in texts])
        scores = self.classifier.predict(embeddings)
        return pd.DataFrame(
            {category: [float(value) for value in values] for category, values in scores.items()}
        )


mlflow.models.set_model(GatehouseGuard())
