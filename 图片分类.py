# -*- coding: utf-8 -*-
"""
图片分类工具
- 左侧：选择源目录，以「树形」展示其下目录与图片文件（可展开/收起）；
        点图片文件即预览，在预览窗口按 Delete 删除到回收站
- 中间：预览区。← / → 翻看；↑ 向右旋转90°，↓ 向左旋转90°
        （旋转会随当前图片保存进目标文件）
- 右侧：选择「根目录」，以树形展示其下目录与文件（可展开/收起）；
        把中间图片拖到某个目录节点即移动/复制进去（自动重命名避免覆盖，无弹窗）；
        拖拽前可在「新文件名」框修改文件名
- 最右（常用文件名）：按目标目录管理「常用文件名」预设（一个目录可对应多个）；
        选中某目录即定位到它的预设，单击预设名即把该「文件名文字」复制到剪贴板（不再拷贝文件）；
        下面可「增加 / 删除」预设；预设持久化到 presets.json
- 应用设置（上次选择的源目录 / 目标根目录）持久化到 settings.json（同目录），
        下次打开自动恢复，无需重新选择目录
"""
import os
import sys
import json
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
from PIL import Image, ImageTk
from send2trash import send2trash

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff"}


class ImageClassifier(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("图片分类工具")
        self.geometry("1400x720")

        # ---- 状态 ----
        self.source_dir = ""
        self.target_root = ""
        self.loaded_src = set()      # 已加载子节点的「左侧源树」目录 iid
        self.loaded = set()          # 已加载子节点的「右侧目标树」目录 iid
        self.files = []              # 所有图片文件完整路径（用于翻看/删除，递归收集）
        self.index = -1
        self.current = None
        self.rot = 0                 # 当前图片旋转角度
        self.photo = None
        self._sel_before = ()
        self.drag = {"press": False, "moved": False, "x": 0, "y": 0}
        # 配置文件路径：打包成 exe 后用 exe 所在目录（sys.executable），否则用脚本目录
        app_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) \
            else os.path.dirname(os.path.abspath(__file__))
        # 常用文件名预设：{目录绝对路径: [文件名1, 文件名2, ...]}，持久化到 presets.json
        self.presets_file = os.path.join(app_dir, "presets.json")
        self.presets = {}
        self._load_presets()

        # 应用设置：上次选择的源目录 / 目标根目录，持久化到 settings.json（同程序目录）
        self.settings_file = os.path.join(app_dir, "settings.json")
        self.settings = {}
        self._load_settings()

        self._build_ui()
        self._bind_keys()
        self._restore_settings()   # 重新打开时自动恢复上次选择的目录

    # ============ UI 构建 ============
    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(side="top", fill="x", padx=8, pady=6)
        ttk.Button(top, text="选择源目录", command=self.choose_source).pack(side="left")
        self.move_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="移动(否则复制)", variable=self.move_var).pack(side="left", padx=6)
        self.status = ttk.Label(top, text="请选择源目录与右侧根目录")
        self.status.pack(side="left", padx=12)

        main = ttk.PanedWindow(self, orient="horizontal")
        main.pack(side="top", fill="both", expand=True, padx=8, pady=4)

        # ---- 左栏：源目录树 ----
        left = ttk.Frame(main, width=260)
        ttk.Label(left, text="源目录（树）", anchor="w").pack(fill="x", padx=4, pady=2)
        self.tree_src = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree_src.pack(fill="both", expand=True, padx=4, pady=2)
        self.tree_src.bind("<<TreeviewOpen>>", self.on_src_open)
        self.tree_src.bind("<<TreeviewSelect>>", self.on_src_select)
        main.add(left, weight=1)

        # ---- 中栏：预览 ----
        mid = ttk.Frame(main)
        self.canvas = tk.Canvas(mid, bg="#1e1e1e", highlightthickness=0, takefocus=1)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_drag_start)
        self.canvas.bind("<Configure>", lambda e: self.show_image())
        bar = ttk.Frame(mid)
        bar.pack(fill="x")
        ttk.Button(bar, text="保存旋转", command=self._save_rotation).pack(side="left", padx=4, pady=2)
        ttk.Button(bar, text="删除到回收站", command=self._delete_current).pack(side="left", padx=4, pady=2)
        self.info = ttk.Label(mid, text="", anchor="center")
        self.info.pack(fill="x")
        main.add(mid, weight=3)

        # ---- 右栏：目标目录树 + 拖拽落区 ----
        right = tk.Frame(main, bg="#f5f5f5", width=300)
        ttk.Button(right, text="选择根目录", command=self.choose_target_root).pack(fill="x", padx=6, pady=(6, 0))
        self.root_path_lbl = ttk.Label(right, text="(未选择)", anchor="w", foreground="gray")
        self.root_path_lbl.pack(fill="x", padx=6)
        ttk.Button(right, text="+ 新建子目录", command=self.new_subdir).pack(fill="x", padx=6, pady=(4, 0))
        self.tree = ttk.Treeview(right, show="tree", selectmode="browse")
        self.tree.pack(fill="both", expand=True, padx=6, pady=4)
        self.tree.bind("<<TreeviewOpen>>", self.on_tree_open)
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.sel_lbl = ttk.Label(right, text="未选中目录", anchor="w", foreground="gray")
        self.sel_lbl.pack(fill="x", padx=6)
        ttk.Label(right, text="新文件名:", anchor="w").pack(fill="x", padx=6, pady=(6, 0))
        self.rename_var = tk.StringVar()
        self.rename_entry = ttk.Entry(right, textvariable=self.rename_var)
        self.rename_entry.pack(fill="x", padx=6, pady=2)
        # 点击输入框：默认全选，方便直接改文件名
        self.rename_entry.bind("<FocusIn>", lambda e: self.rename_entry.select_range(0, tk.END))
        # 回车：用当前新文件名把文件拷贝到右侧选中的目录
        self.rename_entry.bind("<Return>", self._enter_rename)
        ttk.Button(right, text="移动到选中目录(重命名)", command=self.drop_selected).pack(fill="x", padx=6, pady=4)
        self.right_frame = right
        main.add(right, weight=1)

        # ---- 最右栏：常用文件名（按目标目录）----
        pre = ttk.Frame(main, width=220)
        ttk.Label(pre, text="常用文件名（当前目录）", anchor="w").pack(fill="x", padx=4, pady=2)
        self.preset_list = tk.Listbox(pre, exportselection=False)
        self.preset_list.pack(fill="both", expand=True, padx=4, pady=2)
        # 单击预设名：把当前图片以该文件名拷贝到右侧选中的目录
        self.preset_list.bind("<ButtonRelease-1>", self.on_preset_click)
        addf = ttk.Frame(pre)
        addf.pack(fill="x", padx=4, pady=4)
        self.preset_var = tk.StringVar()
        ttk.Entry(addf, textvariable=self.preset_var).pack(fill="x", pady=2)
        ttk.Button(addf, text="增加", command=self.add_preset).pack(fill="x", pady=2)
        ttk.Button(addf, text="删除", command=self.del_preset).pack(fill="x", pady=2)
        main.add(pre, weight=1)

        ttk.Label(self, text="← / → 翻看   ·   ↑ 向右旋转90°   ↓ 向左旋转90°   ·   Delete 删到回收站   ·   Ctrl+S 保存旋转   ·   中间图片拖到右侧目录节点即可分类   ·   最右栏单击常用文件名即复制该文字到剪贴板",
                  foreground="gray").pack(side="bottom", fill="x", padx=8, pady=2)

        self.bind_all("<Motion>", self.on_drag_motion)
        self.bind_all("<ButtonRelease-1>", self.on_drag_release)

    # ============ 键盘 ============
    def _bind_keys(self):
        # 方向键统一作用于「预览窗口」：← → 翻看，↑ 向右旋转，↓ 向左旋转
        # 同时绑在画布/左树/右树/顶层，并 return "break" 阻止左右两栏自身的方向键导航
        for w in (self, self.canvas, self.tree_src, self.tree):
            w.bind("<Left>", self._arrow)
            w.bind("<Right>", self._arrow)
            w.bind("<Up>", self._arrow)
            w.bind("<Down>", self._arrow)
            w.bind("<Delete>", self._delete_key)
        self.bind("<Control-s>", self._save_rotation)

    def _arrow(self, event):
        foc = self.focus_get()
        if isinstance(foc, (tk.Entry, ttk.Entry)):
            return  # 正在改文件名时，方向键留给输入框移动光标
        if event.keysym == "Left":
            self.nav(-1)
        elif event.keysym == "Right":
            self.nav(1)
        elif event.keysym == "Up":
            self.rotate(90)    # 向右旋转 90°
        elif event.keysym == "Down":
            self.rotate(-90)   # 向左旋转 90°
        return "break"

    def _delete_key(self, event):
        foc = self.focus_get()
        if isinstance(foc, (tk.Entry, ttk.Entry)):
            return  # 在文件名输入框里 Delete 用于删字，不触发删除图片
        self._delete_current()
        return "break"

    # ============ 源目录（左侧树）============
    def choose_source(self):
        d = filedialog.askdirectory(initialdir=self.source_dir or os.getcwd())
        if not d:
            return
        self._open_source(d)

    def _open_source(self, d):
        self.source_dir = d
        self.files = self._collect_images(d)
        self.loaded_src.clear()
        self.tree_src.delete(*self.tree_src.get_children())
        self.tree_src.insert("", "end", iid=d,
                             text=os.path.basename(d.rstrip("/\\")) or d)
        # 不自动展开：仅当目录下有内容时放占位子节点，点 + 才懒加载
        try:
            has = any(True for _ in os.scandir(d))
        except Exception:
            has = False
        if has:
            self.tree_src.insert(d, "end", iid=d + "##dummy", text="…")
        self.tree_src.see(d)
        if self.files:
            self.select_index(0)
        else:
            self.status.config(text="源目录中没有图片")
        self._save_settings()   # 记住本次选择的源目录

    def _collect_images(self, d):
        res = []
        for root, dirs, files in os.walk(d):
            dirs.sort()
            for f in sorted(files):
                if os.path.splitext(f)[1].lower() in IMAGE_EXTS:
                    res.append(os.path.join(root, f))
        return res

    def _load_src_children(self, parent_iid):
        if parent_iid in self.loaded_src:
            return
        for c in self.tree_src.get_children(parent_iid):
            self.tree_src.delete(c)
        try:
            entries = sorted(os.listdir(parent_iid))
        except Exception:
            self.loaded_src.add(parent_iid)
            return
        dirs = [e for e in entries if os.path.isdir(os.path.join(parent_iid, e))]
        imgs = [e for e in entries
                if os.path.isfile(os.path.join(parent_iid, e))
                and os.path.splitext(e)[1].lower() in IMAGE_EXTS]
        for name in dirs:
            p = os.path.join(parent_iid, name)
            has_child = False
            try:
                has_child = any(True for _ in os.scandir(p))
            except Exception:
                has_child = False
            self.tree_src.insert(parent_iid, "end", iid=p, text=name)
            if has_child:
                self.tree_src.insert(p, "end", iid=p + "##dummy", text="…")
        for name in imgs:
            p = os.path.join(parent_iid, name)
            self.tree_src.insert(parent_iid, "end", iid=p, text=name)
        self.loaded_src.add(parent_iid)

    def on_src_open(self, event):
        sel = self.tree_src.selection()
        if sel:
            self._load_src_children(sel[0])

    def on_src_select(self, event):
        sel = self.tree_src.selection()
        if not sel:
            return
        p = sel[0]
        if (os.path.isfile(p)
                and os.path.splitext(p)[1].lower() in IMAGE_EXTS):
            self.select_path(p)

    # ============ 目标根目录（右侧树）============
    def choose_target_root(self):
        d = filedialog.askdirectory(initialdir=self.target_root or os.getcwd())
        if not d:
            return
        self._open_target_root(d)

    def _open_target_root(self, d):
        self.target_root = d
        self.root_path_lbl.config(text=d)
        self.tree.delete(*self.tree.get_children())
        self.loaded.clear()
        self.tree.insert("", "end", iid=d,
                         text=os.path.basename(d.rstrip("/\\")) or d, open=False)
        # 不自动展开：仅当目录下有内容时放一个占位子节点，点 + 才懒加载
        try:
            has = any(True for _ in os.scandir(d))
        except Exception:
            has = False
        if has:
            self.tree.insert(d, "end", iid=d + "##dummy", text="…")
        self.tree.see(d)
        self._refresh_presets(None)   # 切换根目录后清空常用文件名列表
        self._save_settings()   # 记住本次选择的目标根目录

    def _load_children(self, parent_iid):
        if parent_iid in self.loaded:
            return
        for c in self.tree.get_children(parent_iid):
            self.tree.delete(c)
        try:
            entries = sorted(os.listdir(parent_iid))
        except Exception:
            self.loaded.add(parent_iid)
            return
        dirs = [e for e in entries if os.path.isdir(os.path.join(parent_iid, e))]
        files = [e for e in entries if os.path.isfile(os.path.join(parent_iid, e))]
        for name in dirs:
            p = os.path.join(parent_iid, name)
            has_child = False
            try:
                has_child = any(True for _ in os.scandir(p))
            except Exception:
                has_child = False
            self.tree.insert(parent_iid, "end", iid=p, text=name)
            if has_child:
                self.tree.insert(p, "end", iid=p + "##dummy", text="…")
        for name in files:
            p = os.path.join(parent_iid, name)
            self.tree.insert(parent_iid, "end", iid=p, text=name)
        self.loaded.add(parent_iid)

    def on_tree_open(self, event):
        sel = self.tree.selection()
        if sel:
            self._load_children(sel[0])

    def on_tree_select(self, event):
        f = self._selected_folder()
        self.sel_lbl.config(text=f"→ {os.path.basename(f)}" if f else "未选中目录")
        self._refresh_presets(f)   # 选中目录即定位到它的常用文件名预设

    def _selected_folder(self):
        sel = self.tree.selection()
        if not sel:
            return None
        p = sel[0]
        if os.path.isdir(p):
            return p
        return os.path.dirname(p)

    def new_subdir(self):
        parent = self._selected_folder() or self.target_root
        if not parent:
            messagebox.showwarning("提示", "请先选择根目录")
            return
        name = simpledialog.askstring("新建子目录", "请输入目录名称:", parent=self)
        if not name:
            return
        name = name.strip().strip("/\\")
        if not name:
            return
        path = os.path.join(parent, name)
        if os.path.exists(path):
            messagebox.showwarning("提示", "该目录已存在")
            return
        try:
            os.makedirs(path)
        except Exception as e:
            messagebox.showerror("错误", f"创建失败: {e}")
            return
        self._refresh_node(parent, open_it=True)
        try:
            self.tree.selection_set(path)
        except tk.TclError:
            pass

    # ============ 常用文件名预设（按目录）============
    def _load_presets(self):
        try:
            if os.path.exists(self.presets_file):
                with open(self.presets_file, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self.presets = data
        except Exception:
            self.presets = {}

    def _save_presets(self):
        try:
            with open(self.presets_file, "w", encoding="utf-8") as fh:
                json.dump(self.presets, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ============ 应用设置（源目录 / 目标根目录）============
    def _load_settings(self):
        # 读取上次选择的源目录与目标根目录；不存在或非法则忽略
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self.settings = data
        except Exception:
            self.settings = {}

    def _save_settings(self):
        # 写入当前源目录与目标根目录，下次打开自动恢复
        self.settings["source_dir"] = self.source_dir
        self.settings["target_root"] = self.target_root
        try:
            with open(self.settings_file, "w", encoding="utf-8") as fh:
                json.dump(self.settings, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _restore_settings(self):
        # 重新打开时：若上次目录仍存在，则自动加载（不弹对话框），目录保持收起
        sd = self.settings.get("source_dir", "")
        if sd and os.path.isdir(sd):
            self._open_source(sd)
        tr = self.settings.get("target_root", "")
        if tr and os.path.isdir(tr):
            self._open_target_root(tr)

    def _refresh_presets(self, folder):
        self.preset_list.delete(0, tk.END)
        if folder and folder in self.presets:
            for n in self.presets[folder]:
                self.preset_list.insert(tk.END, n)

    def add_preset(self):
        f = self._selected_folder()
        if not f:
            messagebox.showwarning("提示", "请先在右侧选中一个目录节点")
            return
        name = self.preset_var.get().strip()
        if not name:
            return
        # 只存文件名主体（落盘时统一用原图后缀，避免后缀被改）
        name = os.path.splitext(name)[0]
        self.presets.setdefault(f, [])
        if name not in self.presets[f]:
            self.presets[f].append(name)
        self._save_presets()
        self.preset_var.set("")
        self._refresh_presets(f)

    def del_preset(self):
        f = self._selected_folder()
        sel = self.preset_list.curselection()
        if not f or not sel:
            return
        i = sel[0]
        if f in self.presets and 0 <= i < len(self.presets[f]):
            self.presets[f].pop(i)
            if not self.presets[f]:
                self.presets.pop(f, None)
            self._save_presets()
            self._refresh_presets(f)

    def on_preset_click(self, event):
        # 单击预设名：仅把该文件名「文字」复制到剪贴板（不再自动把文件拷贝进目录）
        sel = self.preset_list.curselection()
        if not sel:
            return
        name = self.preset_list.get(sel[0])
        self.clipboard_clear()
        self.clipboard_append(name)
        # 顺带填入「新文件名」框，方便后续手动拖拽 / 回车分类（不会自动拷贝文件）
        self.rename_var.set(name)
        self.status.config(text=f"已复制文件名到剪贴板：{name}")

    # ============ 导航与预览 ============
    def nav(self, delta):
        if not self.files:
            return
        n = (self.index + delta) % len(self.files)
        self.select_index(n)

    def rotate(self, deg):
        if not self.current:
            return
        self.rot = (self.rot + deg) % 360
        self.show_image()

    def _delete_current(self):
        if not self.current:
            return
        path = self.current
        try:
            send2trash(path)   # 移到回收站，可恢复
        except Exception as e:
            messagebox.showerror("错误", f"删除失败: {e}")
            return
        i = self.index
        self.files.pop(i)
        if self.tree_src.exists(path):
            self.tree_src.delete(path)
        self.status.config(text=f"已移至回收站: {os.path.basename(path)}")
        if self.files:
            self.select_index(min(i, len(self.files) - 1))
        else:
            self._clear_current()

    def _save_rotation(self, event=None):
        if not self.current:
            return
        if self.rot == 0:
            self.status.config(text="当前图片未旋转")
            return
        try:
            img = Image.open(self.current).rotate(self.rot, expand=True)
            if os.path.splitext(self.current)[1].lower() in (".jpg", ".jpeg"):
                img.save(self.current, quality=95)
            else:
                img.save(self.current)
        except Exception as e:
            messagebox.showerror("错误", f"保存失败: {e}")
            return
        self.rot = 0
        self.show_image()
        self.update_info()
        self.status.config(text=f"已保存旋转: {os.path.basename(self.current)}")

    def select_index(self, i):
        if not self.files or i < 0 or i >= len(self.files):
            return
        self.index = i
        self.current = self.files[i]
        self.rot = 0
        self._reveal_in_src_tree(self.current)
        self.rename_var.set(os.path.splitext(os.path.basename(self.current))[0])  # 只显示文件名（不含后缀）
        self.show_image()
        self.update_info()

    def select_path(self, p):
        if p not in self.files:
            # 不在已收集列表里（理论上不应发生），尝试定位
            if p in self._collect_images(self.source_dir):
                self.files = self._collect_images(self.source_dir)
            else:
                return
        self.index = self.files.index(p)
        self.current = p
        self.rot = 0
        self.rename_var.set(os.path.splitext(os.path.basename(p))[0])  # 只显示文件名（不含后缀）
        self.show_image()
        self.update_info()

    def _reveal_in_src_tree(self, path):
        if not self.source_dir or not self.tree_src.exists(self.source_dir):
            return
        # 展开从源根到文件父目录的所有祖先目录（懒加载）
        rel = os.path.relpath(os.path.dirname(path), self.source_dir)
        if rel != ".":
            cur = self.source_dir
            for part in rel.split(os.sep):
                cur = os.path.join(cur, part)
                if self.tree_src.exists(cur):
                    self._load_src_children(cur)
                    self.tree_src.item(cur, open=True)
        if self.tree_src.exists(path):
            self.tree_src.selection_set(path)
            self.tree_src.see(path)

    def show_image(self):
        if not self.current or not os.path.exists(self.current):
            self.canvas.delete("all")
            return
        try:
            img = Image.open(self.current)
            if self.rot:
                img = img.rotate(self.rot, expand=True)
        except Exception:
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w < 2 or h < 2:
            return
        img_w, img_h = img.size
        scale = min(w / img_w, h / img_h)
        new_w, new_h = max(1, int(img_w * scale)), max(1, int(img_h * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(w // 2, h // 2, image=self.photo, anchor="center")

    def update_info(self):
        if self.current:
            self.info.config(text=f"{os.path.basename(self.current)}  ({self.index + 1}/{len(self.files)})"
                                  + (f"  旋转{self.rot}°" if self.rot else ""))
            self.status.config(text=f"源: {self.source_dir}")

    # ============ 拖拽 ============
    def on_drag_start(self, event):
        self.canvas.focus_set()   # 点击图片即把焦点放到预览窗口，方向键只控制预览
        if not self.current:
            return
        self.drag["press"] = True
        self.drag["moved"] = False
        self.drag["x"] = event.x_root
        self.drag["y"] = event.y_root
        self._sel_before = self.tree.selection()

    def on_drag_motion(self, event):
        if not self.drag["press"]:
            return
        dx = event.x_root - self.drag["x"]
        dy = event.y_root - self.drag["y"]
        if not self.drag["moved"] and (dx * dx + dy * dy) > 25:
            self.drag["moved"] = True
        if self.drag["moved"]:
            self._highlight(self._folder_at(event))

    def on_drag_release(self, event):
        if not self.drag["press"]:
            return
        self.drag["press"] = False
        if self.drag["moved"]:
            folder = self._folder_at(event)
            if folder:
                self.drop_into(folder)
            else:
                # 没落在目录节点上：恢复拖拽前的选择
                self.tree.selection_remove(*self.tree.selection())
                if self._sel_before:
                    try:
                        self.tree.selection_set(self._sel_before)
                    except tk.TclError:
                        pass
                if self._over_right(event):
                    self.status.config(text="请拖到具体的目录节点上")
        self._highlight(None)
        self.drag["moved"] = False

    def _folder_at(self, event):
        rx = self.tree.winfo_rootx()
        ry = self.tree.winfo_rooty()
        rw = self.tree.winfo_width()
        rh = self.tree.winfo_height()
        if not (rx <= event.x_root <= rx + rw and ry <= event.y_root <= ry + rh):
            return None
        ly = event.y_root - ry
        item = self.tree.identify_row(ly)
        if not item:
            return None
        if os.path.isdir(item):
            return item
        return os.path.dirname(item)

    def _over_right(self, event):
        rx = self.right_frame.winfo_rootx()
        ry = self.right_frame.winfo_rooty()
        rw = self.right_frame.winfo_width()
        rh = self.right_frame.winfo_height()
        return (rx <= event.x_root <= rx + rw) and (ry <= event.y_root <= ry + rh)

    def _highlight(self, path):
        self.tree.selection_remove(*self.tree.selection())
        if path:
            try:
                self.tree.selection_set(path)
                self.tree.see(path)
            except tk.TclError:
                pass
        self.right_frame.config(bg="#cfe8ff" if path else "#f5f5f5")
        self.canvas.config(cursor="hand2" if path else "")

    # ============ 移动 / 复制 + 重命名 ============
    def _resolve_name(self):
        # 只改文件名，后缀名始终用原文件后缀，不随输入改变
        base = self.rename_var.get().strip()
        if not base:
            base = os.path.splitext(os.path.basename(self.current))[0]
        base = os.path.splitext(base)[0]   # 去掉用户输入里可能带的后缀，保证后缀不变
        ext = os.path.splitext(self.current)[1]
        return base + ext

    def _unique_dst(self, folder, name):
        base, ext = os.path.splitext(name)
        cand = os.path.join(folder, name)
        i = 1
        while os.path.exists(cand):
            cand = os.path.join(folder, f"{base}_{i}{ext}")
            i += 1
        return cand

    def drop_into(self, folder, force_copy=False):
        if not self.current or not folder or not os.path.isdir(folder):
            return
        name = self._resolve_name()
        dst = self._unique_dst(folder, name)
        # force_copy=True（回车）时忽略「移动」勾选，强制拷贝；其余场景按勾选决定
        move = self.move_var.get() and not force_copy
        try:
            if self.rot == 0:
                if move:
                    shutil.move(self.current, dst)
                else:
                    shutil.copy2(self.current, dst)
            else:
                img = Image.open(self.current).rotate(self.rot, expand=True)
                img.save(dst)
                if move:
                    try:
                        os.remove(self.current)
                    except Exception:
                        pass
        except Exception as e:
            messagebox.showerror("错误", f"操作失败: {e}")
            return

        self._refresh_node(folder, open_it=False)   # 拖入后不自动展开目录
        if move:
            # 从源列表与左侧树中移除当前文件
            if self.current in self.files:
                self.index = self.files.index(self.current)
                self.files.pop(self.index)
            if self.tree_src.exists(self.current):
                self.tree_src.delete(self.current)
            if self.files:
                self.select_index(min(self.index, len(self.files) - 1))
            else:
                self._clear_current()

    def _enter_rename(self, event=None):
        # 回车：用当前「新文件名」把文件拷贝（按需求强制拷贝）到右侧选中的目录
        f = self._selected_folder()
        if not f:
            messagebox.showwarning("提示", "请先在右侧选中一个目录节点")
            return
        self.drop_into(f, force_copy=True)

    def _refresh_node(self, folder, open_it=False):
        if not self.tree.exists(folder):
            return
        self.loaded.discard(folder)   # 标记未加载，下次展开会重扫磁盘（含刚拖入的文件）
        # 收起且未要求展开：保持收起，不加载子项（拖入后不自动打开目录）
        if not open_it and not self.tree.item(folder, "open"):
            return
        for c in self.tree.get_children(folder):
            self.tree.delete(c)
        self._load_children(folder)
        if open_it:
            self.tree.item(folder, open=True)
        self.tree.see(folder)

    def drop_selected(self):
        f = self._selected_folder()
        if not f:
            messagebox.showwarning("提示", "请先在右侧选中一个目录节点")
            return
        self.drop_into(f)

    def _clear_current(self):
        self.current = None
        self.index = -1
        self.rot = 0
        self.canvas.delete("all")
        self.info.config(text="")
        self.rename_var.set("")


if __name__ == "__main__":
    ImageClassifier().mainloop()
