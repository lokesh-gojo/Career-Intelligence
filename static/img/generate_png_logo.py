import os
from PIL import Image, ImageDraw, ImageFont

def create_brand_logo(output_path="web/static/img/logo.png", size=(512, 512)):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img = Image.new("RGBA", size, (8, 12, 20, 255))
    draw = ImageDraw.Draw(img)

    # Ambient Glow circles
    center = (256, 256)
    for r in range(240, 100, -10):
        alpha = int((240 - r) * 0.45)
        draw.ellipse([256 - r, 256 - r, 256 + r, 256 + r], fill=(6, 182, 212, alpha))

    # Outer Hexagon Points
    hex_points = [
        (256, 40), (436, 144), (436, 368), (256, 472), (76, 368), (76, 144)
    ]
    draw.polygon(hex_points, fill=(11, 19, 43, 240), outline=(6, 182, 212, 255), width=8)

    # Inner Dotted Hexagon
    inner_hex = [
        (256, 70), (410, 158), (410, 354), (256, 442), (102, 354), (102, 158)
    ]
    draw.polygon(inner_hex, fill=None, outline=(30, 41, 59, 200), width=3)

    # 4 Rising Analytics Bars with Gradient colors
    bars = [
        (145, 280, 181, 365, (16, 185, 129)),  # Emerald
        (200, 230, 236, 365, (14, 165, 233)),  # Sky
        (255, 180, 291, 365, (6, 182, 212)),   # Cyan
        (310, 130, 346, 365, (0, 242, 254))    # Neon Peak
    ]
    for x1, y1, x2, y2, color in bars:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=6, fill=color, outline=(255, 255, 255, 200), width=2)

    # Ascending Trajectory Vector Arrow
    curve_points = [
        (130, 320), (160, 290), (200, 255), (250, 210), (300, 160), (350, 115)
    ]
    for i in range(len(curve_points) - 1):
        draw.line([curve_points[i], curve_points[i+1]], fill=(255, 255, 255, 255), width=7)

    # Arrowhead
    draw.polygon([(370, 100), (335, 112), (355, 132)], fill=(255, 255, 255, 255))

    # Neural Data Nodes
    nodes = [
        (130, 320, (16, 185, 129)),
        (218, 245, (6, 182, 212)),
        (273, 190, (59, 130, 246)),
        (350, 115, (0, 242, 254))
    ]
    for x, y, col in nodes:
        draw.ellipse([x - 10, y - 10, x + 10, y + 10], fill=col, outline=(255, 255, 255, 255), width=3)

    # Save PNG
    img.save(output_path, "PNG")
    print(f"High-resolution PNG logo successfully created at: {output_path}")

if __name__ == "__main__":
    create_brand_logo()
