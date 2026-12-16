# Regenerate app.ico / app-256.png (optional; requires Python 3 + Pillow).
# Run from the project root:  python tools\make_icon.py
from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# outer / inner rounded squares
d.rounded_rectangle((0, 0, S - 1, S - 1), radius=56, fill=(13, 42, 51, 255))
d.rounded_rectangle((18, 18, S - 19, S - 19), radius=42, fill=(19, 77, 84, 255))

# camera body, lens, viewfinder hump, gold accent
d.rounded_rectangle((62, 92, 194, 176), radius=18, outline=(226, 250, 244, 255), width=7)
d.ellipse((104, 112, 152, 160), outline=(226, 250, 244, 255), width=7)
d.rounded_rectangle((84, 74, 132, 96), radius=8, fill=(226, 250, 244, 255))
d.ellipse((176, 104, 190, 118), fill=(232, 176, 75, 255))

img.save("app-256.png")
img.save("app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("wrote app.ico and app-256.png")
