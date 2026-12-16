"""アイコンを作る。タブ用は青の「M」、ホーム画面用は3色の「MSE」（九工大ロゴの色）。python3 icons/mk.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).resolve().parent
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BLUE, PINK, GREEN = '#3db8eb', '#e25e9d', '#aacc03'

def letters(n, text, cols, width_frac, bg):
    s = 4 * n
    im = Image.new('RGBA', (s, s), bg)
    d = ImageDraw.Draw(im)
    size = s
    while True:   # 文字列の幅が width_frac に収まる大きさを探す
        f = ImageFont.truetype(FONT, size, index=0)
        x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
        if x1 - x0 <= s * width_frac: break
        size -= 4
    x, y = (s - (x1 - x0)) / 2 - x0, (s - (y1 - y0)) / 2 - y0
    for ch, c in zip(text, cols):
        d.text((x, y), ch, font=f, fill=c)
        x += d.textlength(ch, font=f)
    return im.resize((n, n), Image.LANCZOS)

home = lambda n: letters(n, 'MSE', (BLUE, PINK, GREEN), 0.72, '#ffffff')
tab = lambda n: letters(n, 'M', (BLUE,), 0.96, (0, 0, 0, 0))
home(512).save(D / 'icon-512.png')
home(192).save(D / 'icon-192.png')
home(180).convert('RGB').save(D / 'apple-touch-icon.png')
tab(32).save(D / 'favicon-32.png')
tab(48).save(D / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
