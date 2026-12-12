"""Inference interface for the DR grader (hand this file to the app/backend).

    from predict import DRPredictor
    p = DRPredictor("weights/multimodal.pt", "weights/scaler.pkl")
    r = p.predict("eye.png", {"age": 55, "sex": 1, "dm_duration": 8, "hba1c": 8.2, "sbp": 140, "bmi": 27},
                  heatmap=True, shap_values=True)
    r["grade"], r["label"], r["confidence"], r["probabilities"]
    r["heatmap"]   # PIL image (Grad-CAM overlay)       r["shap"]   # {feature: effect on predicted grade}

Clinical keys: age, sex (0/1), dm_duration (years), hba1c, sbp, bmi. Missing values are allowed
(they are filled with the training median). For the image-only model use use_tab=False.
"""
import argparse, pickle
import numpy as np, pandas as pd, torch
from PIL import Image
from dataset import TAB_COLS, TabScaler, get_tf   # TabScaler must be importable to load scaler.pkl
from model import MultimodalDR

GRADES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative DR"]

class DRPredictor:
    def __init__(self, ckpt, scaler_path, use_tab=True, device=None):
        self.dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.use_tab = use_tab
        self.scaler = pickle.load(open(scaler_path, "rb"))
        self.model = MultimodalDR(use_tab=use_tab, pretrained=False).to(self.dev)
        self.model.load_state_dict(torch.load(ckpt, map_location=self.dev))
        self.model.eval()
        self.tf = get_tf(False)

    def _tab(self, clinical):
        c = clinical or {}
        row = {k: (np.nan if c.get(k) is None else float(c[k])) for k in TAB_COLS}
        return self.scaler(pd.DataFrame([row]))              # shape (1, 6), float32

    def predict(self, image, clinical=None, heatmap=True, shap_values=False):
        raw = (image if isinstance(image, Image.Image) else Image.open(image)).convert("RGB")
        x = self.tf(raw).unsqueeze(0).to(self.dev)
        tab = self._tab(clinical); t = torch.from_numpy(tab).to(self.dev)
        with torch.no_grad():
            probs = torch.softmax(self.model(x, t), 1)[0].cpu().numpy()
        g = int(probs.argmax())
        out = {"grade": g, "label": GRADES[g], "confidence": float(probs[g]),
               "probabilities": {GRADES[i]: float(p) for i, p in enumerate(probs)}}
        if heatmap: out["heatmap"] = self._gradcam(raw, x, t, g)
        if shap_values and self.use_tab: out["shap"] = self._shap(x, tab, g)
        return out

    def _gradcam(self, raw, x, t, cls):
        acts, grads = {}, {}
        layer = self.model.backbone[-1]
        h1 = layer.register_forward_hook(lambda m, i, o: acts.update(a=o))
        h2 = layer.register_full_backward_hook(lambda m, gi, go: grads.update(g=go[0]))
        self.model.zero_grad()
        self.model(x, t)[0, cls].backward()
        h1.remove(); h2.remove()
        w = grads["g"].mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((w * acts["a"]).sum(1, keepdim=True))
        cam = torch.nn.functional.interpolate(cam, x.shape[2:], mode="bilinear", align_corners=False)[0, 0]
        cam = ((cam - cam.min()) / (cam.max() - cam.min() + 1e-8)).detach().cpu().numpy()
        from matplotlib import colormaps
        heat = (colormaps["jet"](cam)[..., :3] * 255).astype(np.uint8)
        base = np.array(raw.resize((x.shape[3], x.shape[2])))
        return Image.fromarray((0.6 * base + 0.4 * heat).astype(np.uint8))

    def _shap(self, x, tab, cls):
        import shap
        with torch.no_grad():
            fi = self.model.encode_image(x)                  # image features computed once
        def f(tabs):
            with torch.no_grad():
                t = torch.tensor(tabs, dtype=torch.float32, device=self.dev)
                z = torch.cat([fi.expand(len(t), -1), self.model.tab_net(t)], 1)
                return torch.softmax(self.model.head(z), 1)[:, cls].cpu().numpy()
        bg = np.zeros((1, len(TAB_COLS)), dtype=np.float32)   # = the training average in standardised units
        sv = shap.KernelExplainer(f, bg).shap_values(tab, nsamples=200)
        return dict(zip(TAB_COLS, np.asarray(sv).reshape(-1).tolist()))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Quick test of the predictor")
    ap.add_argument("--image", required=True); ap.add_argument("--ckpt", default="weights/multimodal.pt")
    ap.add_argument("--scaler", default="weights/scaler.pkl"); ap.add_argument("--no_tab", action="store_true")
    ap.add_argument("--shap", action="store_true"); ap.add_argument("--out", default="heatmap.png")
    for k in TAB_COLS: ap.add_argument(f"--{k}", type=float)
    a = ap.parse_args()
    p = DRPredictor(a.ckpt, a.scaler, use_tab=not a.no_tab)
    r = p.predict(a.image, {k: getattr(a, k) for k in TAB_COLS}, heatmap=True, shap_values=a.shap)
    r.pop("heatmap").save(a.out)
    print(r); print("heatmap saved to", a.out)
