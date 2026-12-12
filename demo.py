"""DEMO predictor, used only when the real model weights are not found in ./weights.
It returns pseudo-random results (seeded by the image) so the UI can be developed and shown without the model.
The app labels every demo result clearly."""
import hashlib, io
import numpy as np
from PIL import Image
from common import GRADES

class DemoPredictor:
    def predict(self, image, clinical=None, heatmap=True, shap_values=False):
        raw = (image if isinstance(image, Image.Image) else Image.open(image)).convert("RGB")
        buf = io.BytesIO(); raw.resize((64, 64)).save(buf, "PNG")
        seed = int(hashlib.md5(buf.getvalue()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        p = rng.dirichlet(np.ones(5) * 0.6); g = int(p.argmax())
        out = {"grade": g, "label": GRADES[g], "confidence": float(p[g]),
               "probabilities": {GRADES[i]: float(v) for i, v in enumerate(p)}}
        if heatmap:
            from matplotlib import colormaps
            n = 384; yy, xx = np.mgrid[0:n, 0:n]
            cam = np.zeros((n, n))
            for _ in range(3):
                cx, cy, s = rng.uniform(80, 300), rng.uniform(80, 300), rng.uniform(30, 70)
                cam += np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * s * s)))
            cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
            heat = (colormaps["jet"](cam)[..., :3] * 255).astype(np.uint8)
            base = np.array(raw.resize((n, n)))
            out["heatmap"] = Image.fromarray((0.6 * base + 0.4 * heat).astype(np.uint8))
        if shap_values:
            keys = ["age", "sex", "dm_duration", "hba1c", "sbp", "bmi"]
            out["shap"] = {k: float(v) for k, v in zip(keys, rng.normal(0, 0.01, 6))}
        return out
