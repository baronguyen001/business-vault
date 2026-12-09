"""Bieu do SVG inline tu viet (khong thu vien) de chen thang vao markdown bao cao shop.

Moi ham tra ve MOT dong `<div class="chart"><svg ...>...</svg></div>` (khong co dong trong) de marked coi la khoi HTML.
Mau sac dung class (bar, bar2, ln, area, lbl, val, axis, ttl) do docs/assets/app.css dinh nghia, nen tu doi theo sang/toi.
Trang phai cho DOMPurify cau hinh USE_PROFILES {html:true, svg:true}.
"""
from __future__ import annotations

from html import escape


def _t(s) -> str:
    return escape(str(s).replace("*", "").replace("_", " "), quote=True)


def short_vnd(x: float) -> str:
    x = float(x or 0)
    if x >= 1e9:
        return f"{x / 1e9:.2f} tỷ".replace(".", ",")
    if x >= 1e6:
        return f"{x / 1e6:.0f} tr" if x >= 1e7 else f"{x / 1e6:.1f} tr".replace(".", ",")
    if x >= 1e3:
        return f"{x / 1e3:.0f} k"
    return f"{x:.0f}"


def hbar_chart(title: str, rows: list[tuple[str, float, str]], fmt=short_vnd, label_w: int = 150, width: int = 640) -> str:
    """rows: (nhan, gia tri, ghi chu them cuoi cot). Cot ngang, dai theo gia tri lon nhat."""
    rows = [r for r in rows if r[1] is not None]
    if not rows:
        return ""
    bh, gap, top = 20, 8, 26
    H = top + len(rows) * (bh + gap) + 6
    mx = max((r[1] for r in rows), default=0) or 1
    avail = width - label_w - 120
    s = [f'<svg viewBox="0 0 {width} {H}" width="{width}" role="img" aria-label="{_t(title)}"><text class="ttl" x="0" y="16">{_t(title)}</text>']
    for i, (lab, val, note) in enumerate(rows):
        y = top + i * (bh + gap)
        w = max(1.0, avail * val / mx) if val > 0 else 0
        s.append(f'<text class="lbl" x="{label_w - 8}" y="{y + 14}" text-anchor="end">{_t(lab)}</text>')
        s.append(f'<rect class="bar" x="{label_w}" y="{y}" width="{w:.1f}" height="{bh}" rx="3"><title>{_t(lab)}: {_t(fmt(val))}</title></rect>')
        s.append(f'<text class="val" x="{label_w + w + 6:.1f}" y="{y + 14}">{_t(fmt(val))}{(" · " + _t(note)) if note else ""}</text>')
    s.append("</svg>")
    return '<div class="chart">' + "".join(s) + "</div>"


def line_chart(title: str, pts: list[tuple[str, float]], fmt=short_vnd, width: int = 640, height: int = 220) -> str:
    """pts: (nhan truc x, gia tri). Duong + vung to nhe, 3 nhan truc x (dau, giua, cuoi) va nhan max/min truc y."""
    if len(pts) < 2:
        return ""
    L, R, T, B = 52, 14, 28, 26
    w, h = width - L - R, height - T - B
    mx = max(v for _, v in pts) or 1
    xs = [L + w * i / (len(pts) - 1) for i in range(len(pts))]
    ys = [T + h - h * v / mx for _, v in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{xs[0]:.1f},{T + h} " + line + f" {xs[-1]:.1f},{T + h}"
    s = [f'<svg viewBox="0 0 {width} {height}" width="{width}" role="img" aria-label="{_t(title)}"><text class="ttl" x="0" y="16">{_t(title)}</text>',
         f'<line class="axis" x1="{L}" y1="{T + h}" x2="{L + w}" y2="{T + h}"/><line class="axis" x1="{L}" y1="{T}" x2="{L}" y2="{T + h}"/>',
         f'<polygon class="area" points="{area}"/><polyline class="ln" points="{line}"/>',
         f'<text class="val" x="{L - 6}" y="{T + 4}" text-anchor="end">{_t(fmt(mx))}</text><text class="val" x="{L - 6}" y="{T + h}" text-anchor="end">0</text>']
    for i in (0, len(pts) // 2, len(pts) - 1):
        anchor = "start" if i == 0 else "end" if i == len(pts) - 1 else "middle"
        s.append(f'<text class="val" x="{xs[i]:.1f}" y="{height - 8}" text-anchor="{anchor}">{_t(pts[i][0])}</text>')
    for (lab, v), x, y in zip(pts, xs, ys):
        s.append(f'<circle class="bar" cx="{x:.1f}" cy="{y:.1f}" r="2.5"><title>{_t(lab)}: {_t(fmt(v))}</title></circle>')
    s.append("</svg>")
    return '<div class="chart">' + "".join(s) + "</div>"
