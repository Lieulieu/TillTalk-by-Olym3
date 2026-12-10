"""Tạo mã QR trỏ tới trang TillTalk và tấm thẻ in A6 kèm hướng dẫn.

    agent\\.venv\\Scripts\\python scripts\\make_qr.py [https://tilltalk.olym3.com]

Ra: docs/tilltalk-v1/brand/qr/
  tilltalk-qr.svg / tilltalk-qr.png   mã QR (mức sửa lỗi H, có biểu tượng ở giữa)
  tilltalk-qr-card-a6.png             thẻ in A6 dọc (300 dpi): logo, mã QR, 3 bước dùng, nhắc gọi 115
"""
import sys
from pathlib import Path

import qrcode
import qrcode.image.svg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / 'docs' / 'tilltalk-v1' / 'brand'
FONTS = ROOT / 'docs' / 'tilltalk-v1' / 'source' / 'fonts'
OUT = BRAND / 'qr'
NAVY, TEAL, CORAL, CREAM, INK, SOS = '#0B2545', '#0E8C8A', '#FF7A59', '#FAF8F2', '#14233A', '#C62828'


def make_qr(url):
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=20, border=2)
    q.add_data(url)
    q.make(fit=True)
    img = q.make_image(fill_color=NAVY, back_color='white').convert('RGBA')
    # biểu tượng ở giữa (≤ 20% cạnh, trong ngưỡng sửa lỗi mức H)
    logo = Image.open(BRAND / 'logo' / 'tilltalk-symbol-color.png').convert('RGBA')
    side = int(img.width * 0.2)
    logo.thumbnail((side, side), Image.LANCZOS)
    pad = Image.new('RGBA', (side + 24, side + 24), 'white')
    pad.paste(logo, ((pad.width - logo.width) // 2, (pad.height - logo.height) // 2), logo)
    img.paste(pad, ((img.width - pad.width) // 2, (img.height - pad.height) // 2))
    img.convert('RGB').save(OUT / 'tilltalk-qr.png', dpi=(300, 300))
    svg = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, error_correction=qrcode.constants.ERROR_CORRECT_M,
                      border=2)
    svg.save(OUT / 'tilltalk-qr.svg')
    return img.convert('RGB')


def font(name, size):
    return ImageFont.truetype(str(FONTS / f'{name}.ttf'), size)


def card(qr_img, url):
    W, H = 1240, 1748                                   # A6 ở 300 dpi
    c = Image.new('RGB', (W, H), CREAM)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 210], fill=NAVY)
    logo = Image.open(BRAND / 'logo' / 'tilltalk-logo-horizontal-reversed.png').convert('RGBA')
    logo.thumbnail((760, 150), Image.LANCZOS)
    c.paste(logo, ((W - logo.width) // 2, (210 - logo.height) // 2), logo)

    def center(y, text, f, fill):
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=fill)

    center(260, 'Hỏi đáp sức khỏe cộng đồng', font('Montserrat-800', 66), NAVY)
    center(350, 'Không cần cài đặt · Không cần đăng nhập', font('Montserrat-500', 40), TEAL)
    q = qr_img.resize((760, 760), Image.NEAREST)
    c.paste(q, ((W - 760) // 2, 430))
    center(1205, url.replace('https://', ''), font('Montserrat-700', 50), NAVY)

    steps = ['1. Mở camera, hướng vào mã QR', '2. Bấm nút "Bấm để nói" và hỏi', '3. Nghe hoặc đọc câu trả lời']
    f = font('Montserrat-600', 44)
    for i, s in enumerate(steps):
        d.text((150, 1300 + i * 70), s, font=f, fill=INK)
    d.rounded_rectangle([90, 1540, W - 90, 1680], radius=30, fill=SOS)
    center(1568, 'Cấp cứu: gọi ngay 115', font('Montserrat-800', 60), 'white')
    center(1700, 'Công cụ học tập, không thay thế bác sĩ.', font('Montserrat-500', 30), '#5A6475')
    c.save(OUT / 'tilltalk-qr-card-a6.png', dpi=(300, 300))


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else 'https://tilltalk.olym3.com'
    OUT.mkdir(parents=True, exist_ok=True)
    card(make_qr(url), url)
    print('QR ->', url, '·', OUT)


if __name__ == '__main__':
    main()
