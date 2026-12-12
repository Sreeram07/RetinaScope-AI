"""Multimodal DR grader: image encoder + clinical-metadata MLP -> fusion -> 5 grades."""
import torch, torch.nn as nn
from torchvision import models

class MultimodalDR(nn.Module):
    def __init__(self, n_tab=6, n_classes=5, use_tab=True, pretrained=True):
        super().__init__()
        self.use_tab = use_tab
        # pretrained=False for inference: the real weights come from the .pt checkpoint (no internet needed)
        w = models.ResNet50_Weights.IMAGENET1K_V2 if pretrained else None
        bb = models.resnet50(weights=w)
        self.backbone = nn.Sequential(*list(bb.children())[:-2])
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.img_proj = nn.Sequential(nn.Linear(2048, 256), nn.ReLU(), nn.Dropout(0.3))
        self.tab_net = nn.Sequential(nn.Linear(n_tab, 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU())
        self.head = nn.Linear(256 + (64 if use_tab else 0), n_classes)

    def encode_image(self, x):
        return self.img_proj(self.pool(self.backbone(x)).flatten(1))

    def forward(self, img, tab=None):
        f = self.encode_image(img)
        if self.use_tab: f = torch.cat([f, self.tab_net(tab)], dim=1)
        return self.head(f)
