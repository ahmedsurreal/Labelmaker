import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageDraw, ImageFont, ImageChops
import qrcode
import os
import textwrap

# ---- Fixed parameters ----
TARGET_WIDTH = 106     # printer width in px
PAD_TB = 10            # top/bottom padding
CUT_GAP = 20           # space between labels in continuous mode
QR_VERSION = 4         # 33x33 modules
ERROR_CORRECTION = qrcode.constants.ERROR_CORRECT_H
ID_TEXT_SIZE = 17      # fixed font size for legibility (optimized for 180dpi)
MIN_FONT_SIZE = 13     # minimum readable font size
LINE_SPACING = 2       # minimal spacing between wrapped lines

import sys
import os
from PIL import ImageFont

def resource_path(relative_path):
    """
    Get absolute path to resource, works for dev and PyInstaller.
    """
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

def load_truetype(size):
    font_path = resource_path(os.path.join("fonts", "DejaVuSans.ttf"))

    if not os.path.exists(font_path):
        raise RuntimeError(f"Required font not found: {font_path}")

    return ImageFont.truetype(font_path, size)


def crop_whitespace(img):
    bg = Image.new(img.mode, img.size, "white")
    diff = ImageChops.difference(img, bg)
    bbox = diff.getbbox()
    return img.crop(bbox) if bbox else img

"""def draw_bold_text(draw, xy, text, font, fill="black", weight=1):
    x, y = xy
    for dx in range(-weight, weight + 1):
        for dy in range(-weight, weight + 1):
            if dx == 0 and dy == 0:
                continue
            draw.text((x + dx, y + dy), text, fill=fill, font=font)
    draw.text((x, y), text, fill=fill, font=font)
    """

def draw_bold_text(draw, xy, text, font, fill="black", weight=None):
    x, y = xy
    draw.text((x, y), text, fill=fill, font=font)
    draw.text((x + 1, y), text, fill=fill, font=font)

def get_text_size(draw, text, font):
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        return bbox[2] - bbox[0], bbox[3] - bbox[1]
    except Exception:
        return draw.textsize(text, font=font)

def wrap_text(text, draw, font, max_width):
    """Word-wrap text to fit the label width."""
    lines = []
    words = text.split()
    if len(words) == 1:  # no spaces — wrap by character length
        for i in range(1, len(text) + 1):
            test_line = text[:i]
            w, _ = get_text_size(draw, test_line, font)
            if w > max_width:
                lines.append(text[:i - 1])
                return lines + wrap_text(text[i - 1:], draw, font, max_width)
        lines.append(text)
        return lines

    current_line = ""
    for word in words:
        test_line = current_line + " " + word if current_line else word
        w, _ = get_text_size(draw, test_line, font)
        if w <= max_width:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)
    return lines

def generate_labels():
    if not file_path.get():
        messagebox.showerror("Error", "Please select a text file first.")
        return

    try:
        with open(file_path.get(), "r") as f:
            ids = [line.strip() for line in f if line.strip()]
    except Exception as e:
        messagebox.showerror("Error", f"Failed to read file: {e}")
        return

    include_text_in_qr = var_text_in_qr.get()
    include_id_below = var_id_below.get()
    output_mode = output_choice.get()
    center_text = entry_center_text.get().strip()

    input_filename = os.path.splitext(os.path.basename(file_path.get()))[0]
    out_dir = os.path.join(os.getcwd(), "output_labels")
    os.makedirs(out_dir, exist_ok=True)

    labels = []

    for idx, code in enumerate(ids):
        # --- Generate fixed Version-4 QR ---
        qr = qrcode.QRCode(
            version=QR_VERSION,
            error_correction=ERROR_CORRECTION,
            box_size=3,
            border=1
        )
        qr.add_data(code)
        qr.make(fit=False)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        qr_img = crop_whitespace(qr_img)

        # --- Scale QR to 106px width safely ---
        scale_factor = TARGET_WIDTH // qr_img.width
        if scale_factor < 1:
            scale_factor = 1
        scaled_w = qr_img.width * scale_factor
        scaled_h = qr_img.height * scale_factor
        qr_scaled = qr_img.resize((scaled_w, scaled_h), Image.NEAREST)

        # --- Create centered canvas ---
        qr_canvas = Image.new("RGB", (TARGET_WIDTH, scaled_h + 2 * PAD_TB), "white")
        x_offset = (TARGET_WIDTH - scaled_w) // 2
        qr_canvas.paste(qr_scaled, (x_offset, PAD_TB))
        label_img = qr_canvas

        # --- Embed center text ---
        if include_text_in_qr and center_text:
            draw = ImageDraw.Draw(label_img)
            font_in = ImageFont.load_default()
            text_w, text_h = get_text_size(draw, center_text, font_in)
            x = (TARGET_WIDTH - text_w) // 2
            y = PAD_TB + (scaled_h - text_h) // 2
            draw.rectangle([(x - 3, y - 2), (x + text_w + 3, y + text_h + 2)], fill="white")
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (0, 0)]:
                draw.text((x + dx, y + dy), center_text, fill="black", font=font_in)

        # --- Add wrapped ID text below QR ---
        if include_id_below:
            font = load_truetype(ID_TEXT_SIZE)
            draw = ImageDraw.Draw(label_img)
            lines = wrap_text(code, draw, font, TARGET_WIDTH)
            ascent, descent = font.getmetrics()
            line_height = ascent + descent
            block_height = len(lines) * (line_height + LINE_SPACING)
            new_h = label_img.height + block_height + 6
            combined = Image.new("RGB", (TARGET_WIDTH, new_h), "white")
            combined.paste(label_img, (0, 0))
            draw = ImageDraw.Draw(combined)
            y_cursor = label_img.height + 4
            for line in lines:
                text_w, _ = get_text_size(draw, line, font)
                text_x = (TARGET_WIDTH - text_w) // 2
                draw_bold_text(
                    draw,
                    (text_x, y_cursor),
                    line,
                    font,
                    fill="black",
                    weight=1  # increase to 2 if printer is very light
                )
                y_cursor += line_height + LINE_SPACING
            label_img = combined

        labels.append(label_img)
        if output_mode == "individual":
            label_img.save(os.path.join(out_dir, f"{input_filename}_label_{idx + 1}.png"))

    # --- Continuous strip ---
    if output_mode == "continuous" and labels:
        total_height = sum(img.height for img in labels) + CUT_GAP * (len(labels) - 1)
        strip = Image.new("RGB", (TARGET_WIDTH, total_height), "white")
        y_off = 0
        for img in labels:
            strip.paste(img, (0, y_off))
            y_off += img.height + CUT_GAP
        strip.save(os.path.join(out_dir, f"{input_filename}_continuous.png"))

    messagebox.showinfo(
        "Done",
        f"{'Continuous label' if output_mode=='continuous' else 'Individual labels'} generated in:\n{out_dir}"
    )

def select_file():
    path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt")])
    if path:
        file_path.set(path)
        btn_generate.config(state="normal")

# ---------------- UI ----------------
root = tk.Tk()
root.title("LabelMaker Pro")

frame_file = tk.Frame(root)
frame_file.pack(pady=10)
tk.Label(frame_file, text="Select ID file:").pack(side="left")
file_path = tk.StringVar()
tk.Entry(frame_file, textvariable=file_path, width=40).pack(side="left", padx=5)
tk.Button(frame_file, text="Browse", command=select_file).pack(side="left")
tk.Label(root, text="Select a text file containing all IDs (each ID on a new line).", fg="gray").pack()

frame_options = tk.LabelFrame(root, text="Options", padx=10, pady=10)
frame_options.pack(padx=10, pady=5, fill="x")
var_text_in_qr = tk.BooleanVar(value=True)
tk.Checkbutton(frame_options, text="Include text in QR (center)", variable=var_text_in_qr).grid(row=0, column=0, sticky="w")
tk.Label(frame_options, text="Text:").grid(row=0, column=1, sticky="e")
entry_center_text = tk.Entry(frame_options, width=10)
entry_center_text.insert(0, "BG")
entry_center_text.grid(row=0, column=2)
var_id_below = tk.BooleanVar(value=True)
tk.Checkbutton(frame_options, text="Include ID below QR", variable=var_id_below).grid(row=1, column=0, sticky="w")

frame_output = tk.LabelFrame(root, text="Output", padx=10, pady=10)
frame_output.pack(padx=10, pady=5, fill="x")
output_choice = tk.StringVar(value="continuous")  # continuous by default
tk.Radiobutton(frame_output, text="Individual files", variable=output_choice, value="individual").grid(row=0, column=0, sticky="w")
tk.Radiobutton(frame_output, text="Single continuous strip (default)", variable=output_choice, value="continuous").grid(row=0, column=1, sticky="w")

btn_generate = tk.Button(root, text="Generate Labels", command=generate_labels, state="disabled", bg="green", fg="white")
btn_generate.pack(pady=15)

root.mainloop()
