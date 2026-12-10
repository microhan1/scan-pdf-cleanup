"""600 dpi: it is selectable, a normal page is not silently reduced, and an
outsized one still is."""
import json
import os
import types

import pymupdf
import pytest

import cleanup

A4 = (595.28, 841.89)
A3 = (841.89, 1190.55)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _page(size):
    return types.SimpleNamespace(rect=types.SimpleNamespace(width=size[0], height=size[1]), number=0)


def test_600_is_a_choice_and_survives_validation():
    assert 600 in cleanup.DPIS
    assert cleanup.Options(dpi=600).validated().dpi == 600
    assert cleanup.Options(dpi=450).validated().dpi == 200  # unknown still falls back


@pytest.mark.parametrize("dpi", cleanup.DPIS)
def test_a4_is_rendered_at_the_dpi_asked_for(dpi):
    assert cleanup.effective_dpi(_page(A4), dpi) == dpi


def test_a3_at_300_is_unchanged_but_a3_at_600_is_reduced_to_fit():
    assert cleanup.effective_dpi(_page(A3), 300) == 300
    reduced = cleanup.effective_dpi(_page(A3), 600)
    assert 400 < reduced < 600
    w, h = A3[0] / 72 * reduced, A3[1] / 72 * reduced
    assert w * h <= cleanup.MAX_PIXELS


def test_600_dpi_keeps_the_page_size(tmp_path):
    src = tmp_path / "src.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=200, height=300)
    page.insert_text((20, 50), "hand written", fontsize=14)
    doc.save(str(src))
    doc.close()
    out = tmp_path / "out.pdf"
    res = cleanup.process_pdf(str(src), cleanup.Options(mode="gray", dpi=600), output_path=str(out))
    assert res.failed_pages == []
    result = pymupdf.open(str(out))
    assert result[0].rect.width == pytest.approx(200, abs=0.01)
    assert result[0].rect.height == pytest.approx(300, abs=0.01)
    # rendered at 600 dpi, not reduced: 200pt = 1666px
    assert result[0].get_images(full=True)[0][2] == 1667


def test_every_language_has_the_600_note():
    for lang in ("ko", "en", "ja", "zh-CN"):
        with open(os.path.join(ROOT, "lang", f"{lang}.json"), encoding="utf-8") as f:
            data = json.load(f)
        assert "600" in data["lbl_dpi_heavy"], lang
        assert "600" in data["cli_dpi"], lang
