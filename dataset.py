"""Dataset: fundus image + clinical metadata -> DR grade (0-4).
Expected CSV columns: image_path, label, age, sex, dm_duration, hba1c, sbp, bmi
(rename/extend TAB_COLS to match the dataset you get, e.g. BRSET)."""
import numpy as np, pandas as pd, torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms as T

TAB_COLS = ["age", "sex", "dm_duration", "hba1c", "sbp", "bmi"]
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]

def get_tf(train, size=384):
    aug = [T.RandomHorizontalFlip(), T.RandomRotation(15), T.ColorJitter(0.2, 0.2)] if train else []
    return T.Compose([T.Resize((size, size)), *aug, T.ToTensor(), T.Normalize(MEAN, STD)])

class TabScaler:
    """Median-impute + standardise using TRAIN statistics only (avoids leakage)."""
    def fit(self, df):
        self.med = df[TAB_COLS].median(); x = df[TAB_COLS].fillna(self.med)
        self.mu, self.sd = x.mean(), x.std().replace(0, 1); return self
    def __call__(self, df):
        return ((df[TAB_COLS].fillna(self.med) - self.mu) / self.sd).values.astype(np.float32)

class DRDataset(Dataset):
    def __init__(self, df, scaler, train):
        self.df, self.tab, self.tf = df.reset_index(drop=True), scaler(df), get_tf(train)
    def __len__(self): return len(self.df)
    def __getitem__(self, i):
        img = self.tf(Image.open(self.df.image_path[i]).convert("RGB"))
        return img, torch.from_numpy(self.tab[i]), int(self.df.label[i])
