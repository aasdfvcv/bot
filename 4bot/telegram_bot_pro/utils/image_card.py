from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont
import io
import textwrap
from pathlib import Path


# Theme definitions for each subject
THEMES = {
    "kazakhstan_history": { "bg_color": (245, 222, 179), "header_color": (139, 69, 19) },
    "biology":            { "bg_color": (220, 248, 220), "header_color": (34, 139, 34) },
    "geography":          { "bg_color": (224, 255, 255), "header_color": (25, 25, 112) },
    "world_history":      { "bg_color": (255, 250, 240), "header_color": (160, 82, 45) },
    "math_literacy":      { "bg_color": (245, 245, 245), "header_color": (50, 50, 50) },
    "informatics":        { "bg_color": (230, 230, 250), "header_color": (72, 61, 139) },
    "chemistry":          { "bg_color": (255, 228, 225), "header_color": (199, 21, 133) },
}


# Updated image card generator: accepts text, optional subject_image, and optional subject code
# Returns BytesIO with PNG bytes

def generate_fact_card(text: str, subject_image: str | None = None, subject: str | None = None, width: int = 1024, height: int = 512) -> io.BytesIO:
    # Determine theme based on subject code
    theme = THEMES.get(subject, { "bg_color": (255, 255, 255), "header_color": (10, 10, 10) })
    bg_color = theme["bg_color"]
    header_color = theme["header_color"]

    # Load background image if subject_image is provided
    root = Path(__file__).resolve().parent.parent
    image_dir = root / "image"

    card = Image.new('RGB', (width, height), color=bg_color)
    draw = ImageDraw.Draw(card)

    # Draw left panel if subject_image is provided and exists
    if subject_image:
        img_path = image_dir / subject_image
        if img_path.exists():
            try:
                left = Image.open(img_path).convert('RGBA')
                left = left.resize((int(width * 0.35), height))
                card.paste(left, (0, 0), left)
            except Exception:
                pass

    # Draw text area on right side with padding
    padding = 40
    text_area_x = int(width * 0.38) if subject_image else padding
    text_area_w = width - text_area_x - padding

    # Load a font
    font = None
    tried = []
    try:
        font_path = image_dir / "DejaVuSans.ttf"
        tried.append(str(font_path))
        font = ImageFont.truetype(str(font_path), 36)
    except Exception:
        pass
    if font is None:
        try:
            tried.append('arial.ttf')
            font = ImageFont.truetype('arial.ttf', 36)
        except Exception:
            try:
                # Use module-level Path (imported at top) instead of re-importing inside the function
                arial_path = Path('C:/Windows/Fonts/arial.ttf')
                tried.append(str(arial_path))
                font = ImageFont.truetype(str(arial_path), 36)
            except Exception:
                tried.append('ImageFont.load_default()')
                font = ImageFont.load_default()

    # Header font: make slightly larger if possible
    try:
        header_font = ImageFont.truetype(getattr(font, 'path', str(font)), 42) if hasattr(font, 'path') else font
    except Exception:
        header_font = font

    # Draw a semi-transparent rectangle as background for text area
    rect_x0 = text_area_x - 10
    rect_y0 = padding - 10
    rect_x1 = width - padding + 10
    rect_y1 = height - padding + 10
    draw.rectangle([rect_x0, rect_y0, rect_x1, rect_y1], fill=(255, 255, 255, 200))

    # Draw header text "Факт" with drop shadow
    header_text = "Факт"
    # If subject provided, append subject title
    if subject:
        header_text += f" - {subject.replace('_', ' ').title()}"
    shadow_offset = 2
    # Draw shadow
    draw.text((text_area_x + shadow_offset, padding + shadow_offset), header_text, font=header_font, fill=(0, 0, 0))
    # Draw header
    draw.text((text_area_x, padding), header_text, font=header_font, fill=header_color)

    y = padding + 60

    # Wrap fact text to fit the text area width
    wrapped = textwrap.fill(text, width=40)
    lines = wrapped.split('\n')
    for line in lines:
        # Draw drop shadow for each line
        draw.text((text_area_x + shadow_offset, y + shadow_offset), line, font=font, fill=(100, 100, 100))
        draw.text((text_area_x, y), line, font=font, fill=(30, 30, 30))
        y += 40
        if y > rect_y1 - 20:
            break

    buf = io.BytesIO()
    card.save(buf, format='PNG')
    buf.seek(0)
    return buf

