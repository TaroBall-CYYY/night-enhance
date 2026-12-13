"""Inference networks matching the released Zero-DCE++ and SCI weights."""

import torch
from torch import nn
from torch.nn import functional as F


class DepthwiseSeparableConv(nn.Module):
    def __init__(self, in_channels: int, out_channels: int) -> None:
        super().__init__()
        self.depth_conv = nn.Conv2d(
            in_channels, in_channels, 3, padding=1, groups=in_channels
        )
        self.point_conv = nn.Conv2d(in_channels, out_channels, 1)

    def forward(self, image: torch.Tensor) -> torch.Tensor:
        return self.point_conv(self.depth_conv(image))


class ZeroDcePlusPlus(nn.Module):
    # Layer names match Li-Chongyi/Zero-DCE_extension's Epoch99 state dict.
    scale = 12

    def __init__(self) -> None:
        super().__init__()
        self.e_conv1 = DepthwiseSeparableConv(3, 32)
        self.e_conv2 = DepthwiseSeparableConv(32, 32)
        self.e_conv3 = DepthwiseSeparableConv(32, 32)
        self.e_conv4 = DepthwiseSeparableConv(32, 32)
        self.e_conv5 = DepthwiseSeparableConv(64, 32)
        self.e_conv6 = DepthwiseSeparableConv(64, 32)
        self.e_conv7 = DepthwiseSeparableConv(64, 3)

    def forward(self, image: torch.Tensor) -> torch.Tensor:
        height, width = image.shape[-2:]
        # Pad to the model stride so the benchmark can retain every input pixel.
        padded = F.pad(image, (0, -width % self.scale, 0, -height % self.scale), mode="replicate")
        small = F.interpolate(
            padded, scale_factor=1 / self.scale, mode="bilinear", align_corners=False
        )
        first = self.e_conv1(small).relu()
        second = self.e_conv2(first).relu()
        third = self.e_conv3(second).relu()
        fourth = self.e_conv4(third).relu()
        fifth = self.e_conv5(torch.cat((third, fourth), dim=1)).relu()
        sixth = self.e_conv6(torch.cat((second, fifth), dim=1)).relu()
        curve = self.e_conv7(torch.cat((first, sixth), dim=1)).tanh()
        curve = F.interpolate(curve, size=padded.shape[-2:], mode="bilinear", align_corners=True)
        enhanced = padded
        for _ in range(8):
            enhanced = enhanced + curve * (enhanced.square() - enhanced)
        return enhanced[..., :height, :width]


class SciIllumination(nn.Module):
    # Inference uses only the illumination block of the CVPR SCI network.
    def __init__(self) -> None:
        super().__init__()
        self.in_conv = nn.Sequential(nn.Conv2d(3, 3, 3, padding=1), nn.ReLU())
        self.conv = nn.Sequential(
            nn.Conv2d(3, 3, 3, padding=1), nn.BatchNorm2d(3), nn.ReLU()
        )
        self.blocks = nn.ModuleList([self.conv])
        self.out_conv = nn.Sequential(nn.Conv2d(3, 3, 3, padding=1), nn.Sigmoid())

    def forward(self, image: torch.Tensor) -> torch.Tensor:
        features = self.in_conv(image)
        for block in self.blocks:
            features = features + block(features)
        illumination = (image + self.out_conv(features)).clamp(0.0001, 1)
        return (image / illumination).clamp(0, 1)
