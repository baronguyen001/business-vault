"""In brief cho một hoặc vài vai cố vấn, kèm bối cảnh tại thời điểm chạy.

python -X utf8 tao_vai.py ban-tren-san tai-chinh --viec mo-shop [--out .work/brief.md] [--ngay 2027-01-15]
Vai đầu là vai chính, các vai sau là vai soát.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

GOC = Path(__file__).resolve().parents[1] / 'vai'
DU_AN = Path(__file__).resolve().parents[4]
VAI = sorted(p.stem for p in GOC.glob('*.md') if not p.stem.startswith('_'))
VIEC = ('cham-co-hoi', 'mo-shop', 'rut-bai-hoc', 'ke-hoach')
THI_TRUONG = (('_quy-dinh.md', 30, 'quy định'), ('_gia-ca.md', 14, 'giá và phí'))


def muc(chu, ten):
    """Lấy phần '## ten'."""
    for doan in chu.split('\n## ')[1:]:
        dau, _, than = doan.partition('\n')
        if dau.strip() == ten:
            return than.strip()
    raise KeyError(ten)


def doc_thi_truong(tep, han, ten, nay):
    """Trả (nội dung, ngày kiểm, cảnh báo hoặc None)."""
    dau, _, than = (GOC / tep).read_text(encoding='utf-8').partition('\n')
    kiem = date.fromisoformat(dau.split(':', 1)[1].strip())
    tre = (nay - kiem).days
    bao = None
    if tre > han:
        bao = (f'CẦN KIỂM LẠI: phần {ten} kiểm lần cuối {kiem:%d/%m/%Y}, đã {tre} ngày (hạn {han}). '
               f'Tra lại nguồn và sửa vai/{tep} trước khi dùng số.')
    return than.strip(), kiem, bao


def moc_toi(chu, nay, so_ngay=120):
    ra = []
    for d, c in re.findall(r'^- (\d{4}-\d\d-\d\d): (.+)$', chu, re.M):
        d = date.fromisoformat(d)
        if 0 <= (d - nay).days <= so_ngay:
            ra.append((d, c))
    return [f'- {d:%d/%m/%Y} (còn {(d - nay).days} ngày): {c}' for d, c in sorted(ra)]


def rieng(du_an, tep):
    p = du_an / 'my-notes' / tep
    return p.read_text(encoding='utf-8').strip() if p.exists() else None


def tao(vai, viec, nay, du_an=DU_AN):
    cach = (GOC / '_cach-lam.md').read_text(encoding='utf-8')
    p = ['Làm việc theo các vai dưới đây. Vai là góc nhìn chuyên môn, không phải người thật: không ký tên, không kể kinh nghiệm bịa.', '']
    for i, v in enumerate(vai):
        p += [f'<!-- {"vai chính" if i == 0 else "vai soát"} -->', (GOC / f'{v}.md').read_text(encoding='utf-8').strip(), '']
    phan = [(*doc_thi_truong(*t, nay), t[2]) for t in THI_TRUONG]
    moc = moc_toi(phan[0][0], nay)
    p += ['# Bối cảnh lúc này', f'- Hôm nay {nay:%d/%m/%Y}, thị trường chính: Hà Nội. Đường dẫn tính từ `E:/business`.', '',
          '## Mốc sắp tới (120 ngày)', *(moc or ['- Chưa có mốc nào; bổ sung mục "Mốc ngày" trong vai/_quy-dinh.md.']), '']
    rb = rieng(du_an, 'rang-buoc.md')
    p += [rb or 'CẢNH BÁO: không đọc được `my-notes/rang-buoc.md`, hỏi chủ dự án trần vốn và quỹ giờ.', '']
    gy = rieng(du_an, 'gop-y-vai.md')
    if gy:
        p += [gy, '']
    for than, kiem, bao, _ in phan:
        p += ([bao, ''] if bao else []) + [f'(Kiểm ngày {kiem:%d/%m/%Y})', than, '']
    p += ['# Cách làm', muc(cach, 'chung'), '', f'## Việc lần này: {viec}', muc(cach, viec)]
    return '\n'.join(p) + '\n'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = argparse.ArgumentParser()
    a.add_argument('vai', nargs='+', choices=VAI)
    a.add_argument('--viec', choices=VIEC, required=True)
    a.add_argument('--ngay', type=date.fromisoformat, default=None)
    a.add_argument('--out', type=Path)
    x = a.parse_args()
    chu = tao(list(dict.fromkeys(x.vai)), x.viec, x.ngay or date.today())
    if x.out:
        x.out.write_text(chu, encoding='utf-8')
        print(x.out)
        for d in chu.splitlines():
            if d.startswith(('CẦN KIỂM LẠI', 'CẢNH BÁO')):
                print(d)
    else:
        print(chu)
