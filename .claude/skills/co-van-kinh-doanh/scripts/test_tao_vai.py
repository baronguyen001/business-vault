"""python -m pytest .claude/skills/co-van-kinh-doanh/scripts -q"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import tao_vai as t

KIEM = {tep: t.doc_thi_truong(tep, han, ten, date(2026, 12, 29))[1] for tep, han, ten in t.THI_TRUONG}


@pytest.mark.parametrize('vai', t.VAI)
@pytest.mark.parametrize('viec', t.VIEC)
def test_moi_vai_moi_viec(vai, viec, tmp_path):
    chu = t.tao([vai], viec, max(KIEM.values()), tmp_path)
    assert f'## Việc lần này: {viec}' in chu and '## Bẫy' in chu and '## Mốc' in chu


def test_han_kiem_rieng_tung_loai(tmp_path):
    def bao(nay):
        return [d for d in t.tao(['tai-chinh'], 'mo-shop', nay, tmp_path).splitlines() if d.startswith('CẦN KIỂM LẠI')]
    gia, quy = KIEM['_gia-ca.md'], KIEM['_quy-dinh.md']
    assert not any('giá và phí' in d for d in bao(gia + timedelta(14)))
    assert any('giá và phí' in d for d in bao(gia + timedelta(15)))
    assert not any('quy định' in d for d in bao(quy + timedelta(30)))
    assert any('quy định' in d for d in bao(quy + timedelta(31)))


def test_moc_bo_ngay_qua_va_sap_xep():
    chu = '- 2027-02-06: Tết\n- 2027-01-01: lương\n- 2028-01-01: xa'
    assert t.moc_toi(chu, date(2027, 1, 1)) == ['- 01/01/2027 (còn 0 ngày): lương', '- 06/02/2027 (còn 36 ngày): Tết']
    assert t.moc_toi(chu, date(2027, 1, 2)) == ['- 06/02/2027 (còn 35 ngày): Tết']


def test_rang_buoc_va_gop_y(tmp_path):
    assert 'CẢNH BÁO: không đọc được' in t.tao(['mat-bang'], 'ke-hoach', date(2026, 12, 29), tmp_path)
    (tmp_path / 'my-notes').mkdir()
    (tmp_path / 'my-notes/rang-buoc.md').write_text('TRAN-VON', encoding='utf-8')
    (tmp_path / 'my-notes/gop-y-vai.md').write_text('GOP-Y', encoding='utf-8')
    chu = t.tao(['mat-bang'], 'ke-hoach', date(2026, 12, 29), tmp_path)
    assert 'TRAN-VON' in chu and 'GOP-Y' in chu and 'CẢNH BÁO' not in chu


def test_skill_md_chi_goi_vai_co_that():
    bang = [d for d in (t.GOC.parent / 'SKILL.md').read_text(encoding='utf-8').splitlines() if d.startswith('| `')]
    goi = {x for d in bang for x in re.findall(r'`([a-z-]+)`', d)} - set(t.VIEC)
    assert goi == set(t.VAI)
