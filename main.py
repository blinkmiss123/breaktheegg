import json
import os
import re

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.utils import platform

# Set desktop preview window size only on non-mobile platforms
if platform not in ("android", "ios"):
    Window.size = (360, 640)

CONFIG_FILE = "config.json"
STATS_FILE = "stats.json"
FONT_FILE = "assets/fonts/game_font.ttf"
HIT_SOUND_FILE = "assets/sounds/hit.mp3"
CRACK_SOUND_FILE = "assets/sounds/crack.mp3"
MUSIC_FILE = "assets/sounds/music.mp3"

MUSIC_VOLUME = 0.22
END_RETURN_DELAY = 3.5  # Seconds before fading back to Start Menu after final egg break

# Cumulative click thresholds required to advance FROM stage index i TO i + 1:
# Stage 0 (1.png) -> Stage 1 (2.png) at 200 clicks
# Stage 1 (2.png) -> Stage 2 (3.png) at 500 clicks
# Subsequent stages continue scaling upward so the game lasts very long
BASE_STAGE_THRESHOLDS = [200, 500]
EXTRA_STEP_PER_STAGE = 400


def get_stage_thresholds(num_stages):
    """Returns cumulative click thresholds required to reach each stage index (0..num_stages-1)."""
    if num_stages <= 0:
        return []
    thresholds = [0]
    for idx in range(1, num_stages):
        if idx - 1 < len(BASE_STAGE_THRESHOLDS):
            thresholds.append(BASE_STAGE_THRESHOLDS[idx - 1])
        else:
            prev = thresholds[-1]
            step = EXTRA_STEP_PER_STAGE + (idx - len(BASE_STAGE_THRESHOLDS)) * 150
            thresholds.append(prev + step)
    return thresholds


def natural_sort_key(item):
    fname = os.path.basename(item.get("path", ""))
    match = re.search(r"(\d+)", fname)
    return int(match.group(1)) if match else 0


def format_play_time(seconds_float):
    total_sec = max(0, int(seconds_float))
    hours = total_sec // 3600
    minutes = (total_sec % 3600) // 60
    seconds = total_sec % 60
    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    return f"{minutes}m {seconds}s"


class HoverImageButton(ButtonBehavior, Image):
    def __init__(self, base_w, base_h, **kwargs):
        super().__init__(**kwargs)
        self.base_w = base_w
        self.base_h = base_h
        self.is_hovered = False
        if platform not in ("android", "ios"):
            Window.bind(mouse_pos=self._on_mouse_pos)

    def _on_mouse_pos(self, _window, pos):
        if not self.get_root_window() or not self.parent:
            return
        inside = self.collide_point(*self.to_widget(*pos))
        if inside and not self.is_hovered:
            self.is_hovered = True
            self._animate_scale(1.08)
        elif not inside and self.is_hovered:
            self.is_hovered = False
            self._animate_scale(1.0)

    def _animate_scale(self, factor):
        Animation.cancel_all(self)
        anim = Animation(
            size_hint=(self.base_w * factor, self.base_h * factor),
            duration=0.08,
            t="out_quad"
        )
        anim.start(self)

    def on_press(self):
        self._animate_scale(0.92)
        return super().on_press()

    def on_release(self):
        target = 1.08 if self.is_hovered else 1.0
        self._animate_scale(target)
        return super().on_release()

    def cleanup(self):
        if platform not in ("android", "ios"):
            Window.unbind(mouse_pos=self._on_mouse_pos)


class DimmedOverlay(FloatLayout):
    def __init__(self, rgba=(0, 0, 0, 0.65), **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (1, 1)
        self.pos_hint = {"x": 0, "y": 0}
        with self.canvas.before:
            self._color = Color(*rgba)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_rect, size=self._update_rect)

    def set_alpha(self, alpha):
        self._color.a = max(0.0, min(1.0, alpha))

    def _update_rect(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size

    def on_touch_down(self, touch):
        for child in reversed(self.children):
            if child.dispatch("on_touch_down", touch):
                return True
        return True

    def on_touch_up(self, touch):
        for child in reversed(self.children):
            if child.dispatch("on_touch_up", touch):
                return True
        return True


class BreakTheEggGame(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.config = self.load_config()
        self.stats = self.load_stats()
        self.font_name = FONT_FILE if os.path.exists(FONT_FILE) else "Roboto"

        self.hit_sound = SoundLoader.load(HIT_SOUND_FILE) if os.path.exists(HIT_SOUND_FILE) else None
        self.crack_sound = SoundLoader.load(CRACK_SOUND_FILE) if os.path.exists(CRACK_SOUND_FILE) else None
        self.bg_music = SoundLoader.load(MUSIC_FILE) if os.path.exists(MUSIC_FILE) else None

        # First shows volumeoff.png; clicking toggles sound OFF -> volumeon.png, and back -> volumeoff.png
        self.sound_off = bool(self.stats.get("sound_off", False))
        self.total_clicks = int(self.stats.get("total_clicks", 0))
        self.total_play_seconds = float(self.stats.get("total_play_seconds", 0.0))

        self.screen_mode = "start_menu"
        self.round_finished = False
        self.clicks = 0
        self.egg_stages = []
        self.stage_thresholds = []
        self.egg_widget = None
        self.counter_label = None
        self.active_hover_buttons = []
        self.pause_overlay = None
        self.achievements_modal = None
        self.finish_overlay = None
        self._hover_float_anim = None
        self._return_timer = None
        self._save_tick = 0.0

        self.setup_background_music()
        self.show_start_menu()
        Clock.schedule_interval(self.update_play_time, 0.2)

    def scaled_font(self, ratio):
        return max(14, int(Window.height * ratio))

    def update_play_time(self, dt):
        if self.screen_mode == "game" and self.pause_overlay is None and not self.round_finished:
            self.total_play_seconds += dt
            self._save_tick += dt
            if self._save_tick >= 3.0:
                self._save_tick = 0.0
                self.save_stats()

    def setup_background_music(self):
        if not self.bg_music:
            return
        self.bg_music.loop = True
        self.apply_music_volume()
        if self.bg_music.state != "play":
            self.bg_music.play()

    def apply_music_volume(self):
        if not self.bg_music:
            return
        self.bg_music.volume = 0.0 if self.sound_off else MUSIC_VOLUME

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("start_menu", [])
                    data.setdefault("game", [])
                    data.setdefault("pause_menu", [])
                    return data
        return {"start_menu": [], "game": [], "pause_menu": []}

    def load_stats(self):
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"total_clicks": 0, "total_play_seconds": 0.0, "sound_off": False}

    def save_stats(self):
        self.stats["total_clicks"] = self.total_clicks
        self.stats["total_play_seconds"] = round(self.total_play_seconds, 2)
        self.stats["sound_off"] = self.sound_off
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.stats, f, indent=4)

    def play_sound(self, sound):
        if not self.sound_off and sound:
            sound.stop()
            sound.play()

    def play_hit_sfx(self):
        self.play_sound(self.hit_sound)

    def play_crack_sfx(self):
        self.play_sound(self.crack_sound)

    def clear_hover_buttons(self):
        for btn in self.active_hover_buttons:
            btn.cleanup()
        self.active_hover_buttons.clear()

    def cancel_finish_sequence(self):
        if self._return_timer is not None:
            self._return_timer.cancel()
            self._return_timer = None
        if self._hover_float_anim is not None:
            self._hover_float_anim.cancel(self)
            self._hover_float_anim = None
        self.finish_overlay = None

    def create_widget_from_item(self, parent, item, on_release_cb=None, custom_source=None):
        path = (custom_source if custom_source else item["path"]).replace("\\", "/")

        if on_release_cb is not None:
            widget = HoverImageButton(
                base_w=item["w"],
                base_h=item["h"],
                source=path,
                allow_stretch=True,
                keep_ratio=False
            )
            widget.bind(on_release=on_release_cb)
            self.active_hover_buttons.append(widget)
        else:
            widget = Image(
                source=path,
                allow_stretch=True,
                keep_ratio=False
            )

        widget.size_hint = (item["w"], item["h"])
        widget.pos_hint = {
            "center_x": item["x"],
            "center_y": 1.0 - item["y"]
        }
        parent.add_widget(widget)
        return widget

    def place_shared_ui_element(self, parent, item):
        fname = os.path.basename(item.get("path", "")).lower()

        if fname.startswith("achiv"):
            self.create_widget_from_item(
                parent, item,
                on_release_cb=lambda _btn: self.open_achievements()
            )
            return True

        if fname.startswith("volume"):
            current_icon = "assets/ui/volumeon.png" if self.sound_off else "assets/ui/volumeoff.png"
            self.create_widget_from_item(
                parent, item,
                on_release_cb=self.toggle_volume,
                custom_source=current_icon
            )
            return True

        return False

    def show_start_menu(self):
        self.cancel_finish_sequence()
        self.close_achievements()
        self.pause_overlay = None
        self.clear_hover_buttons()
        self.clear_widgets()
        self.screen_mode = "start_menu"
        self.round_finished = False

        for item in self.config.get("start_menu", []):
            fname = os.path.basename(item.get("path", "")).lower()
            if self.place_shared_ui_element(self, item):
                continue
            if fname.startswith("play"):
                self.create_widget_from_item(
                    self, item,
                    on_release_cb=lambda _btn: (self.play_hit_sfx(), self.start_game())
                )
            else:
                self.create_widget_from_item(self, item, on_release_cb=None)

    def start_game(self, reset_clicks=True):
        self.cancel_finish_sequence()
        self.close_achievements()
        self.pause_overlay = None
        self.clear_hover_buttons()
        self.clear_widgets()
        self.screen_mode = "game"
        self.round_finished = False

        if reset_clicks:
            self.clicks = 0
        self.egg_stages = []
        self.egg_widget = None

        for item in self.config.get("game", []):
            norm_path = item.get("path", "").replace("\\", "/").lower()
            fname = os.path.basename(norm_path)

            if self.place_shared_ui_element(self, item):
                continue
            if "/egg/" in norm_path:
                self.egg_stages.append(item)
            elif fname.startswith("pause"):
                self.create_widget_from_item(
                    self, item,
                    on_release_cb=lambda _btn: self.open_pause_menu()
                )
            elif fname.startswith("restart"):
                self.create_widget_from_item(
                    self, item,
                    on_release_cb=lambda _btn: self.restart_game()
                )
            else:
                self.create_widget_from_item(self, item, on_release_cb=None)

        self.egg_stages.sort(key=natural_sort_key)
        self.stage_thresholds = get_stage_thresholds(len(self.egg_stages))

        if self.egg_stages:
            stage_idx = self.get_current_stage_index()
            stage_item = self.egg_stages[stage_idx]
            self.egg_widget = self.create_widget_from_item(
                self, stage_item,
                on_release_cb=lambda _btn: self.on_egg_press(),
                custom_source=stage_item["path"]
            )

        self.counter_label = Label(
            text="",
            font_name=self.font_name,
            font_size=self.scaled_font(0.028),
            color=(1, 1, 1, 1),
            outline_width=2,
            outline_color=(0, 0, 0, 1),
            size_hint=(0.94, 0.08),
            pos_hint={"center_x": 0.5, "top": 0.96}
        )
        self.add_widget(self.counter_label)
        self.update_counter_text()

    def get_current_stage_index(self):
        if not self.egg_stages:
            return 0
        current = 0
        for idx, req_clicks in enumerate(self.stage_thresholds):
            if self.clicks >= req_clicks:
                current = idx
            else:
                break
        return min(current, len(self.egg_stages) - 1)

    def update_counter_text(self):
        total_stages = max(1, len(self.egg_stages))
        stage_idx = self.get_current_stage_index()
        current_stage_num = stage_idx + 1
        if self.counter_label:
            if stage_idx + 1 < len(self.stage_thresholds):
                next_goal = self.stage_thresholds[stage_idx + 1]
                self.counter_label.text = (
                    f"Clicks: {self.clicks}/{next_goal}  |  Stage: {current_stage_num}/{total_stages}"
                )
            else:
                self.counter_label.text = (
                    f"Clicks: {self.clicks}  |  Stage: {current_stage_num}/{total_stages}"
                )

    def on_egg_press(self):
        if not self.egg_stages or not self.egg_widget or self.round_finished:
            return

        prev_stage_idx = self.get_current_stage_index()
        self.clicks += 1
        self.total_clicks += 1
        self.save_stats()

        new_stage_idx = self.get_current_stage_index()
        if new_stage_idx > prev_stage_idx:
            self.play_crack_sfx()
        else:
            self.play_hit_sfx()

        stage_item = self.egg_stages[new_stage_idx]
        self.egg_widget.source = stage_item["path"].replace("\\", "/")

        base_w = stage_item["w"]
        base_h = stage_item["h"]
        Animation.cancel_all(self.egg_widget)
        self.egg_widget.size_hint = (base_w * 1.07, base_h * 1.07)
        anim = Animation(size_hint=(base_w, base_h), duration=0.08, t="out_quad")
        anim.start(self.egg_widget)

        self.update_counter_text()

        # Trigger finish sequence when reaching the final egg stage
        if new_stage_idx >= len(self.egg_stages) - 1:
            self.trigger_egg_completed()

    def trigger_egg_completed(self):
        if self.round_finished:
            return
        self.round_finished = True
        self.save_stats()

        overlay = DimmedOverlay(rgba=(0, 0, 0, 0.0))

        hover_box = BoxLayout(
            orientation="vertical",
            spacing=10,
            size_hint=(0.9, 0.34),
            pos_hint={"center_x": 0.5, "center_y": 0.52}
        )

        title_lbl = Label(
            text="CONGRATULATIONS!",
            font_name=self.font_name,
            font_size=self.scaled_font(0.045),
            bold=True,
            color=(1, 0.86, 0.2, 1),
            outline_width=3,
            outline_color=(0, 0, 0, 1),
            size_hint_y=0.45
        )

        spent_lbl = Label(
            text=f"You spent {format_play_time(self.total_play_seconds)} in game!",
            font_name=self.font_name,
            font_size=self.scaled_font(0.032),
            color=(1, 1, 1, 1),
            outline_width=2,
            outline_color=(0, 0, 0, 1),
            size_hint_y=0.35
        )

        sub_lbl = Label(
            text="Returning to Start Menu...",
            font_name=self.font_name,
            font_size=self.scaled_font(0.024),
            color=(0.85, 0.85, 0.85, 1),
            outline_width=2,
            outline_color=(0, 0, 0, 1),
            size_hint_y=0.2
        )

        hover_box.add_widget(title_lbl)
        hover_box.add_widget(spent_lbl)
        hover_box.add_widget(sub_lbl)
        overlay.add_widget(hover_box)

        self.finish_overlay = overlay
        self.add_widget(overlay)

        dim_anim = Animation(duration=1.0, t="out_quad")
        dim_anim.bind(on_progress=lambda _a, _w, prog: overlay.set_alpha(0.78 * prog))
        dim_anim.start(overlay)

        float_anim = (
            Animation(pos_hint={"center_x": 0.5, "center_y": 0.56}, duration=1.1, t="in_out_sine")
            + Animation(pos_hint={"center_x": 0.5, "center_y": 0.51}, duration=1.1, t="in_out_sine")
        )
        float_anim.repeat = True
        float_anim.start(hover_box)
        self._hover_float_anim = float_anim

        self._return_timer = Clock.schedule_once(lambda _dt: self.show_start_menu(), END_RETURN_DELAY)

    def restart_game(self):
        self.cancel_finish_sequence()
        self.round_finished = False
        self.play_hit_sfx()
        self.clicks = 0
        if self.egg_stages and self.egg_widget:
            first_stage = self.egg_stages[0]
            self.egg_widget.source = first_stage["path"].replace("\\", "/")
            self.egg_widget.size_hint = (first_stage["w"], first_stage["h"])
        self.update_counter_text()

    def open_pause_menu(self):
        if self.pause_overlay is not None or self.round_finished:
            return
        self.play_hit_sfx()
        self.save_stats()

        overlay = DimmedOverlay(rgba=(0, 0, 0, 0.65))
        for item in self.config.get("pause_menu", []):
            fname = os.path.basename(item.get("path", "")).lower()

            if self.place_shared_ui_element(overlay, item):
                continue
            if fname.startswith("back"):
                self.create_widget_from_item(
                    overlay, item,
                    on_release_cb=lambda _btn: self.close_pause_menu()
                )
            elif fname.startswith("restart"):
                self.create_widget_from_item(
                    overlay, item,
                    on_release_cb=lambda _btn: (self.restart_game(), self.close_pause_menu())
                )
            else:
                self.create_widget_from_item(overlay, item, on_release_cb=None)

        self.pause_overlay = overlay
        self.add_widget(overlay)

    def close_pause_menu(self):
        if self.pause_overlay is None:
            return
        self.play_hit_sfx()
        self.remove_widget(self.pause_overlay)
        self.pause_overlay = None

    def toggle_volume(self, vol_widget):
        self.sound_off = not self.sound_off
        self.apply_music_volume()
        self.save_stats()
        vol_widget.source = "assets/ui/volumeon.png" if self.sound_off else "assets/ui/volumeoff.png"
        if not self.sound_off:
            self.play_hit_sfx()

    def open_achievements(self):
        if self.achievements_modal is not None:
            return
        self.play_hit_sfx()

        modal = DimmedOverlay(rgba=(0, 0, 0, 0.78))
        panel = BoxLayout(
            orientation="vertical",
            padding=18,
            spacing=10,
            size_hint=(0.86, 0.56),
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )

        with panel.canvas.before:
            Color(0.16, 0.16, 0.22, 0.96)
            panel_rect = Rectangle(pos=panel.pos, size=panel.size)
        panel.bind(
            pos=lambda inst, val: setattr(panel_rect, "pos", val),
            size=lambda inst, val: setattr(panel_rect, "size", val)
        )

        panel.add_widget(Label(
            text="ACHIEVEMENTS",
            font_name=self.font_name,
            font_size=self.scaled_font(0.036),
            bold=True,
            color=(1, 0.85, 0.2, 1),
            size_hint_y=0.2
        ))

        panel.add_widget(Label(
            text=f"Total Clicks: {self.total_clicks}  |  Time: {format_play_time(self.total_play_seconds)}",
            font_name=self.font_name,
            font_size=self.scaled_font(0.022),
            color=(1, 1, 1, 1),
            size_hint_y=0.16
        ))

        milestones = [
            ("First Crack (10 clicks)", self.total_clicks >= 10),
            ("Egg Crusher (50 clicks)", self.total_clicks >= 50),
            ("Shell Breaker (100 clicks)", self.total_clicks >= 100),
            ("Master Tapper (250 clicks)", self.total_clicks >= 250),
        ]

        for title, unlocked in milestones:
            status = "UNLOCKED" if unlocked else "LOCKED"
            color = (0.3, 1, 0.5, 1) if unlocked else (0.7, 0.7, 0.7, 1)
            panel.add_widget(Label(
                text=f"{title} - {status}",
                font_name=self.font_name,
                font_size=self.scaled_font(0.021),
                color=color,
                size_hint_y=0.11
            ))

        close_btn = Button(
            text="CLOSE",
            font_name=self.font_name,
            font_size=self.scaled_font(0.026),
            size_hint_y=0.18,
            background_color=(0.25, 0.65, 0.35, 1)
        )
        close_btn.bind(on_release=lambda _b: self.close_achievements())
        panel.add_widget(close_btn)

        modal.add_widget(panel)
        self.achievements_modal = modal
        self.add_widget(modal)

    def close_achievements(self):
        if self.achievements_modal is not None:
            self.remove_widget(self.achievements_modal)
            self.achievements_modal = None


class BreakTheEggApp(App):
    def build(self):
        return BreakTheEggGame()


if __name__ == "__main__":
    BreakTheEggApp().run()