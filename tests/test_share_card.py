import os
import struct

import pytest

import share_card
from share_card import (
    ELLIPSIS,
    NO_LINE_START,
    find_cjk_font,
    fit_title,
    render_share_card,
    truncate_lines,
    wrap_text,
)

PALETTE = ("#0f2a43", "#1f6f8b", "#99d5c9", "#f2a65a")
TITLE = "當模型能力可以互相替換，收費點就搬到授權與配額那一層"


def fake_measure(text):
    """不靠字型的假量測：ASCII 字元 10px，其他（中日韓）字元 20px。"""
    return sum(10 if ch.isascii() else 20 for ch in text)


def test_wrap_no_line_exceeds_width():
    text = "當模型能力可以互相替換，收費點就搬到授權與配額那一層，而且 OpenAI 與 Anthropic 都開始這樣做。"
    for width in (80, 100, 130, 200, 333):
        lines = wrap_text(text, fake_measure, width)
        assert lines
        assert all(fake_measure(line) <= width for line in lines), (width, lines)
        assert "".join(lines).replace(" ", "") == text.replace(" ", "")


def test_wrap_punctuation_never_starts_a_line():
    text = "一二三四五，六七八九十。甲乙丙丁戊、己庚辛壬癸？子丑寅卯辰！"
    for width in range(60, 260, 20):
        for line in wrap_text(text, fake_measure, width):
            assert line[0] not in NO_LINE_START, (width, line)


def test_wrap_keeps_ascii_words_together():
    lines = wrap_text("開源模型 Anthropic enterprise 合約 GPU 配額", fake_measure, 120)
    joined = "\n".join(lines)
    for word in ("Anthropic", "enterprise", "GPU"):
        assert word in joined
    assert all(not line.startswith(" ") and not line.endswith(" ") for line in lines)


def test_wrap_splits_a_single_oversized_word():
    lines = wrap_text("a" * 50, fake_measure, 100)
    assert len(lines) == 5
    assert all(fake_measure(line) <= 100 for line in lines)


def test_wrap_empty_text():
    assert wrap_text("", fake_measure, 100) == []
    assert wrap_text("   ", fake_measure, 100) == []


def test_truncate_adds_ellipsis_within_width():
    lines = wrap_text("字" * 100, fake_measure, 200)
    assert len(lines) == 10
    kept = truncate_lines(lines, fake_measure, 200, 4)
    assert len(kept) == 4
    assert kept[-1].endswith(ELLIPSIS)
    assert all(fake_measure(line) <= 200 for line in kept)
    assert truncate_lines(lines[:3], fake_measure, 200, 4) == lines[:3]


def test_fit_title_shrinks_then_truncates():
    def measure_for_size(size):
        return lambda text: sum(size / 2 if ch.isascii() else size for ch in text)

    size, lines = fit_title("短標題", measure_for_size, 1040)
    assert size == 64 and lines == ["短標題"]

    # 64px 一行 16 字、四行排不下 70 字；縮到 56px（一行 18 字）就排得下
    size, lines = fit_title("字" * 70, measure_for_size, 1040)
    assert size < 64 and len(lines) <= 4
    assert "".join(lines) == "字" * 70

    size, lines = fit_title("字" * 300, measure_for_size, 1040)
    assert size == 44 and len(lines) == 4
    assert lines[-1].endswith(ELLIPSIS)
    assert all(measure_for_size(size)(line) <= 1040 for line in lines)


def test_fit_title_prefers_break_after_punctuation():
    def measure_for_size(size):
        return lambda text: sum(size / 2 if ch.isascii() else size for ch in text)

    size, lines = fit_title(TITLE, measure_for_size, 1040)
    assert size == 64
    assert lines == ["當模型能力可以互相替換，", "收費點就搬到授權與配額那一層"]


def test_find_cjk_font_prefers_env(monkeypatch, tmp_path):
    fake = tmp_path / "fake.ttf"
    fake.write_bytes(b"not a font")
    monkeypatch.setenv("SITE_FONT_PATH", str(fake))
    assert find_cjk_font() == str(fake)


def test_render_returns_false_without_font(monkeypatch, tmp_path):
    monkeypatch.setattr(share_card, "find_cjk_font", lambda: None)
    out = tmp_path / "card.png"
    ok = render_share_card(
        TITLE, "AI 商業化", PALETTE, "QuietRadar", str(out), font_path=str(tmp_path / "missing.ttf")
    )
    assert ok is False
    assert not out.exists()


def test_render_returns_false_on_broken_font(tmp_path):
    broken = tmp_path / "broken.ttf"
    broken.write_bytes(b"this is not a font file")
    out = tmp_path / "card.png"
    assert render_share_card(TITLE, "AI 商業化", PALETTE, "QuietRadar", str(out), font_path=str(broken)) is False


def test_render_returns_false_on_bad_palette(tmp_path):
    font = find_cjk_font()
    if not font:
        pytest.skip("這台機器沒有中日韓字型")
    out = tmp_path / "card.png"
    bad = ("oops", "#1f6f8b", "#99d5c9", "#f2a65a")
    assert render_share_card(TITLE, "AI 商業化", bad, "QuietRadar", str(out), font_path=font) is False


def test_render_png_size_and_determinism(tmp_path):
    pytest.importorskip("PIL")
    font = find_cjk_font()
    if not font:
        pytest.skip("這台機器沒有中日韓字型")
    first = tmp_path / "nested" / "a.png"
    second = tmp_path / "b.png"
    for out in (first, second):
        assert render_share_card(TITLE, "AI 商業化", PALETTE, "QuietRadar", str(out), "2026-12-02", font) is True
    data = first.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (1200, 630)
    assert data == second.read_bytes()

    other = tmp_path / "c.png"
    assert render_share_card("另一個完全不同的標題", "AI 商業化", PALETTE, "QuietRadar", str(other), font_path=font)
    assert other.read_bytes() != data


def test_render_very_long_title(tmp_path):
    pytest.importorskip("PIL")
    font = find_cjk_font()
    if not font:
        pytest.skip("這台機器沒有中日韓字型")
    out = tmp_path / "long.png"
    assert render_share_card("很長的標題，" * 60, "", PALETTE, "", str(out), font_path=font) is True
    assert os.path.getsize(out) > 0
