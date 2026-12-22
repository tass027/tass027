"""Train a small neural network to paint a portrait, and save its progress as an animated SVG.

The network never sees the picture as a whole. It receives one position (x, y) and has to predict
the color of that point. Everything is written with NumPy: forward pass, backpropagation and Adam.

Usage: pip install numpy pillow && python lab/portrait_network.py
"""

import base64
import io
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT.parent / "assets" / "portrait-network.svg"
TRAIN_SIZE = 128  # the network learns from a 128 x 128 picture
DRAW_SIZE = 320  # and paints a 320 x 320 one
WAVES = 96
HIDDEN = [128, 128, 128]
STEPS = 4000
BATCH = 4096
FRAMES = [0, 25, 80, 200, 500, 1200, STEPS]


class Network:
    """Position -> waves (random Fourier features) -> 3 hidden layers (ReLU) -> color (sigmoid)."""

    def __init__(self, rng: np.random.Generator):
        self.waves = rng.normal(0, 5.0, (2, WAVES)).astype(np.float32)
        sizes = [2 * WAVES, *HIDDEN, 3]
        self.params = []
        for n_in, n_out in zip(sizes, sizes[1:]):
            self.params += [
                (rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out))).astype(np.float32),
                np.zeros(n_out, np.float32),
            ]
        self.moments = [[np.zeros_like(p), np.zeros_like(p)] for p in self.params]
        self.t = 0

    @property
    def size(self) -> int:
        return sum(p.size for p in self.params)

    def forward(self, positions: np.ndarray) -> list[np.ndarray]:
        angle = 2 * np.pi * positions @ self.waves
        layers = [np.concatenate([np.sin(angle), np.cos(angle)], axis=1)]
        for i in range(0, len(self.params), 2):
            z = layers[-1] @ self.params[i] + self.params[i + 1]
            last = i == len(self.params) - 2
            layers.append(1 / (1 + np.exp(-z)) if last else np.maximum(z, 0))
        return layers

    def train(self, positions: np.ndarray, colors: np.ndarray, rate: float) -> float:
        layers = self.forward(positions)
        error = layers[-1] - colors
        delta = 2 * error * layers[-1] * (1 - layers[-1]) / error.size
        gradients = []
        for i in range(len(self.params) - 2, -1, -2):
            below = layers[i // 2]
            gradients = [below.T @ delta, delta.sum(0), *gradients]
            if i:
                delta = (delta @ self.params[i].T) * (below > 0)
        self.t += 1
        for p, g, (m, v) in zip(self.params, gradients, self.moments):
            m += 0.1 * (g - m)
            v += 0.001 * (g * g - v)
            p -= rate * (m / (1 - 0.9**self.t)) / (np.sqrt(v / (1 - 0.999**self.t)) + 1e-8)
        return float((error**2).mean())


def grid(size: int) -> np.ndarray:
    axis = (np.arange(size, dtype=np.float32) + 0.5) / size
    x, y = np.meshgrid(axis, axis)
    return np.stack([x.ravel(), y.ravel()], axis=1)


def picture(network: Network) -> str:
    colors = network.forward(grid(DRAW_SIZE))[-1].reshape(DRAW_SIZE, DRAW_SIZE, 3)
    buffer = io.BytesIO()
    Image.fromarray((colors * 255).astype(np.uint8)).save(buffer, "JPEG", quality=84)
    return base64.b64encode(buffer.getvalue()).decode()


def run() -> tuple[Network, list[tuple[int, str]], list[float]]:
    rng = np.random.default_rng(27)
    target = Image.open(ROOT / "portrait.jpg").convert("RGB").resize((TRAIN_SIZE,) * 2, Image.LANCZOS)
    colors = np.asarray(target, np.float32).reshape(-1, 3) / 255
    positions = grid(TRAIN_SIZE)
    network = Network(rng)
    frames, losses = [(0, picture(network))], []
    for step in range(1, STEPS + 1):
        batch = rng.integers(0, len(positions), BATCH)
        rate = 0.002 * 0.05 ** (step / STEPS)
        losses.append(network.train(positions[batch], colors[batch], rate))
        if step in FRAMES:
            frames.append((step, picture(network)))
            print(f"step {step}: error {losses[-1]:.5f}")
    return network, frames, losses


FONT = "font-family=\"Poppins,'Segoe UI',Helvetica,Arial,sans-serif\""


def text(x, y, value, size, color="#FBE4D8", weight=400, anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{color}" '
        f'text-anchor="{anchor}"{extra}>{value}</text>'
    )


def diagram() -> str:
    """Draw the shape of the network, with signals moving from the position to the color."""
    columns = [(70, ["x", "y"]), (190, [""] * 5), (310, [""] * 5), (430, [""] * 5), (550, ["R", "G", "B"])]
    points = [[(x, 232 + (i - (len(names) - 1) / 2) * 44) for i in range(len(names))] for x, names in columns]
    body, signals = "", ""
    for c, (left, right) in enumerate(zip(points, points[1:])):
        for i, (x1, y1) in enumerate(left):
            for j, (x2, y2) in enumerate(right):
                body += f'<path d="M{x1},{y1}L{x2},{y2}" stroke="#DFB6B2" stroke-opacity=".22" stroke-width="1.2"/>'
                if (i * 2 + j * 3 + c) % 4 == 0:
                    begin, end = c / 5, (c + 1) / 5
                    signals += (
                        f'<circle r="3.6" fill="#FFE3A3" opacity="0"><animateMotion dur="3s" repeatCount="indefinite" '
                        f'path="M{x1},{y1}L{x2},{y2}" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{begin};{end};1"/>'
                        f'<animate attributeName="opacity" dur="3s" repeatCount="indefinite" calcMode="discrete" '
                        f'values="0;1;0" keyTimes="0;{max(begin, 0.001)};{end}"/></circle>'
                    )
    body += signals
    outputs = ["#E58FB0", "#9FD8B4", "#B9A3F5"]
    for c, ((_, names), column) in enumerate(zip(columns, points)):
        for i, (name, (x, y)) in enumerate(zip(names, column)):
            color = outputs[i] if c == 4 else "#DFB6B2"
            body += f'<circle cx="{x}" cy="{y}" r="15" fill="#2B124C" stroke="{color}" stroke-width="2"/>'
            if name:
                body += text(x, y + 6, name, 17, color, 700, "middle")
    for x, label in [(70, "Position"), (310, "3 hidden layers"), (550, "Color")]:
        body += text(x, 372, label, 17, "#DFB6B2", anchor="middle")
    return body


def draw(network: Network, frames: list[tuple[int, str]], losses: list[float]) -> str:
    shown = [1.4] * (len(frames) - 1) + [5.0]  # seconds on screen, the finished portrait stays longer
    total = sum(shown)
    css, pictures, start = "", "", 0.0
    for i, ((step, data), seconds) in enumerate(zip(frames, shown)):
        a, b = 100 * start / total, 100 * (start + seconds) / total
        before = f"0%,{a:.2f}%{{opacity:0}}" if i else ""
        after = f"{b:.2f}%,100%{{opacity:0}}" if i < len(frames) - 1 else "100%{opacity:1}"
        css += f"@keyframes f{i}{{{before}{a + 0.01 * bool(i):.2f}%,{b - 0.01:.2f}%{{opacity:1}}{after}}}"
        css += f".f{i}{{opacity:{int(i == len(frames) - 1)};animation:f{i} {total}s linear infinite}}"
        pictures += (
            f'<g class="f{i}"><image x="636" y="84" width="328" height="328" clip-path="url(#face)" '
            f'href="data:image/jpeg;base64,{data}"/>{text(800, 446, f"Step {step:,}", 20, weight=700, anchor="middle")}</g>'
        )
        start += seconds

    # error curve, on a logarithmic scale, averaged over neighbouring steps
    marks = np.unique(np.geomspace(1, STEPS, 60).astype(int))
    smooth = [float(np.mean(losses[max(0, m - 1 - m // 10) : m + m // 10])) for m in marks]
    low, high = np.log(min(smooth)), np.log(max(smooth))
    curve = " ".join(
        f"{250 + 300 * np.log(m) / np.log(STEPS):.1f},{402 + 42 * (high - np.log(s)) / (high - low):.1f}"
        for m, s in zip(marks, smooth)
    )
    improvement = round(smooth[0] / smooth[-1])
    body = text(36, 56, "A neural network learns my portrait", 26, weight=700)
    body += text(36, 86, "It gets a position and must guess the color.", 17, "#DFB6B2")
    body += text(36, 110, "It starts from noise and learns from its mistakes.", 17, "#DFB6B2")
    body += diagram()
    body += text(36, 424, f"{network.size:,} parameters", 17, weight=600)
    body += text(36, 448, f"Error divided by {improvement}", 17, weight=600)
    body += f'<polyline points="{curve}" fill="none" stroke="#F2A9C4" stroke-width="3" stroke-linejoin="round"/>'
    body += '<rect x="634" y="82" width="332" height="332" rx="24" fill="#190019" stroke="#DFB6B2" stroke-width="2"/>'
    body += pictures
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 480" width="1000" height="480" role="img" '
        'aria-label="A small neural network learns to paint my portrait, from noise to the finished picture">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#190019"/>'
        '<stop offset=".55" stop-color="#2B124C"/><stop offset="1" stop-color="#522B5B"/></linearGradient>'
        '<clipPath id="face"><rect x="636" y="84" width="328" height="328" rx="22"/></clipPath>'
        f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style></defs>"
        '<rect x="1" y="1" width="998" height="478" rx="18" fill="url(#bg)" stroke="#854F6C" stroke-width="1.5"/>'
        f"{body}</svg>"
    )


if __name__ == "__main__":
    OUTPUT.write_text(draw(*run()), encoding="utf-8")
    print(f"Saved {OUTPUT}")
