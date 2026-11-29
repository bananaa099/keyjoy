# ui.py — interface only; all mapping logic lives in providers.py + engine.py.
import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk
from pynput import keyboard as pynput_keyboard

import engine
import providers
import rules
from theme_config import APP_SCHEMA, THEME

T = THEME


class ModularApp(ctk.CTk):
    def __init__(self, background_task=None):
        ctk.set_appearance_mode("dark")
        super().__init__()
        self.background_task = background_task
        self.title(APP_SCHEMA["app_title"])
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        self._base_dir = base_dir
        self._icon_path = os.path.join(base_dir, "icon.ico")
        if os.path.exists(self._icon_path):
            self.iconbitmap(self._icon_path)
        self.geometry("1040x680")
        self.minsize(900, 600)
        self.configure(fg_color=T["bg_root"])

        self.current_section = APP_SCHEMA["sections"][0]["key"]
        self.nav_items: dict[str, tuple] = {}
        self._button_chips: dict[str, ctk.CTkLabel] = {}
        self._capture_win = None

        self._build_layout()
        self._switch_section(self.current_section)
        self.after(150, self._schedule_poll)
        self.after(700, self._check_driver_on_launch)

        if callable(self.background_task):
            # Not a daemon thread on purpose: a background_task is meant to keep running
            # after the window is closed, independent of the GUI's lifetime.
            threading.Thread(target=self._run_background_task, daemon=False).start()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _run_background_task(self):
        try:
            if callable(self.background_task):
                self.background_task()
        except Exception:
            pass

    def _on_close(self):
        try:
            providers.stop_mapping()
        except Exception:
            pass
        self.destroy()

    def _load_logo(self, size: int):
        path = os.path.join(self._base_dir, "logo.png")
        try:
            from PIL import Image
            img = Image.open(path).convert("RGBA")
            return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
        except Exception:
            return None

    def _apply_window_icon(self, win):
        if not os.path.exists(self._icon_path):
            return
        try:
            win.iconbitmap(self._icon_path)
        except Exception:
            pass
        for delay in (30, 80, 150, 300, 600):
            win.after(delay, lambda w=win: self._safe_iconbitmap(w))

    def _safe_iconbitmap(self, win):
        try:
            if win.winfo_exists():
                win.iconbitmap(self._icon_path)
        except Exception:
            pass

    # ---- layout --------------------------------------------------------------------------
    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=T["bg_sidebar"], border_width=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand_row = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_row.pack(fill="x", padx=20, pady=(26, 22))
        logo = self._load_logo(36)
        self._logo_image = logo
        if logo is not None:
            ctk.CTkLabel(brand_row, text="", image=logo, width=36, height=36).pack(side="left", padx=(0, 10))
        else:
            badge = ctk.CTkFrame(brand_row, width=36, height=36, corner_radius=9, fg_color=T["neutral_fill"])
            badge.pack(side="left", padx=(0, 10))
            badge.pack_propagate(False)
            ctk.CTkLabel(badge, text="K", font=(T["font_family"], 16, "bold"), text_color=T["text_primary"]).place(
                relx=0.5, rely=0.5, anchor="center"
            )
        col = ctk.CTkFrame(brand_row, fg_color="transparent")
        col.pack(side="left")
        ctk.CTkLabel(col, text=APP_SCHEMA["brand_title"], font=(T["font_family"], 17, "bold"),
                     text_color=T["text_primary"], anchor="w").pack(fill="x")
        ctk.CTkLabel(col, text=APP_SCHEMA["brand_subtitle"], font=(T["font_family"], 10),
                     text_color=T["text_muted"], anchor="w").pack(fill="x")

        ctk.CTkLabel(sidebar, text="Sections", font=(T["font_family"], 11, "bold"),
                     text_color=T["text_muted"], anchor="w").pack(fill="x", padx=20, pady=(4, 6))

        for sec in APP_SCHEMA["sections"]:
            row = ctk.CTkFrame(sidebar, fg_color="transparent", height=40, corner_radius=8)
            row.pack(fill="x", padx=16, pady=2)
            row.pack_propagate(False)
            indicator = ctk.CTkFrame(row, width=3, height=22, corner_radius=2, fg_color="transparent")
            indicator.place(x=0, rely=0.5, anchor="w")
            btn = ctk.CTkButton(
                row, text=sec["label"], anchor="w", height=40, corner_radius=8,
                font=(T["font_family"], 13), fg_color="transparent", hover_color=T["neutral_fill"],
                text_color=T["text_secondary"], command=lambda k=sec["key"]: self._switch_section(k),
            )
            btn.pack(fill="both", expand=True, padx=(12, 4))
            self.nav_items[sec["key"]] = (row, indicator, btn)

        bottom = ctk.CTkFrame(sidebar, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=20, pady=20)
        self.status_label = ctk.CTkLabel(
            bottom, text="Stopped", font=(T["font_family"], 12), text_color=T["text_secondary"],
            anchor="w", justify="left", wraplength=170,
        )
        self.status_label.pack(fill="x", pady=(0, 10))
        ctk.CTkButton(
            bottom, text="About", height=32, corner_radius=8, font=(T["font_family"], 12),
            fg_color=T["neutral_fill"], hover_color=T["neutral_fill_hover"], text_color=T["text_secondary"],
            command=self._show_about,
        ).pack(fill="x")

        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.grid_columnconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(0, weight=1)

    def _switch_section(self, key: str):
        self.current_section = key
        for k, (row, indicator, btn) in self.nav_items.items():
            active = k == key
            row.configure(fg_color=T["bg_selected"] if active else "transparent")
            indicator.configure(fg_color=T["text_primary"] if active else "transparent")
            btn.configure(
                text_color=T["text_primary"] if active else T["text_secondary"],
                font=(T["font_family"], 13, "bold" if active else "normal"),
            )
        for child in self.workspace.winfo_children():
            child.destroy()
        {"control": self._build_control, "bindings": self._build_bindings,
         "settings": self._build_settings, "profiles": self._build_profiles}[key]()

    def _set_status(self, text: str, level: str = "ok"):
        color = {"ok": T["success"], "warn": T["warning"], "danger": T["danger"]}.get(level, T["text_secondary"])
        self.status_label.configure(text=text, text_color=color)

    # ---- Control tab ------------------------------------------------------------------
    def _build_control(self):
        pad = 28
        header = ctk.CTkFrame(self.workspace, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=pad, pady=(26, 10))
        ctk.CTkLabel(header, text="Control", font=(T["font_family"], 19, "bold"),
                     text_color=T["text_primary"]).pack(side="left")

        toggle_row = ctk.CTkFrame(self.workspace, fg_color="transparent")
        toggle_row.grid(row=1, column=0, sticky="ew", padx=pad, pady=(6, 20))
        self.start_btn = ctk.CTkButton(
            toggle_row, text="Start mapping", height=44, width=160, corner_radius=8,
            font=(T["font_family"], 13, "bold"), fg_color=T["neutral_fill_hover"],
            hover_color=T["border_strong"], text_color=T["text_primary"], command=self._on_start_stop,
        )
        self.start_btn.pack(side="left")
        self.pause_btn = ctk.CTkButton(
            toggle_row, text="Pause", height=44, width=120, corner_radius=8, font=(T["font_family"], 13),
            fg_color="transparent", hover_color=T["neutral_fill"], text_color=T["text_secondary"],
            border_width=1, border_color=T["border_strong"], command=self._on_toggle_enabled,
        )
        self.pause_btn.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(
            toggle_row, text=f"  {providers.get_profile().get('toggle_key', 'F8').upper()} pauses/resumes anytime",
            font=(T["font_family"], 12), text_color=T["text_muted"],
        ).pack(side="left", padx=(14, 0))

        viz = ctk.CTkFrame(self.workspace, fg_color="transparent")
        viz.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, 10))
        self.left_canvas = self._build_stick_panel(viz, "Left stick (WASD-style keys)")
        self.left_canvas.master.pack(side="left", padx=(0, 24))
        self.right_canvas = self._build_stick_panel(viz, "Right stick (mouse look)")
        self.right_canvas.master.pack(side="left")

        btn_section = ctk.CTkFrame(self.workspace, fg_color="transparent")
        btn_section.grid(row=3, column=0, sticky="ew", padx=pad, pady=(14, 10))
        ctk.CTkLabel(btn_section, text="Buttons", font=(T["font_family"], 12),
                     text_color=T["text_muted"], anchor="w").pack(fill="x", pady=(0, 8))
        chips = ctk.CTkFrame(btn_section, fg_color="transparent")
        chips.pack(fill="x")
        self._button_chips = {}
        for i, name in enumerate(rules.GAMEPAD_BUTTONS):
            chip = ctk.CTkLabel(
                chips, text=name, font=(T["mono_family"], 11), width=58, height=28, corner_radius=6,
                fg_color=T["neutral_fill"], text_color=T["text_secondary"],
            )
            chip.grid(row=i // 8, column=i % 8, padx=4, pady=4)
            self._button_chips[name] = chip

        self.workspace.grid_rowconfigure(4, weight=1)

    def _build_stick_panel(self, parent, label: str):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        ctk.CTkLabel(box, text=label, font=(T["font_family"], 12), text_color=T["text_muted"]).pack(
            anchor="w", pady=(0, 6)
        )
        size = 150
        canvas = tk.Canvas(box, width=size, height=size, bg=T["bg_input"], highlightthickness=1,
                           highlightbackground=T["border"])
        canvas.pack()
        canvas._size = size
        return canvas

    def _draw_stick(self, canvas, x: float, y: float):
        size = canvas._size
        c = size / 2
        canvas.delete("all")
        canvas.create_line(c, 6, c, size - 6, fill=T["border_strong"])
        canvas.create_line(6, c, size - 6, c, fill=T["border_strong"])
        r = 7
        px = c + x * (c - 14)
        py = c - y * (c - 14)
        canvas.create_oval(px - r, py - r, px + r, py + r, fill=T["accent"], outline="")

    def _on_start_stop(self):
        if providers.driver_busy():
            return
        if providers.get_status()["running"]:
            providers.stop_mapping()
        else:
            ok, msg = providers.start_mapping()
            if not ok:
                if providers.driver_available():
                    self._set_status(msg, "danger")
                else:
                    self._offer_driver_install(start_after=True)
        self._refresh_control_buttons()

    # ---- ViGEmBus driver: detect, offer to install, install -----------------------------
    def _check_driver_on_launch(self):
        if not providers.driver_available():
            self._offer_driver_install(start_after=False)

    def _offer_driver_install(self, start_after: bool):
        if providers.driver_busy():
            return
        agreed = messagebox.askyesno(
            "KeyJoy needs a driver",
            "KeyJoy needs the free ViGEmBus driver to create the virtual controller, "
            "and it is not installed on this computer.\n\n"
            "Install it now? This takes a few seconds and may not need a restart.",
            parent=self,
        )
        if not agreed:
            self._set_status("Driver not installed - mapping is unavailable", "warn")
            return
        result: dict = {}

        def work():
            result["value"] = providers.install_driver()

        worker = threading.Thread(target=work, daemon=True, name="keyjoy-driver-install")
        worker.start()
        self.after(300, lambda: self._finish_driver_install(worker, result, start_after))

    def _finish_driver_install(self, worker: threading.Thread, result: dict, start_after: bool):
        if worker.is_alive():
            self.after(300, lambda: self._finish_driver_install(worker, result, start_after))
            return
        ok, msg = result.get("value", (False, "Driver installation did not finish."))
        if not ok:
            messagebox.showerror("KeyJoy driver", msg, parent=self)
            self._set_status(msg, "danger")
            return
        if start_after:
            started, start_msg = providers.start_mapping()
            if not started:
                messagebox.showerror("KeyJoy", start_msg, parent=self)
        else:
            messagebox.showinfo("KeyJoy", "The ViGEmBus driver is installed. You can start mapping now.", parent=self)
        self._refresh_control_buttons()

    def _on_toggle_enabled(self):
        if providers.get_status()["running"]:
            providers.toggle_enabled()

    def _refresh_control_buttons(self):
        running = providers.get_status()["running"]
        self.start_btn.configure(text="Stop mapping" if running else "Start mapping")

    # ---- Bindings tab -------------------------------------------------------------------
    def _build_bindings(self):
        pad = 28
        ctk.CTkLabel(self.workspace, text="Bindings", font=(T["font_family"], 19, "bold"),
                     text_color=T["text_primary"]).grid(row=0, column=0, sticky="w", padx=pad, pady=(26, 4))
        ctk.CTkLabel(
            self.workspace, text="Select a row, then Retarget or Remove. Add key binding captures the next key you press.",
            font=(T["font_family"], 12), text_color=T["text_muted"],
        ).grid(row=1, column=0, sticky="w", padx=pad, pady=(0, 14))

        toolbar = ctk.CTkFrame(self.workspace, fg_color="transparent")
        toolbar.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, 10))
        for label, cmd in (
            ("Add key binding", self._start_key_capture),
            ("Retarget", self._retarget_selected),
            ("Remove", self._remove_selected),
        ):
            ctk.CTkButton(
                toolbar, text=label, height=36, corner_radius=8, font=(T["font_family"], 12),
                fg_color=T["neutral_fill"], hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
                command=cmd,
            ).pack(side="left", padx=(0, 8))

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("KeyJoy.Treeview", background=T["bg_card"], foreground=T["text_primary"],
                        fieldbackground=T["bg_card"], borderwidth=0, rowheight=32, font=(T["font_family"], 11))
        style.configure("KeyJoy.Treeview.Heading", background=T["bg_card_alt"], foreground=T["text_secondary"],
                        borderwidth=0, font=(T["font_family"], 11, "bold"), padding=(10, 6))
        style.map("KeyJoy.Treeview", background=[("selected", T["bg_selected"])],
                 foreground=[("selected", T["text_primary"])])

        table_wrap = ctk.CTkFrame(self.workspace, fg_color=T["bg_card"], corner_radius=0)
        table_wrap.grid(row=3, column=0, sticky="nsew", padx=pad, pady=(0, 20))
        table_wrap.grid_columnconfigure(0, weight=1)
        table_wrap.grid_rowconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(3, weight=1)

        self.bind_tree = ttk.Treeview(table_wrap, style="KeyJoy.Treeview", columns=("kind", "input", "target"),
                                      show="headings")
        for col, w in (("kind", 90), ("input", 160), ("target", 220)):
            self.bind_tree.heading(col, text=col.capitalize())
            self.bind_tree.column(col, width=w, anchor="w")
        self.bind_tree.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self._reload_bindings_table()

    def _reload_bindings_table(self):
        self.bind_tree.delete(*self.bind_tree.get_children())
        profile = providers.get_profile()
        for src, tgt in sorted(profile["key_bindings"].items()):
            self.bind_tree.insert("", "end", values=("Key", src, tgt))
        mouse_order = ["left", "right", "middle", "scroll_up", "scroll_down"]
        mouse_labels = {"left": "Mouse Left", "right": "Mouse Right", "middle": "Mouse Middle",
                        "scroll_up": "Scroll Up", "scroll_down": "Scroll Down"}
        for src in mouse_order:
            tgt = profile["mouse_bindings"].get(src, "(unbound)")
            self.bind_tree.insert("", "end", values=("Mouse", mouse_labels[src], tgt))

    def _selected_binding_row(self):
        sel = self.bind_tree.selection()
        if not sel:
            return None
        return self.bind_tree.item(sel[0], "values")

    def _retarget_selected(self):
        row = self._selected_binding_row()
        if not row:
            self._set_status("Select a row first", "warn")
            return
        kind, source, _ = row
        self._open_target_picker(kind.lower(), self._mouse_label_to_key(source) if kind == "Mouse" else source)

    def _remove_selected(self):
        row = self._selected_binding_row()
        if not row:
            self._set_status("Select a row first", "warn")
            return
        kind, source, _ = row
        src = self._mouse_label_to_key(source) if kind == "Mouse" else source
        providers.set_binding("key" if kind == "Key" else "mouse", src, "(unbound)")
        self._reload_bindings_table()

    @staticmethod
    def _mouse_label_to_key(label: str) -> str:
        return {"Mouse Left": "left", "Mouse Right": "right", "Mouse Middle": "middle",
                "Scroll Up": "scroll_up", "Scroll Down": "scroll_down"}.get(label, label)

    def _open_target_picker(self, kind: str, source: str):
        win = ctk.CTkToplevel(self)
        win.title(f"Bind {source}")
        win.geometry("280x420")
        win.configure(fg_color=T["bg_root"])
        self._apply_window_icon(win)
        win.transient(self)
        ctk.CTkLabel(win, text=f"Choose a target for '{source}'", font=(T["font_family"], 12),
                     text_color=T["text_secondary"]).pack(padx=14, pady=(14, 6), anchor="w")
        box = ctk.CTkScrollableFrame(win, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        targets = rules.ALL_TARGETS if kind == "key" else (
            ["(unbound)"] + rules.GAMEPAD_BUTTONS
        )
        for t in targets:
            ctk.CTkButton(
                box, text=t, anchor="w", height=32, corner_radius=6, font=(T["mono_family"], 11),
                fg_color=T["neutral_fill"], hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
                command=lambda tt=t: self._apply_target(kind, source, tt, win),
            ).pack(fill="x", pady=2)

    def _apply_target(self, kind, source, target, win):
        providers.set_binding(kind, source, target)
        win.destroy()
        self._reload_bindings_table()

    def _start_key_capture(self):
        if self._capture_win is not None:
            return
        win = ctk.CTkToplevel(self)
        win.title("Add key binding")
        win.geometry("320x120")
        win.configure(fg_color=T["bg_root"])
        self._apply_window_icon(win)
        win.transient(self)
        ctk.CTkLabel(win, text="Press any key...", font=(T["font_family"], 14, "bold"),
                     text_color=T["text_primary"]).pack(pady=(24, 6))
        ctk.CTkButton(win, text="Cancel", height=32, fg_color=T["neutral_fill"],
                     hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
                     command=lambda: self._cancel_key_capture(win)).pack(pady=6)
        self._capture_win = win
        win.protocol("WM_DELETE_WINDOW", lambda: self._cancel_key_capture(win))

        def on_press(key):
            name = engine.key_name(key)
            listener.stop()
            if name:
                try:
                    self.after(0, lambda: self._finish_key_capture(win, name))
                except Exception:
                    pass

        listener = pynput_keyboard.Listener(on_press=on_press)
        listener.start()
        self._capture_listener = listener

    def _cancel_key_capture(self, win):
        try:
            self._capture_listener.stop()
        except Exception:
            pass
        self._capture_win = None
        win.destroy()

    def _finish_key_capture(self, win, name):
        self._capture_win = None
        win.destroy()
        self._open_target_picker("key", name)

    # ---- Settings tab -------------------------------------------------------------------
    def _build_settings(self):
        pad = 28
        ctk.CTkLabel(self.workspace, text="Settings", font=(T["font_family"], 19, "bold"),
                     text_color=T["text_primary"]).grid(row=0, column=0, sticky="w", padx=pad, pady=(26, 16))

        body = ctk.CTkFrame(self.workspace, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, 20))
        self.workspace.grid_rowconfigure(1, weight=1)
        profile = providers.get_profile()

        def slider_row(key, lo, hi, steps, fmt="{:.2f}"):
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=10)
            ctk.CTkLabel(row, text=rules.SETTING_LABELS[key], font=(T["font_family"], 12),
                        text_color=T["text_secondary"], width=180, anchor="w").pack(side="left")
            val_lbl = ctk.CTkLabel(row, text=fmt.format(profile[key]), font=(T["mono_family"], 12),
                                   text_color=T["text_primary"], width=60)
            val_lbl.pack(side="right")
            slider = ctk.CTkSlider(
                row, from_=lo, to=hi, number_of_steps=steps, progress_color=T["accent"],
                button_color=T["text_primary"], fg_color=T["neutral_fill"],
                command=lambda v, k=key, vl=val_lbl, f=fmt: self._on_setting_change(k, v, vl, f),
            )
            slider.set(profile[key])
            slider.pack(side="left", fill="x", expand=True, padx=12)

        slider_row("mouse_sensitivity", 0.1, 3.0, 58)
        slider_row("mouse_curve", 0.5, 3.0, 50)
        slider_row("mouse_deadzone", 0.0, 0.3, 30)
        slider_row("stick_decay_ms", 20, 300, 28, fmt="{:.0f}")

        invert_row = ctk.CTkFrame(body, fg_color="transparent")
        invert_row.pack(fill="x", pady=10)
        self.invert_var = tk.BooleanVar(value=profile["invert_y"])
        ctk.CTkCheckBox(
            invert_row, text=rules.SETTING_LABELS["invert_y"], variable=self.invert_var,
            onvalue=True, offvalue=False, font=(T["font_family"], 12), text_color=T["text_secondary"],
            fg_color=T["accent"], hover_color=T["accent_hover"], border_color=T["border_strong"],
            command=lambda: providers.set_setting("invert_y", self.invert_var.get()),
        ).pack(side="left")

        toggle_row = ctk.CTkFrame(body, fg_color="transparent")
        toggle_row.pack(fill="x", pady=10)
        ctk.CTkLabel(toggle_row, text=rules.SETTING_LABELS["toggle_key"], font=(T["font_family"], 12),
                    text_color=T["text_secondary"], width=180, anchor="w").pack(side="left")
        self.toggle_key_lbl = ctk.CTkLabel(toggle_row, text=profile["toggle_key"].upper(),
                                          font=(T["mono_family"], 12, "bold"), text_color=T["text_primary"])
        self.toggle_key_lbl.pack(side="left", padx=12)
        ctk.CTkButton(
            toggle_row, text="Change", height=30, corner_radius=6, font=(T["font_family"], 11),
            fg_color=T["neutral_fill"], hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
            command=self._change_toggle_key,
        ).pack(side="left")

    def _on_setting_change(self, key, value, val_lbl, fmt):
        if key == "invert_y":
            value = bool(value)
        providers.set_setting(key, value)
        val_lbl.configure(text=fmt.format(value))

    def _change_toggle_key(self):
        win = ctk.CTkToplevel(self)
        win.title("Set pause/resume key")
        win.geometry("300x110")
        win.configure(fg_color=T["bg_root"])
        self._apply_window_icon(win)
        win.transient(self)
        ctk.CTkLabel(win, text="Press any key...", font=(T["font_family"], 13, "bold"),
                     text_color=T["text_primary"]).pack(pady=(22, 10))

        def on_press(key):
            name = engine.key_name(key)
            listener.stop()
            if name:
                providers.set_setting("toggle_key", name)
                try:
                    self.after(0, lambda: (self.toggle_key_lbl.configure(text=name.upper()), win.destroy()))
                except Exception:
                    pass

        listener = pynput_keyboard.Listener(on_press=on_press)
        listener.start()
        win.protocol("WM_DELETE_WINDOW", lambda: (listener.stop(), win.destroy()))

    # ---- Profiles tab -------------------------------------------------------------------
    def _build_profiles(self):
        pad = 28
        ctk.CTkLabel(self.workspace, text="Profiles", font=(T["font_family"], 19, "bold"),
                     text_color=T["text_primary"]).grid(row=0, column=0, sticky="w", padx=pad, pady=(26, 16))

        toolbar = ctk.CTkFrame(self.workspace, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, 10))
        for label, cmd in (
            ("Load", self._load_selected_profile),
            ("Save as new...", self._save_profile_as),
            ("Delete", self._delete_selected_profile),
        ):
            ctk.CTkButton(
                toolbar, text=label, height=36, corner_radius=8, font=(T["font_family"], 12),
                fg_color=T["neutral_fill"], hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
                command=cmd,
            ).pack(side="left", padx=(0, 8))

        self.profile_list = tk.Listbox(
            self.workspace, bg=T["bg_card"], fg=T["text_primary"], selectbackground=T["bg_selected"],
            selectforeground=T["text_primary"], highlightthickness=0, bd=0, font=(T["font_family"], 12),
            activestyle="none",
        )
        self.profile_list.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, 20))
        self.workspace.grid_rowconfigure(2, weight=1)
        self._reload_profiles_list()

    def _reload_profiles_list(self):
        self.profile_list.delete(0, "end")
        current = providers.get_current_profile_name()
        for i, name in enumerate(providers.list_profiles()):
            label = f"{name}  (active)" if name == current else name
            self.profile_list.insert("end", label)
            if name == current:
                self.profile_list.itemconfig(i, fg=T["accent"])

    def _selected_profile_name(self):
        sel = self.profile_list.curselection()
        if not sel:
            return None
        text = self.profile_list.get(sel[0])
        return text.replace("  (active)", "")

    def _load_selected_profile(self):
        name = self._selected_profile_name()
        if not name:
            self._set_status("Select a profile first", "warn")
            return
        ok, msg = providers.load_profile(name)
        self._set_status(msg, "ok" if ok else "warn")
        self._reload_profiles_list()

    def _save_profile_as(self):
        dialog = ctk.CTkInputDialog(text="New profile name:", title="Save profile as")
        name = dialog.get_input()
        if not name:
            return
        ok, msg = providers.save_profile_as(name)
        self._set_status(msg, "ok" if ok else "warn")
        self._reload_profiles_list()

    def _delete_selected_profile(self):
        name = self._selected_profile_name()
        if not name:
            self._set_status("Select a profile first", "warn")
            return
        ok, msg = providers.delete_profile(name)
        self._set_status(msg, "ok" if ok else "warn")
        self._reload_profiles_list()

    # ---- About + live polling ------------------------------------------------------------
    def _show_about(self):
        info = providers.get_about_info()
        from vgamepad import VX360Gamepad
        try:
            VX360Gamepad()
            driver = "ViGEmBus driver detected"
        except Exception as exc:
            driver = f"ViGEmBus driver NOT detected ({exc})"
        lines = [
            f"{APP_SCHEMA['brand_title']}  {APP_SCHEMA['brand_subtitle']}",
            f"Engine {info['engine']} / ruleset {info['ruleset']}",
            "",
            "What it does",
            "  Reads your keyboard and mouse and drives a virtual Xbox 360 controller",
            "  (via the ViGEmBus driver). Any game that already supports a gamepad will",
            "  see normal controller input - nothing is injected into the game itself.",
            "",
            "What it does NOT do",
            "  - It does not read, modify or inject into any game process or file.",
            "  - It does not work online/competitive-mode restrictions some games place",
            "    on input-remapping tools - check the game's own rules before using it there.",
            "",
            driver,
            "",
            f"Data folder   {info['data_dir']}",
        ]
        win = ctk.CTkToplevel(self)
        win.title("About KeyJoy")
        win.geometry("640x420")
        win.configure(fg_color=T["bg_root"])
        self._apply_window_icon(win)
        win.transient(self)
        box = ctk.CTkTextbox(win, fg_color=T["bg_card"], text_color=T["text_primary"],
                             font=(T["mono_family"], 11), wrap="word")
        box.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")
        ctk.CTkButton(win, text="Close", height=34, fg_color=T["neutral_fill"],
                     hover_color=T["neutral_fill_hover"], text_color=T["text_primary"],
                     command=win.destroy).pack(pady=(0, 16))

    def _schedule_poll(self):
        try:
            status = providers.get_status()
            self._set_status(status["text"], status["level"])
            if hasattr(self, "start_btn"):
                self._refresh_control_buttons()
            if self.current_section == "control" and hasattr(self, "left_canvas"):
                self._draw_stick(self.left_canvas, *status["left_stick"])
                self._draw_stick(self.right_canvas, *status["right_stick"])
                pressed = set(status["pressed_buttons"])
                for name, chip in self._button_chips.items():
                    on = name in pressed
                    chip.configure(
                        fg_color=T["accent"] if on else T["neutral_fill"],
                        text_color="#06201c" if on else T["text_secondary"],
                    )
        except Exception:
            pass
        self.after(APP_SCHEMA["refresh_interval_ms"], self._schedule_poll)
