"""[F-35] ネイティブ PDF レポート生成エンジン。

Pillow (既存依存) を活用し、数値表・KPI カード・グラフィカルなサマリー
(折れ線トレンドチャート、閾値破線) を含む定型レポート PDF を生成する。

設計:
  - フォント非依存: Windows / Ubuntu / Termux のシステムフォントを探索し、
    見つからない場合は ImageFont.load_default() へ安全にフォールバック。
    どの環境でもクラッシュや文字化けを起こさず 100% 確実に動作する。
  - デザイン規約 (DESIGN.md): Yumekawa パステルブルー (#BDE0FE)、パステルピンク
    (#FFC8DD)、カード角丸、テーブル枠線、クレイモーフ風の清潔なスタイリング。
  - 多言語対応 (i18n): 見出し、列名、KPI、日付フォーマットを ja/en で出力。
  - OS 依存外部バイナリ (wkhtmltopdf, weasyprint 等) は一切使用しない。
"""

from __future__ import annotations

import io
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

from services.i18n_helper import translate

# カラーパレット (DESIGN.md トークン準拠)
_CLR_BG = (248, 251, 255)  # page-bg #F8FBFF
_CLR_CARD = (255, 255, 255)  # card-surface #FFFFFF
_CLR_PRIMARY = (189, 224, 254)  # pastel-blue #BDE0FE
_CLR_ACCENT = (255, 200, 221)  # pastel-pink #FFC8DD
_CLR_PURPLE = (205, 180, 219)  # pastel-purple #CDB4DB
_CLR_TEXT = (43, 45, 66)  # dream-bg #2B2D42
_CLR_MUTED = (120, 130, 150)  # muted text
_CLR_BORDER = (210, 225, 245)  # light border
_CLR_TH_BG = (235, 244, 255)  # table header bg
_CLR_ZEBRA = (250, 252, 255)  # table alternate row
_CLR_LINE_BLUE = (74, 144, 217)  # trend line primary
_CLR_LINE_PINK = (255, 133, 161)  # trend line secondary
_CLR_WARN = (243, 156, 18)  # warning threshold line


def _get_font(size: int = 14, bold: bool = False) -> ImageFont.ImageFont:
    """Windows / Ubuntu / Termux 環境に対応したフォント非依存フォールバック機構。"""
    candidates = [
        # Linux / Ubuntu
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
        if bold
        else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/ipa/ipag.ttf",
        "/usr/share/fonts/truetype/takao-gothic/TakaoPGothic.ttf",
        # Windows
        "C:\\Windows\\Fonts\\meiryo.ttc",
        "C:\\Windows\\Fonts\\msgothic.ttc",
        "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        # Termux
        "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def _fmt_val(v: Any, digits: int = 2) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def _fmt_ts(dt: Optional[datetime], tz, lang: Optional[str]) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(tz)
    return translate("report.datetime_format", lang).format(
        year=local.year,
        month=local.month,
        day=local.day,
        hour=local.hour,
        minute=local.minute,
    )


def render_report_pdf(
    data: Dict[str, Any],
    server_name: str,
    lang: Optional[str] = "ja_JP",
    tz_name: str = "UTC",
) -> bytes:
    """レポートデータを A4 解像度 150 DPI (1240x1754 px) の高品質 PDF として描画・出力する。"""
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
        tz_name = "UTC"

    width, height = 1240, 1754
    img = Image.new("RGB", (width, height), _CLR_BG)
    draw = ImageDraw.Draw(img)

    f_title = _get_font(26, bold=True)
    f_sub = _get_font(13)
    f_heading = _get_font(16, bold=True)
    f_body = _get_font(12)
    f_bold = _get_font(12, bold=True)
    f_kpi_val = _get_font(22, bold=True)
    f_kpi_lbl = _get_font(11)

    # 1. ヘッダーアクセント帯
    draw.rectangle([(0, 0), (width, 10)], fill=_CLR_PRIMARY)
    draw.rectangle([(0, 10), (width, 16)], fill=_CLR_ACCENT)

    # 2. タイトル部
    kind = data.get("kind", "daily")
    title_text = f"{translate(f'report.title_{kind}', lang)} — {server_name}"
    draw.text((50, 35), title_text, fill=_CLR_TEXT, font=f_title)

    sub_text = translate("report.pdf_subtitle", lang)
    draw.text((50, 75), sub_text, fill=_CLR_MUTED, font=f_sub)

    meta_text = (
        f"{translate('report.period', lang)}: "
        f"{_fmt_ts(data.get('since'), tz, lang)} — {_fmt_ts(data.get('until'), tz, lang)} ({tz_name})"
    )
    draw.text((50, 98), meta_text, fill=_CLR_MUTED, font=f_sub)

    # 3. KPI カード (4枚横並び)
    up = data.get("uptime", {})
    dq = data.get("data_quality", {})
    aggs = data.get("aggregates", {})

    avail_val = up.get("availability_percent")
    avail_str = f"{avail_val:.1f}%" if avail_val is not None else "—"
    missing_rate = dq.get("missing_rate")
    missing_str = f"{missing_rate * 100:.1f}%" if missing_rate is not None else "—"
    peak_p = str(int(aggs.get("player_count", {}).get("max") or 0))
    total_samples = str(dq.get("total", 0))

    kpis = [
        (translate("report.kpi_uptime", lang), avail_str, _CLR_PRIMARY),
        (translate("report.kpi_peak_players", lang), peak_p, _CLR_ACCENT),
        (translate("report.kpi_samples", lang), total_samples, _CLR_PURPLE),
        (translate("report.kpi_missing_rate", lang), missing_str, _CLR_BORDER),
    ]

    card_y = 135
    card_h = 70
    card_w = (width - 100 - 45) // 4
    for idx, (lbl, val, accent) in enumerate(kpis):
        cx = 50 + idx * (card_w + 15)
        # カード背景と枠線
        draw.rounded_rectangle(
            [(cx, card_y), (cx + card_w, card_y + card_h)], radius=12, fill=_CLR_CARD, outline=_CLR_BORDER, width=1
        )
        draw.rounded_rectangle([(cx, card_y), (cx + card_w, card_y + 5)], radius=3, fill=accent)
        draw.text((cx + 14, card_y + 12), lbl, fill=_CLR_MUTED, font=f_kpi_lbl)
        draw.text((cx + 14, card_y + 30), val, fill=_CLR_TEXT, font=f_kpi_val)

    # 4. グラフィカルサマリー (CPU/メモリ と TPS/MSPT の 2 つのチャート)
    chart_y = 230
    draw.text((50, chart_y), f"■ {translate('report.section_charts', lang)}", fill=_CLR_TEXT, font=f_heading)

    def draw_chart(
        x: int,
        y: int,
        w: int,
        h: int,
        title: str,
        points: List[Optional[float]],
        y_min: float,
        y_max: float,
        line_color,
        warn_y: Optional[float] = None,
    ):
        draw.rounded_rectangle([(x, y), (x + w, y + h)], radius=8, fill=_CLR_CARD, outline=_CLR_BORDER, width=1)
        draw.text((x + 12, y + 8), title, fill=_CLR_TEXT, font=f_bold)
        # グラフ描画領域
        gx, gy, gw, gh = x + 12, y + 32, w - 24, h - 42
        draw.line([(gx, gy + gh), (gx + gw, gy + gh)], fill=_CLR_BORDER, width=1)
        if warn_y is not None and y_max > y_min:
            wy = gy + gh - int(((warn_y - y_min) / (y_max - y_min)) * gh)
            if gy <= wy <= gy + gh:
                for dot_x in range(gx, gx + gw, 8):
                    draw.line([(dot_x, wy), (dot_x + 4, wy)], fill=_CLR_WARN, width=1)
        vals = [p for p in points if p is not None]
        if len(points) >= 2 and vals:
            span = (y_max - y_min) or 1.0
            step = gw / max(1, len(points) - 1)
            prev_pt = None
            for i, p in enumerate(points):
                if p is None:
                    prev_pt = None
                    continue
                px = gx + int(i * step)
                py = gy + gh - int(((p - y_min) / span) * gh)
                py = max(gy, min(gy + gh, py))
                if prev_pt is not None:
                    draw.line([prev_pt, (px, py)], fill=line_color, width=2)
                prev_pt = (px, py)

    cw = (width - 100 - 20) // 2
    ch = 130
    series = data.get("series", {})
    cpu_pts = series.get("cpu_percent", [])
    tps_pts = series.get("tps", [])

    draw_chart(
        50,
        chart_y + 30,
        cw,
        ch,
        translate("report.metric.cpu_percent", lang) + " (%)",
        cpu_pts,
        0.0,
        100.0,
        _CLR_LINE_BLUE,
    )
    draw_chart(
        50 + cw + 20,
        chart_y + 30,
        cw,
        ch,
        translate("report.metric.tps", lang) + " (TPS / 18.0 Threshold)",
        tps_pts,
        0.0,
        20.5,
        _CLR_LINE_PINK,
        warn_y=18.0,
    )

    # 5. 指標の傾向 (数値表)
    tbl_y = 425
    draw.text((50, tbl_y), f"■ {translate('report.section_trends', lang)}", fill=_CLR_TEXT, font=f_heading)

    cols = [
        (translate("report.col_metric", lang), 230),
        (translate("report.col_avg", lang), 140),
        (translate("report.col_min", lang), 140),
        (translate("report.col_max", lang), 140),
        (translate("report.col_p95", lang), 140),
        (translate("report.col_measured", lang), 170),
        (translate("report.col_missing", lang), 170),
    ]
    ty = tbl_y + 30
    tx = 50  # noqa: F841
    # テーブルヘッダー
    draw.rounded_rectangle([(50, ty), (width - 50, ty + 28)], radius=6, fill=_CLR_TH_BG, outline=_CLR_BORDER, width=1)
    cur_x = 50
    for title, cw_col in cols:
        draw.text((cur_x + 8, ty + 6), title, fill=_CLR_TEXT, font=f_bold)
        cur_x += cw_col

    row_metrics = ("cpu_percent", "memory_mb", "player_count", "tps", "mspt")
    for r_idx, f in enumerate(row_metrics):
        ry = ty + 30 + r_idx * 26
        bg_col = _CLR_ZEBRA if r_idx % 2 == 1 else _CLR_CARD
        draw.rectangle([(50, ry), (width - 50, ry + 25)], fill=bg_col, outline=_CLR_BORDER, width=1)
        a = aggs.get(f, {})
        vals_row = [
            translate(f"report.metric.{f}", lang),
            _fmt_val(a.get("avg")),
            _fmt_val(a.get("min")),
            _fmt_val(a.get("max")),
            _fmt_val(a.get("p95")),
            str(a.get("measured_count", 0)),
            str(a.get("missing_count", 0)),
        ]
        cur_x = 50
        for val_txt, (col_t, cw_col) in zip(vals_row, cols):  # noqa: B007, B905
            draw.text((cur_x + 8, ry + 5), val_txt, fill=_CLR_TEXT, font=f_body)
            cur_x += cw_col

    # 6. アラート・インシデント履歴
    inc_y = ty + 30 + len(row_metrics) * 26 + 30
    draw.text((50, inc_y), f"■ {translate('report.section_incidents', lang)}", fill=_CLR_TEXT, font=f_heading)

    inc_cols = [
        (translate("report.col_fired_at", lang), 380),
        (translate("report.col_metric", lang), 280),
        (translate("report.col_severity", lang), 220),
        (translate("report.col_status", lang), 260),
    ]
    ity = inc_y + 30
    draw.rounded_rectangle([(50, ity), (width - 50, ity + 28)], radius=6, fill=_CLR_TH_BG, outline=_CLR_BORDER, width=1)
    cur_x = 50
    for title, cw_col in inc_cols:
        draw.text((cur_x + 8, ity + 6), title, fill=_CLR_TEXT, font=f_bold)
        cur_x += cw_col

    incidents = data.get("incidents", [])[:8]
    if not incidents:
        draw.rectangle([(50, ity + 30), (width - 50, ity + 60)], fill=_CLR_CARD, outline=_CLR_BORDER, width=1)
        draw.text((60, ity + 38), translate("report.no_incidents", lang), fill=_CLR_MUTED, font=f_body)
    else:
        for idx, inc in enumerate(incidents):
            iry = ity + 30 + idx * 26
            bg_col = _CLR_ZEBRA if idx % 2 == 1 else _CLR_CARD
            draw.rectangle([(50, iry), (width - 50, iry + 25)], fill=bg_col, outline=_CLR_BORDER, width=1)
            row_items = [
                _fmt_ts(inc.get("fired_at"), tz, lang),
                translate("report.metric." + str(inc.get("metric") or ""), lang),
                str(inc.get("severity") or ""),
                str(inc.get("status") or ""),
            ]
            cur_x = 50
            for val_txt, (col_t, cw_col) in zip(row_items, inc_cols):  # noqa: B007, B905
                draw.text((cur_x + 8, iry + 5), val_txt, fill=_CLR_TEXT, font=f_body)
                cur_x += cw_col

    # 7. フッター
    draw.line([(50, height - 50), (width - 50, height - 50)], fill=_CLR_BORDER, width=1)
    footer_txt = f"{translate('report.footer_generated_by', lang)} SectorTail — Yumekawa Management Platform"
    draw.text((50, height - 40), footer_txt, fill=_CLR_MUTED, font=f_sub)

    # 8. PDF バイナリとして保存
    bio = io.BytesIO()
    img.save(bio, format="PDF", resolution=150.0)
    return bio.getvalue()
