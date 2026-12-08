import json
import os
import tkinter as tk
from tkinter import messagebox, ttk
from PIL import Image, ImageTk

CANVAS_W = 360
CANVAS_H = 640
GRID_STEP = 20
HANDLE_SIZE = 10
ASSETS_DIR = "assets"
CONFIG_FILE = "config.json"


class BreakTheEggEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("Break The Egg - Visual Layout Editor")
        self.root.geometry("1040x740")

        self.current_tab = "start_menu"
        self.grid_enabled = True
        self.snap_to_grid = False

        self.data = {
            "start_menu": [],
            "game": [],
            "pause_menu": []
        }

        self.tk_images = {}
        self.canvas_items = {}
        self.selected_idx = None
        self.drag_mode = None  # "move" or "resize"
        self.drag_data = {"x": 0, "y": 0}
        self.tab_buttons = {}

        self.load_config()
        self.build_ui()
        self.scan_assets()
        self.render_canvas()

    def normalize_items(self, raw_list):
        if not isinstance(raw_list, list):
            return []
        cleaned = []
        for entry in raw_list:
            if isinstance(entry, dict) and "path" in entry:
                cleaned.append({
                    "path": str(entry["path"]).replace("\\", "/"),
                    "x": float(entry.get("x", 0.5)),
                    "y": float(entry.get("y", 0.5)),
                    "w": float(entry.get("w", 0.25)),
                    "h": float(entry.get("h", 0.15)),
                })
        return cleaned

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        self.data["start_menu"] = self.normalize_items(loaded.get("start_menu", []))
                        self.data["game"] = self.normalize_items(loaded.get("game", []))
                        self.data["pause_menu"] = self.normalize_items(loaded.get("pause_menu", []))
            except Exception as e:
                print("Error loading config.json:", e)

    def save_config(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=4, ensure_ascii=False)
        messagebox.showinfo("Saved", f"Layout saved to {CONFIG_FILE}!")

    def build_ui(self):
        # Left panel - Assets list
        left = tk.Frame(self.root, width=280, bg="#252526")
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        tk.Label(
            left, text="ASSETS (.png)", bg="#252526", fg="#ffffff",
            font=("Arial", 11, "bold")
        ).pack(pady=(12, 6))

        self.asset_list = tk.Listbox(
            left, bg="#1e1e1e", fg="#4ec9b0", selectbackground="#094771",
            font=("Consolas", 9), activestyle="none"
        )
        self.asset_list.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        self.asset_list.bind("<Double-Button-1>", self.add_asset_to_canvas)

        tk.Button(
            left, text="+ Add to Canvas", command=self.add_asset_to_canvas,
            bg="#0e639c", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=4)

        tk.Button(
            left, text="Refresh Assets", command=self.scan_assets,
            bg="#3c3c3c", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=(0, 12))

        # Center panel - Tabs & Phone Canvas
        center = tk.Frame(self.root, bg="#181818")
        center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tabs_frame = tk.Frame(center, bg="#181818")
        tabs_frame.pack(pady=8)

        for tab_key, label_txt in [
            ("start_menu", "START MENU"),
            ("game", "GAME"),
            ("pause_menu", "PAUSE MENU"),
        ]:
            btn = tk.Button(
                tabs_frame, text=label_txt, width=13,
                command=lambda k=tab_key: self.switch_tab(k),
                relief=tk.FLAT, pady=5, font=("Arial", 9, "bold")
            )
            btn.pack(side=tk.LEFT, padx=4)
            self.tab_buttons[tab_key] = btn

        self.grid_btn = tk.Button(
            tabs_frame, text="Grid: ON", width=10,
            command=self.toggle_grid, relief=tk.FLAT, pady=5,
            bg="#2e7d32", fg="white", font=("Arial", 9, "bold")
        )
        self.grid_btn.pack(side=tk.LEFT, padx=(10, 2))

        self.snap_btn = tk.Button(
            tabs_frame, text="Snap: OFF", width=10,
            command=self.toggle_snap, relief=tk.FLAT, pady=5,
            bg="#3c3c3c", fg="white", font=("Arial", 9, "bold")
        )
        self.snap_btn.pack(side=tk.LEFT, padx=2)

        self.canvas = tk.Canvas(
            center, width=CANVAS_W, height=CANVAS_H,
            bg="#101010", highlightthickness=2, highlightbackground="#4ec9b0"
        )
        self.canvas.pack(pady=4)

        tk.Label(
            center,
            text="Drag = Move  |  Green Corner = Resize  |  Scroll = Resize  |  Del = Delete",
            bg="#181818", fg="#aaaaaa", font=("Arial", 9)
        ).pack(pady=4)

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.root.bind("<Delete>", self.delete_selected)

        # Right panel - Properties & Tools
        right = tk.Frame(self.root, width=280, bg="#252526")
        right.pack(side=tk.RIGHT, fill=tk.Y)
        right.pack_propagate(False)

        tk.Label(
            right, text="PROPERTIES", bg="#252526", fg="#ffffff",
            font=("Arial", 11, "bold")
        ).pack(pady=(12, 6))

        self.props_label = tk.Label(
            right, text="No element selected",
            bg="#252526", fg="#cccccc", justify=tk.LEFT, font=("Consolas", 9)
        )
        self.props_label.pack(pady=6, padx=10)

        tk.Button(
            right, text="Send Backward (Layer -)", command=self.send_backward,
            bg="#3c3c3c", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=3)

        tk.Button(
            right, text="Bring Forward (Layer +)", command=self.bring_forward,
            bg="#3c3c3c", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=3)

        tk.Button(
            right, text="Center Horizontally (X)", command=self.center_horizontal,
            bg="#3c3c3c", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=3)

        ttk.Separator(right, orient="horizontal").pack(fill=tk.X, pady=12, padx=10)

        tk.Label(
            right, text="EGG STAGES (1.png - 12.png)", bg="#252526",
            fg="#ffd700", font=("Arial", 9, "bold")
        ).pack()

        tk.Button(
            right, text="Sync All Eggs to Selected\n(same size & position)",
            command=self.sync_all_eggs, bg="#8a6d1b", fg="white", relief=tk.FLAT, pady=6
        ).pack(fill=tk.X, padx=10, pady=6)

        ttk.Separator(right, orient="horizontal").pack(fill=tk.X, pady=12, padx=10)

        tk.Button(
            right, text="Delete Selected (Del)", command=self.delete_selected,
            bg="#9e2a2b", fg="white", relief=tk.FLAT, pady=5
        ).pack(fill=tk.X, padx=10, pady=4)

        tk.Button(
            right, text="SAVE config.json", command=self.save_config,
            bg="#2e7d32", fg="white", font=("Arial", 10, "bold"), relief=tk.FLAT, pady=10
        ).pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=14)

        self.update_tabs()

    def toggle_grid(self):
        self.grid_enabled = not self.grid_enabled
        self.grid_btn.config(
            text=f"Grid: {'ON' if self.grid_enabled else 'OFF'}",
            bg="#2e7d32" if self.grid_enabled else "#3c3c3c"
        )
        self.render_canvas()

    def toggle_snap(self):
        self.snap_to_grid = not self.snap_to_grid
        self.snap_btn.config(
            text=f"Snap: {'ON' if self.snap_to_grid else 'OFF'}",
            bg="#0e639c" if self.snap_to_grid else "#3c3c3c"
        )

    def draw_grid(self):
        if not self.grid_enabled:
            return
        for x in range(GRID_STEP, CANVAS_W, GRID_STEP):
            is_center = abs(x - CANVAS_W // 2) < GRID_STEP // 2
            self.canvas.create_line(
                x, 0, x, CANVAS_H,
                fill="#2f4f4f" if is_center else "#222222",
                width=2 if is_center else 1,
                tags="grid"
            )
        for y in range(GRID_STEP, CANVAS_H, GRID_STEP):
            self.canvas.create_line(
                0, y, CANVAS_W, y,
                fill="#222222", width=1, tags="grid"
            )

    def scan_assets(self):
        self.asset_list.delete(0, tk.END)
        if not os.path.exists(ASSETS_DIR):
            os.makedirs(ASSETS_DIR)
        for folder, _, files in os.walk(ASSETS_DIR):
            for fname in sorted(files):
                if fname.lower().endswith(".png"):
                    rel_path = os.path.join(folder, fname).replace("\\", "/")
                    self.asset_list.insert(tk.END, rel_path)

    def switch_tab(self, tab):
        self.current_tab = tab
        self.selected_idx = None
        self.drag_mode = None
        self.props_label.config(text="No element selected")
        self.update_tabs()
        self.render_canvas()

    def update_tabs(self):
        for key, btn in self.tab_buttons.items():
            if key == self.current_tab:
                btn.config(bg="#4ec9b0", fg="#000000")
            else:
                btn.config(bg="#3c3c3c", fg="#ffffff")

    def add_asset_to_canvas(self, event=None):
        sel = self.asset_list.curselection()
        if not sel:
            return
        path = self.asset_list.get(sel[0])
        with Image.open(path) as im:
            orig_w, orig_h = im.size

        fname_lower = os.path.basename(path).lower()
        if fname_lower.startswith("bg"):
            rel_w, rel_h = 1.0, 1.0
        else:
            max_w = CANVAS_W * 0.35
            scale = min(1.0, max_w / max(1, orig_w))
            rel_w = (orig_w * scale) / CANVAS_W
            rel_h = (orig_h * scale) / CANVAS_H

        entry = {
            "path": path,
            "x": 0.5,
            "y": 0.5,
            "w": round(max(0.04, min(1.0, rel_w)), 4),
            "h": round(max(0.04, min(1.0, rel_h)), 4)
        }
        self.data[self.current_tab].append(entry)
        self.selected_idx = len(self.data[self.current_tab]) - 1
        self.render_canvas()

    def render_canvas(self):
        self.canvas.delete("all")
        self.tk_images.clear()
        self.canvas_items.clear()

        if self.current_tab == "pause_menu":
            self.canvas.configure(bg="#15151e")
        else:
            self.canvas.configure(bg="#101010")

        self.draw_grid()

        items = self.data[self.current_tab]
        for idx, item in enumerate(items):
            path = item.get("path", "")
            if not os.path.exists(path):
                continue

            px_w = max(8, int(item["w"] * CANVAS_W))
            px_h = max(8, int(item["h"] * CANVAS_H))
            px_x = int(item["x"] * CANVAS_W)
            px_y = int(item["y"] * CANVAS_H)

            with Image.open(path) as im:
                resized = im.convert("RGBA").resize((px_w, px_h), Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(resized)
            self.tk_images[idx] = tk_img

            cid = self.canvas.create_image(px_x, px_y, image=tk_img, anchor=tk.CENTER)
            self.canvas_items[cid] = idx

            if idx == self.selected_idx:
                left_x = px_x - px_w // 2
                top_y = px_y - px_h // 2
                right_x = px_x + px_w // 2
                bottom_y = px_y + px_h // 2

                self.canvas.create_rectangle(
                    left_x, top_y, right_x, bottom_y,
                    outline="#00ff88", width=2, dash=(4, 2)
                )

                # Bottom-right resize handle
                self.canvas.create_rectangle(
                    right_x - HANDLE_SIZE,
                    bottom_y - HANDLE_SIZE,
                    right_x + HANDLE_SIZE // 2,
                    bottom_y + HANDLE_SIZE // 2,
                    fill="#00ff88", outline="#000000", width=1,
                    tags="resize_handle"
                )

                self.props_label.config(
                    text=(
                        f"File: {os.path.basename(path)}\n"
                        f"x: {item['x']:.3f}  y: {item['y']:.3f}\n"
                        f"w: {item['w']:.3f}  h: {item['h']:.3f}"
                    )
                )

    def _hit_resize_handle(self, x, y):
        if self.selected_idx is None:
            return False
        item = self.data[self.current_tab][self.selected_idx]
        px_w = max(8, int(item["w"] * CANVAS_W))
        px_h = max(8, int(item["h"] * CANVAS_H))
        px_x = int(item["x"] * CANVAS_W)
        px_y = int(item["y"] * CANVAS_H)

        right_x = px_x + px_w // 2
        bottom_y = px_y + px_h // 2
        pad = HANDLE_SIZE + 4
        return (right_x - pad <= x <= right_x + pad) and (bottom_y - pad <= y <= bottom_y + pad)

    def on_click(self, event):
        if self._hit_resize_handle(event.x, event.y):
            self.drag_mode = "resize"
            self.drag_data["x"] = event.x
            self.drag_data["y"] = event.y
            return

        overlapping = self.canvas.find_overlapping(event.x, event.y, event.x, event.y)
        self.selected_idx = None
        self.drag_mode = None
        for cid in reversed(overlapping):
            if cid in self.canvas_items:
                self.selected_idx = self.canvas_items[cid]
                self.drag_mode = "move"
                break

        if self.selected_idx is None:
            self.props_label.config(text="No element selected")

        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self.render_canvas()

    def on_drag(self, event):
        if self.selected_idx is None or not self.drag_mode:
            return

        item = self.data[self.current_tab][self.selected_idx]
        dx_px = event.x - self.drag_data["x"]
        dy_px = event.y - self.drag_data["y"]
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y

        if self.drag_mode == "move":
            item["x"] = round(item["x"] + dx_px / CANVAS_W, 4)
            item["y"] = round(item["y"] + dy_px / CANVAS_H, 4)
        elif self.drag_mode == "resize":
            # Resize from center so both width and height expand/shrink smoothly
            item["w"] = round(max(0.03, item["w"] + (2 * dx_px) / CANVAS_W), 4)
            item["h"] = round(max(0.03, item["h"] + (2 * dy_px) / CANVAS_H), 4)

        self.render_canvas()

    def on_release(self, _event):
        if self.selected_idx is not None and self.snap_to_grid and self.drag_mode == "move":
            item = self.data[self.current_tab][self.selected_idx]
            step_x = GRID_STEP / CANVAS_W
            step_y = GRID_STEP / CANVAS_H
            item["x"] = round(round(item["x"] / step_x) * step_x, 4)
            item["y"] = round(round(item["y"] / step_y) * step_y, 4)
            self.render_canvas()
        self.drag_mode = None

    def on_wheel(self, event):
        if self.selected_idx is None:
            return
        factor = 1.05 if event.delta > 0 else 0.95
        item = self.data[self.current_tab][self.selected_idx]
        item["w"] = round(max(0.03, item["w"] * factor), 4)
        item["h"] = round(max(0.03, item["h"] * factor), 4)
        self.render_canvas()

    def sync_all_eggs(self):
        if self.selected_idx is None:
            messagebox.showwarning("Notice", "Select one egg on the canvas first as reference.")
            return
        items = self.data[self.current_tab]
        ref = items[self.selected_idx]

        updated = 0
        for item in items:
            norm_path = item["path"].replace("\\", "/").lower()
            if "/egg/" in norm_path:
                item["x"] = ref["x"]
                item["y"] = ref["y"]
                item["w"] = ref["w"]
                item["h"] = ref["h"]
                updated += 1

        self.render_canvas()
        messagebox.showinfo("Done", f"Synced egg stages: {updated}")

    def send_backward(self):
        items = self.data[self.current_tab]
        if self.selected_idx is not None and self.selected_idx > 0:
            item = items.pop(self.selected_idx)
            items.insert(0, item)
            self.selected_idx = 0
            self.render_canvas()

    def bring_forward(self):
        items = self.data[self.current_tab]
        if self.selected_idx is not None and self.selected_idx < len(items) - 1:
            item = items.pop(self.selected_idx)
            items.append(item)
            self.selected_idx = len(items) - 1
            self.render_canvas()

    def center_horizontal(self):
        if self.selected_idx is not None:
            self.data[self.current_tab][self.selected_idx]["x"] = 0.5
            self.render_canvas()

    def delete_selected(self, event=None):
        if self.selected_idx is not None:
            self.data[self.current_tab].pop(self.selected_idx)
            self.selected_idx = None
            self.drag_mode = None
            self.props_label.config(text="No element selected")
            self.render_canvas()


if __name__ == "__main__":
    root = tk.Tk()
    app = BreakTheEggEditor(root)
    root.mainloop()