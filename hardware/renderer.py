""" Handles rendering of all UIs """
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib.font_manager as fm

WIDTH = 240
HEIGHT = 240
COLOR_BLACK = (0, 0, 0)
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY = (100, 255, 100)
BTN_COLOR = (60, 60, 60)
BTN_SELECTED_COLOR = (140, 35, 35)
FONT_PATH = fm.findfont(fm.FontProperties())

font = ImageFont.truetype(FONT_PATH, 16)
small_font = ImageFont.truetype(FONT_PATH, 12)
large_font = ImageFont.truetype(FONT_PATH, 24)

COLOR_STATUS_OK = (0, 200, 0)
COLOR_STATUS_BAD = (220, 0, 0)
STATUS_DOT_RADIUS = 5
STATUS_DOT_MARGIN = 2

# Callable returning True when the imaging camera is connected (set by UIManager). None hides the dot.
status_provider = None

def draw_status_dot(img: Image.Image):
    """ Imaging camera connection indicator: green = connected, red = disconnected (top-right corner). """
    if status_provider is None:
        return
    try:
        connected = bool(status_provider())
    except Exception:
        connected = False
    draw = ImageDraw.Draw(img)
    r, m = STATUS_DOT_RADIUS, STATUS_DOT_MARGIN
    box = [WIDTH - m - 2 * r, m, WIDTH - m, m + 2 * r]
    draw.ellipse(box, fill=COLOR_STATUS_OK if connected else COLOR_STATUS_BAD, outline=COLOR_BLACK)

COLOR_FEEDBACK_WARNING = (230, 160, 0)
COLOR_FEEDBACK_ERROR = (220, 0, 0)
FEEDBACK_STRIP_HEIGHT = 18

# Callable returning the current image feedback (object with .id, .message, .severity). None hides the strip.
feedback_provider = None

def draw_feedback_strip(img: Image.Image):
    """ One-line image-feedback warning along the bottom edge; drawn only while a warning is active. """
    if feedback_provider is None:
        return
    try:
        fb = feedback_provider()
        if fb is None or fb.id == "ok":
            return
        message, severity = str(fb.message), fb.severity
    except Exception:
        return
    draw = ImageDraw.Draw(img)
    top = HEIGHT - FEEDBACK_STRIP_HEIGHT
    fill = COLOR_FEEDBACK_ERROR if severity == "error" else COLOR_FEEDBACK_WARNING
    draw.rectangle([0, top, WIDTH, HEIGHT], fill=fill)
    draw.text((4, top + 2), message, font=small_font, fill=COLOR_BLACK if severity != "error" else COLOR_WHITE)

def _transform(img): # match orientation of the physical screen # TODO: implement at other layer?
    draw_feedback_strip(img)
    draw_status_dot(img)
    return img.rotate(-90)

def render_image_with_caption(image: Image.Image, top_caption: str, bot_caption: str = "") -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    draw = ImageDraw.Draw(img)
    img.paste(image, (0, 0))

    draw.text((1, 0), top_caption, font=font, fill=COLOR_GRAY)
    draw.text((1, HEIGHT - 20), bot_caption, font=font, fill=COLOR_GRAY)
    return _transform(img)

def render_menu(question: str, buttons: list, selected_idx: int, has_back: bool = False) -> Image.Image:
    btn_height = 36
    btn_margin = 8
    header_height = 50

    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    draw = ImageDraw.Draw(img)
            
    if has_back:
        back_rect = [10, 10, 70, 40]
        color = BTN_SELECTED_COLOR if selected_idx == 0 else BTN_COLOR
        draw.rounded_rectangle(back_rect, radius=8, fill=color)
        draw.text((20, 18), "< Back", font=small_font, fill=COLOR_WHITE)
    
    # Draw question - always at the top
    draw.text((120 if has_back else 10, 10), question, font=large_font, fill=COLOR_WHITE)
    
    # Calculate visible buttons based on selected index
    buttons_per_page = (HEIGHT - header_height) // (btn_height + btn_margin)
    start_idx = 0
    
    # Calculate which page of buttons to show based on the selected index
    if len(buttons) > buttons_per_page:
        page_number = selected_idx // buttons_per_page
        start_idx = page_number * buttons_per_page
    
    # Draw visible buttons
    y = header_height
    for i in range(min(buttons_per_page, len(buttons) - start_idx)):
        idx = i + start_idx + (1 if has_back else 0)
        label = buttons[idx - (1 if has_back else 0)]
        
        rect = [20, y, WIDTH-20, y+btn_height]
        color = BTN_SELECTED_COLOR if idx == selected_idx else BTN_COLOR
        draw.rounded_rectangle(rect, radius=8, fill=color)
        
        bbox = draw.textbbox((0, 0), str(label), font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((WIDTH//2 - w//2, y + (btn_height-h)//2), str(label),  
                font=font, fill=COLOR_WHITE)
        
        y += btn_height + btn_margin
    
    # Draw scroll indicators if needed
    if len(buttons) > buttons_per_page:
        current_page = selected_idx // buttons_per_page
        total_pages = (len(buttons) + buttons_per_page - 1) // buttons_per_page
        
        # Show page indicator
        page_text = f"{current_page + 1}/{total_pages}"
        bbox = draw.textbbox((0, 0), page_text, font=small_font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((WIDTH - w - 2 - 2 * (STATUS_DOT_RADIUS + STATUS_DOT_MARGIN), 2), page_text, font=small_font, fill=COLOR_WHITE)
        
        # Up arrow if not on first page
        if current_page > 0:
            draw.text((WIDTH - 30, header_height), "▲", font=font, fill=COLOR_WHITE)
        
        # Down arrow if not on last page
        if current_page < total_pages - 1:
            draw.text((WIDTH - 30, HEIGHT - 30), "▼", font=font, fill=COLOR_WHITE)
    
    return _transform(img)

def render_settings(fields: dict, selected_idx: int) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    draw = ImageDraw.Draw(img)
    
    # Draw back button
    back_rect = [10, 10, 70, 40]
    color = BTN_SELECTED_COLOR if selected_idx == 0 else BTN_COLOR
    draw.rounded_rectangle(back_rect, radius=8, fill=color)
    draw.text((20, 18), "< Back", font=small_font, fill=COLOR_WHITE)
    
    y = 60
    btn_height = 36
    btn_margin = 10
    
    for idx, (name, value) in enumerate(fields.items(), start=1):
        rect = [20, y, WIDTH-20, y+btn_height]
        color = BTN_SELECTED_COLOR if idx == selected_idx else BTN_COLOR
        draw.rounded_rectangle(rect, radius=8, fill=color)
        
        field_text = f"{name}: {value}"
        bbox = draw.textbbox((0, 0), field_text, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        text_x = WIDTH//2 - w//2
        text_y = y + (btn_height-h)//2
        draw.text((text_x, text_y), field_text, font=font, fill=COLOR_WHITE)
        
        if idx == selected_idx: # Arrows
            if float(value) > 1:
                draw.text((20, text_y), "←", font=font, fill=COLOR_WHITE)
            if float(value) < 10000:
                draw.text((WIDTH - 30, text_y), "→", font=font, fill=COLOR_WHITE)

        y += btn_height + btn_margin
        
    return _transform(img)

def render_many_text(texts: list) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    draw = ImageDraw.Draw(img)
    
    y = 10
    for text in texts:
        bbox = draw.textbbox((0, 0), text, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((WIDTH//2 - w//2, y), text, font=font, fill=COLOR_WHITE)
        y += h + 5
    
    return _transform(img)

def wrap_text(text: str, max_width: int = WIDTH - 24) -> list:
    """ Split text into lines that fit `render_button_panel`, breaking long words """
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if small_font.getlength(candidate) <= max_width:
            line = candidate
            continue
        if line:
            lines.append(line)
        while small_font.getlength(word) > max_width:
            cut = next(n for n in range(len(word) - 1, 0, -1) if small_font.getlength(word[:n]) <= max_width)
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    return lines + [line] if line else lines


def render_button_panel(title: str, buttons: list, selected_idx: int, lines: list) -> Image.Image:
    """ Title, up to three rows of buttons (index 0 is "< Back") and up to eight status lines underneath. """
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((10, 6, 70, 34), radius=8, fill=BTN_SELECTED_COLOR if selected_idx == 0 else BTN_COLOR)
    draw.text((40, 20), "< Back", font=small_font, fill=COLOR_WHITE, anchor="mm")
    draw.text((85, 20), title, font=large_font, fill=COLOR_WHITE, anchor="lm")

    y = 41
    for idx, label in enumerate(buttons, start=1):
        draw.rounded_rectangle((12, y, WIDTH - 12, y + 24), radius=7, fill=BTN_SELECTED_COLOR if idx == selected_idx else BTN_COLOR)
        draw.text((WIDTH // 2, y + 12), str(label), font=font, fill=COLOR_WHITE, anchor="mm")
        y += 28

    for text in lines:
        draw.text((12, y), text, font=small_font, fill=COLOR_WHITE)
        y += 14

    return _transform(img)


# ---------- imaging guide ----------
GUIDE_BOX = (0, 18, WIDTH, 182)            # left, top, right, bottom of the graphic
GUIDE_CENTER = (WIDTH // 2, 100)
GUIDE_RADII = (5.0, 1.5, 0.5, 0.25)        # degrees from center to top edge; the last step is the field itself
GUIDE_RADIUS_PX = 78
COLOR_MARKER = (0, 220, 255)
COLOR_APPROXIMATE = (230, 160, 0)
COLOR_OLD = (130, 130, 130)
COLOR_BAD_TEXT = (255, 90, 90)


def guide_step(distance: float, field_radius: float, current: int = None) -> int:
    """ Zoom step for a target this far away (degrees). Steps overlap, so the view doesn't flicker between two. """
    radii = (*GUIDE_RADII, field_radius)
    step = 0 if current is None else current
    while step > 0 and distance > radii[step]:
        step -= 1
    while step < len(radii) - 1 and distance < 0.8 * radii[step + 1]:
        step += 1
    return step


def guide_scale(step: int, corners) -> float:
    """ Pixels per degree. corners: the field's outline relative to its center, degrees (right, up) """
    if step < len(GUIDE_RADII):
        return GUIDE_RADIUS_PX / GUIDE_RADII[step]
    return min((WIDTH / 2 - 2) / max(abs(x) for x, _ in corners), 80 / max(abs(y) for _, y in corners))


def guide_marker(right: float, up: float, scale: float):
    """ (x, y, inside) of the target in the graphic; outside it, the point on the edge in its direction """
    dx, dy = right * scale, -up * scale
    limit_x, limit_y = WIDTH / 2 - 10, (GUIDE_BOX[3] - GUIDE_BOX[1]) / 2 - 10
    over = max(abs(dx) / limit_x, abs(dy) / limit_y)
    if over <= 1:
        return GUIDE_CENTER[0] + dx, GUIDE_CENTER[1] + dy, True
    return GUIDE_CENTER[0] + dx / over, GUIDE_CENTER[1] + dy / over, False


def angle_text(degrees: float) -> str:
    degrees = abs(degrees)
    return f"{degrees:.1f}\N{DEGREE SIGN}" if round(degrees * 60, 1) >= 60 else f"{degrees * 60:.1f}'"


def fit_text(text: str, width: int, text_font=None) -> str:
    text_font = text_font or small_font
    if text_font.getlength(text) <= width:
        return text
    while text and text_font.getlength(text + "..") > width:
        text = text[:-1]
    return text.rstrip() + ".."


def _triangle(draw, x, y, angle_deg, size, fill):
    """ Arrowhead centered on (x, y); 0 = right, 90 = up """
    points = []
    for a, r in ((0, 1.0), (140, 0.95), (220, 0.95)):
        t = math.radians(angle_deg + a)
        points.append((x + size * r * math.cos(t), y - size * r * math.sin(t)))
    draw.polygon(points, fill=fill)


def _draw_live_image(img: Image.Image, image: np.ndarray, to_guide, scale: float):
    """ The camera's picture inside the field outline. to_guide(u, v): (right, up) for u, v = -1..1 on the sensor """
    h, w = image.shape
    source = np.float32([[0, 0], [w, 0], [0, h]])
    target = np.float32([[GUIDE_CENTER[0] + x * scale, GUIDE_CENTER[1] - y * scale]
                         for x, y in (to_guide(-1, 1), to_guide(1, 1), to_guide(-1, -1))])
    # pixel centers instead of corners
    source, target = source - 0.5, target - 0.5
    shrink = scale * math.dist(to_guide(-1, 0), to_guide(1, 0)) / w
    move = cv2.getAffineTransform(source, target)
    if shrink < 0.5:   # keep small stars visible when the picture is drawn small
        k = int(1 / shrink)
        image = cv2.dilate(image, np.ones((k, k), np.uint8))
    canvas = cv2.warpAffine(image, move, (WIDTH, HEIGHT), flags=cv2.INTER_LINEAR)
    box = GUIDE_BOX
    part = canvas[box[1]:box[3], box[0]:box[2]]
    img.paste(Image.fromarray(part).convert("RGB"), (box[0], box[1]))


def render_guide(title: str, title_right: str, title_right_bad: bool, preview, to_guide, target, step: int,
                 colors, notes, directions: str, setting: str, message: str, warning: bool = False) -> Image.Image:
    """
    Imaging screen: live picture inside the field outline, target marker and directions.
    preview: grayscale array or None; to_guide(u, v): sensor position (-1..1) -> degrees (right, up);
    target: (right, up) in degrees or None; colors: (outline, marker);
    notes: texts in the corners (top left lines, top right, bottom left, bottom right);
    directions: text shown instead of arrows ("" = arrows for `target`);
    warning: the feedback strip covers the bottom line, so the message moves into the picture
    """
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    corners = [to_guide(u, v) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    scale = guide_scale(step, corners)
    if preview is not None:
        _draw_live_image(img, preview, to_guide, scale)
    draw = ImageDraw.Draw(img)
    cx, cy = GUIDE_CENTER
    outline, marker = colors
    points = [(cx + x * scale, cy - y * scale) for x, y in corners]
    draw.line(points + points[:1], fill=outline, width=1)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        draw.line((cx + 3 * dx, cy + 3 * dy, cx + 8 * dx, cy + 8 * dy), fill=outline)

    if target is not None:
        x, y, inside = guide_marker(*target, scale)
        if inside:
            draw.ellipse((x - 9, y - 9, x + 9, y + 9), outline=marker, width=2)
        else:
            angle = math.degrees(math.atan2(target[1], target[0]))
            draw.line((cx + 0.3 * (x - cx), cy + 0.3 * (y - cy), x, y), fill=marker, width=3)
            _triangle(draw, x, y, angle, 10, marker)

    def note(x, y, text, anchor):
        draw.text((x, y), text, font=small_font, fill=COLOR_WHITE, anchor=anchor, stroke_width=1, stroke_fill=COLOR_BLACK)
    top_left, top_right, bottom_left, bottom_right = notes
    for i, line in enumerate(top_left):
        note(3, 20 + 14 * i, line, "la")
    note(WIDTH - 3, 20, top_right, "ra")
    if warning:
        note(WIDTH // 2, 164, fit_text(message, WIDTH - 6), "md")
    note(3, 180, bottom_left, "ld")
    note(WIDTH - 3, 180, bottom_right, "rd")

    right_edge = WIDTH - 2 * (STATUS_DOT_RADIUS + STATUS_DOT_MARGIN) - 2
    right_width = small_font.getlength(title_right)
    draw.rectangle((0, 0, WIDTH, 17), fill=COLOR_BLACK)
    draw.text((right_edge, 2), title_right, font=small_font, anchor="ra", fill=COLOR_BAD_TEXT if title_right_bad else COLOR_GRAY)
    draw.text((3, 2), fit_text(title, int(right_edge - right_width - 10)), font=small_font, fill=COLOR_WHITE)

    draw.rectangle((0, 182, WIDTH, HEIGHT), fill=COLOR_BLACK)
    if directions:
        draw.text((WIDTH // 2, 192), directions, font=font, fill=marker, anchor="mm")
    elif target is not None:
        _draw_directions(draw, target, marker)
    draw.rounded_rectangle((3, 203, WIDTH - 4, 219), radius=5, fill=BTN_SELECTED_COLOR)
    draw.text((WIDTH // 2, 211), fit_text(f"<  {setting}  >", WIDTH - 12), font=small_font, fill=COLOR_WHITE, anchor="mm")
    if not warning:
        draw.text((WIDTH // 2, 230), fit_text(message, WIDTH - 6), font=small_font, fill=COLOR_WHITE, anchor="mm")
    return _transform(img)


def significant(part: float, distance: float) -> bool:
    """ Is this part of the way worth showing? """
    return abs(part) >= max(0.5 / 60, 0.05 * distance)


def _draw_directions(draw, target, color):
    right, up = target
    distance = math.hypot(right, up)
    items = []
    if significant(up, distance):
        items.append((90 if up > 0 else 270, angle_text(up)))
    if significant(right, distance):
        items.append((0 if right > 0 else 180, angle_text(right)))
    x = 14
    for angle, text in items:
        _triangle(draw, x, 192, angle, 8, color)
        draw.text((x + 13, 192), text, font=font, fill=COLOR_WHITE, anchor="lm")
        x += 86
    draw.text((WIDTH - 4, 192), f"{angle_text(distance)} off", font=small_font, fill=COLOR_GRAY, anchor="rm")


def render_capture(image: np.ndarray, title: str, lines: list) -> Image.Image:
    """ A captured picture across the full width of the screen """
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BLACK)
    height = round(WIDTH * image.shape[0] / image.shape[1])
    img.paste(Image.fromarray(image).resize((WIDTH, height)).convert("RGB"), (0, 28))
    draw = ImageDraw.Draw(img)
    draw.text((4, 5), fit_text(title, WIDTH - 24, font), font=font, fill=COLOR_WHITE)
    for i, line in enumerate(lines):
        draw.text((4, 34 + height + 16 * i), line, font=small_font, fill=COLOR_WHITE)
    return _transform(img)
