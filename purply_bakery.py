"""
Purply Bakery - Tkinter GUI (Final + Admin)
Save as: purply_bakery.py
Requirements: Python 3.x, (optional) Pillow for better image handling: pip install pillow

Usage:
- Ensure an `images/` folder exists next to this file. Put your cake images there (e.g. chocolate.png).
- Run: python purply_bakery.py
- Default cashier: username=kasir password=123
"""

from __future__ import annotations
import os
import sqlite3
import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import List, Optional

# Optional imaging
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

DB_FILE = "purply_bakery.db"
IMAGES_DIR = "images"
DISCOUNT_RATE = 0.10  # 10% automatic discount


# -------------------------
# Utility
# -------------------------
def format_currency(amount: int) -> str:
    return f"Rp {amount:,}"

def today_date_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d")


# -------------------------
# Database wrapper
# -------------------------
class BakeryDatabase:
    def __init__(self, path: str = DB_FILE):
        self.path = path
        self.conn = sqlite3.connect(self.path)
        self.cur = self.conn.cursor()
        self._create_tables()
        self._ensure_default_data()

    def _create_tables(self):
        self.cur.execute("""
            CREATE TABLE IF NOT EXISTS kasir (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT
            )
        """)
        self.cur.execute("""
            CREATE TABLE IF NOT EXISTS menu_kue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT,
                harga INTEGER,
                image TEXT
            )
        """)
        self.cur.execute("""
            CREATE TABLE IF NOT EXISTS transaksi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pembeli TEXT,
                total INTEGER,
                tanggal TEXT
            )
        """)
        self.conn.commit()

    def _ensure_default_data(self):
        # Ensure at least one cashier exists
        self.cur.execute("SELECT COUNT(*) FROM kasir")
        if self.cur.fetchone()[0] == 0:
            # Default cashier: username kasir, password 123
            self.add_cashier("kasir", "123")

        # Ensure default menu if empty
        self.cur.execute("SELECT COUNT(*) FROM menu_kue")
        if self.cur.fetchone()[0] == 0:
            default_menu = [
                ("Chocolate Cake", 25000, os.path.join(IMAGES_DIR, "chocolate.png")),
                ("Red Velvet", 30000, os.path.join(IMAGES_DIR, "red_velvet.png")),
                ("Cheesecake", 35000, os.path.join(IMAGES_DIR, "cheesecake.png")),
                ("Matcha Cake", 28000, os.path.join(IMAGES_DIR, "matcha.png")),
            ]
            self.cur.executemany("INSERT INTO menu_kue(nama, harga, image) VALUES (?, ?, ?)", default_menu)
            self.conn.commit()

    # Cashier methods
    def add_cashier(self, username: str, password: str) -> None:
        self.cur.execute("INSERT OR IGNORE INTO kasir(username, password) VALUES (?, ?)", (username, password))
        self.conn.commit()

    def validate_cashier(self, username: str, password: str) -> bool:
        self.cur.execute("SELECT * FROM kasir WHERE username=? AND password=?", (username, password))
        return self.cur.fetchone() is not None

    # Menu methods
    def get_all_cakes(self) -> List[tuple]:
        self.cur.execute("SELECT id, nama, harga, image FROM menu_kue ORDER BY id")
        return self.cur.fetchall()

    def add_cake(self, nama: str, harga: int, image: Optional[str]) -> None:
        self.cur.execute("INSERT INTO menu_kue(nama, harga, image) VALUES (?, ?, ?)", (nama, harga, image))
        self.conn.commit()

    def update_cake(self, id_: int, nama: str, harga: int, image: Optional[str]) -> None:
        self.cur.execute("UPDATE menu_kue SET nama=?, harga=?, image=? WHERE id=?", (nama, harga, image, id_))
        self.conn.commit()

    def delete_cake(self, id_: int) -> None:
        self.cur.execute("DELETE FROM menu_kue WHERE id=?", (id_,))
        self.conn.commit()

    # Transaction methods
    def save_transaction(self, pembeli: str, total: int) -> None:
        # Save only date part for simple daily report matching
        tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
        self.cur.execute("INSERT INTO transaksi(pembeli, total, tanggal) VALUES (?, ?, ?)", (pembeli, total, tanggal))
        self.conn.commit()

    def get_transactions_by_date(self, date_str: str) -> List[tuple]:
        # date_str should be YYYY-MM-DD
        self.cur.execute("SELECT id, pembeli, total, tanggal FROM transaksi WHERE tanggal = ?", (date_str,))
        return self.cur.fetchall()

    def get_all_transactions(self) -> List[tuple]:
        self.cur.execute("SELECT id, pembeli, total, tanggal FROM transaksi ORDER BY id DESC")
        return self.cur.fetchall()

    def delete_transaction(self, id_: int) -> None:
        self.cur.execute("DELETE FROM transaksi WHERE id=?", (id_,))
        self.conn.commit()


# -------------------------
# Domain classes
# -------------------------
class Cake:
    def __init__(self, id_: int, name: str, price: int, image: Optional[str] = None):
        self._id = id_
        self._name = name
        self._price = price
        self._image = image

    # getters
    def get_id(self) -> int:
        return self._id

    def get_name(self) -> str:
        return self._name

    def get_price(self) -> int:
        return self._price

    def get_image(self) -> Optional[str]:
        return self._image

    # setters
    def set_name(self, name: str) -> None:
        if not name:
            raise ValueError("Name cannot be empty")
        self._name = name

    def set_price(self, price: int) -> None:
        if price < 0:
            raise ValueError("Price cannot be negative")
        self._price = price

    def set_image(self, image: Optional[str]) -> None:
        self._image = image


class CartItem:
    def __init__(self, cake: Cake, qty: int = 1):
        self.cake = cake
        self.qty = qty

    def subtotal(self) -> int:
        return self.qty * self.cake.get_price()


class Cart:
    def __init__(self):
        self.items: List[CartItem] = []

    def add_item(self, cake: Cake, qty: int = 1) -> None:
        if qty <= 0:
            raise ValueError("Quantity must be >= 1")
        for it in self.items:
            if it.cake.get_id() == cake.get_id():
                it.qty += qty
                return
        self.items.append(CartItem(cake, qty))

    def remove_item(self, index: int) -> None:
        if 0 <= index < len(self.items):
            self.items.pop(index)

    def clear(self) -> None:
        self.items.clear()

    def total(self) -> int:
        return sum(it.subtotal() for it in self.items)

    def is_empty(self) -> bool:
        return len(self.items) == 0


# -------------------------
# GUI windows
# -------------------------
class LoginWindow(tk.Toplevel):
    def __init__(self, master, db: BakeryDatabase, on_success):
        super().__init__(master)
        self.db = db
        self.on_success = on_success
        self.title("Login Kasir")
        self.geometry("320x220")
        self.configure(bg="#F3E8FB")
        self.resizable(False, False)

        tk.Label(self, text="Login Kasir", font=("Arial", 16, "bold"), bg="#F3E8FB", fg="#4A235A").pack(pady=10)

        tk.Label(self, text="Username", bg="#F3E8FB").pack()
        self.username_entry = tk.Entry(self)
        self.username_entry.pack(pady=4)

        tk.Label(self, text="Password", bg="#F3E8FB").pack()
        self.password_entry = tk.Entry(self, show="*")
        self.password_entry.pack(pady=4)

        btn_frame = tk.Frame(self, bg="#F3E8FB")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Login", bg="#8E44AD", fg="white", command=self.check_login).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_frame, text="Register", bg="#C39BD3", fg="white", command=self.open_register).pack(side=tk.LEFT, padx=6)

    def check_login(self):
        user = self.username_entry.get().strip()
        pwd = self.password_entry.get().strip()
        if not user or not pwd:
            messagebox.showwarning("Peringatan", "Masukkan username dan password")
            return
        if self.db.validate_cashier(user, pwd):
            messagebox.showinfo("Sukses", "Login berhasil")
            # set login state on master
            try:
                self.master.current_user = user
                self.master.logged_in = True
            except Exception:
                pass
            self.on_success(user)
            self.destroy()
        else:
            messagebox.showerror("Gagal", "Username atau password salah")

    def open_register(self):
        RegisterWindow(self, self.db)


class RegisterWindow(tk.Toplevel):
    def __init__(self, master, db: BakeryDatabase):
        super().__init__(master)
        self.db = db
        self.title("Register Kasir")
        self.geometry("320x260")
        self.configure(bg="#F3E8FB")
        self.resizable(False, False)

        tk.Label(self, text="Register Kasir", font=("Arial", 16, "bold"), bg="#F3E8FB", fg="#4A235A").pack(pady=10)
        tk.Label(self, text="Username", bg="#F3E8FB").pack()
        self.username_entry = tk.Entry(self)
        self.username_entry.pack(pady=4)

        tk.Label(self, text="Password", bg="#F3E8FB").pack()
        self.password_entry = tk.Entry(self, show="*")
        self.password_entry.pack(pady=4)

        tk.Label(self, text="Ulangi Password", bg="#F3E8FB").pack()
        self.password2_entry = tk.Entry(self, show="*")
        self.password2_entry.pack(pady=4)

        tk.Button(self, text="Buat Akun", bg="#8E44AD", fg="white", command=self.create_account).pack(pady=10)

    def create_account(self):
        u = self.username_entry.get().strip()
        p = self.password_entry.get().strip()
        p2 = self.password2_entry.get().strip()
        if not u or not p:
            messagebox.showwarning("Peringatan", "Username & password tidak boleh kosong")
            return
        if p != p2:
            messagebox.showwarning("Peringatan", "Password dan konfirmasi tidak cocok")
            return
        try:
            self.db.add_cashier(u, p)
            messagebox.showinfo("Sukses", "Akun kasir berhasil dibuat")
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Gagal membuat akun: {e}")


class ReportWindow(tk.Toplevel):
    def __init__(self, master, db: BakeryDatabase):
        super().__init__(master)
        self.db = db
        self.title("Laporan Penjualan Harian")
        self.geometry("480x400")
        self.configure(bg="#F3E8FB")

        tk.Label(self, text="Laporan Penjualan Harian", font=("Arial", 14, "bold"), bg="#F3E8FB", fg="#4A235A").pack(pady=8)

        date_frame = tk.Frame(self, bg="#F3E8FB")
        date_frame.pack()
        tk.Label(date_frame, text="Tanggal (YYYY-MM-DD):", bg="#F3E8FB").pack(side=tk.LEFT)
        self.date_entry = tk.Entry(date_frame)
        self.date_entry.pack(side=tk.LEFT, padx=6)
        self.date_entry.insert(0, today_date_str())
        tk.Button(date_frame, text="Tampilkan", bg="#8E44AD", fg="white", command=self.show_report).pack(side=tk.LEFT)

        self.text = tk.Text(self, wrap=tk.WORD)
        self.text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def show_report(self):
        date_str = self.date_entry.get().strip()
        if not date_str:
            messagebox.showwarning("Peringatan", "Masukkan tanggal")
            return
        try:
            rows = self.db.get_transactions_by_date(date_str)
            total = sum(r[2] for r in rows)
            self.text.delete(1.0, tk.END)
            self.text.insert(tk.END, f"Laporan untuk {date_str}\nTotal transaksi: {len(rows)}\nTotal pendapatan: {format_currency(total)}\n\n")
            for r in rows:
                self.text.insert(tk.END, f"ID: {r[0]} | Pembeli: {r[1]} | Total: {format_currency(r[2])} | Tanggal: {r[3]}\n")
        except Exception as e:
            messagebox.showerror("Error", str(e))


class AdminWindow(tk.Toplevel):
    def __init__(self, master, db: BakeryDatabase, refresh_callback):
        super().__init__(master)
        self.db = db
        self.refresh_callback = refresh_callback
        self.title("Admin Panel")
        self.geometry("720x480")
        self.configure(bg="#F3E8FB")

        # Tabs: Manage Menu | Transactions
        tab_control = ttk.Notebook(self)
        tab1 = ttk.Frame(tab_control)
        tab2 = ttk.Frame(tab_control)
        tab_control.add(tab1, text="Manage Menu")
        tab_control.add(tab2, text="Transactions")
        tab_control.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # ---------------- Manage Menu ----------------
        left_frame = tk.Frame(tab1, bg="#F3E8FB")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.menu_listbox = tk.Listbox(left_frame)
        self.menu_listbox.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)
        menu_scroll = tk.Scrollbar(left_frame, command=self.menu_listbox.yview)
        menu_scroll.pack(side=tk.LEFT, fill=tk.Y)
        self.menu_listbox.configure(yscrollcommand=menu_scroll.set)

        right_frame = tk.Frame(tab1, bg="#F3E8FB")
        right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=8, pady=8)

        tk.Label(right_frame, text="Nama Kue:", bg="#F3E8FB").pack(anchor='w')
        self.admin_name = tk.Entry(right_frame)
        self.admin_name.pack(fill=tk.X, pady=4)
        tk.Label(right_frame, text="Harga:", bg="#F3E8FB").pack(anchor='w')
        self.admin_price = tk.Entry(right_frame)
        self.admin_price.pack(fill=tk.X, pady=4)
        tk.Label(right_frame, text="Gambar (path):", bg="#F3E8FB").pack(anchor='w')
        path_frame = tk.Frame(right_frame, bg="#F3E8FB")
        path_frame.pack(fill=tk.X)
        self.admin_image = tk.Entry(path_frame)
        self.admin_image.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(path_frame, text="Pilih...", command=self._pick_image).pack(side=tk.LEFT, padx=4)

        tk.Button(right_frame, text="Tambah Kue", bg="#8E44AD", fg="white", command=self._admin_add).pack(fill=tk.X, pady=6)
        tk.Button(right_frame, text="Hapus Kue Terpilih", command=self._admin_delete).pack(fill=tk.X, pady=4)
        tk.Button(right_frame, text="Refresh", command=self._load_menu).pack(fill=tk.X, pady=4)

        # ---------------- Transactions ----------------
        tx_frame = tk.Frame(tab2, bg="#F3E8FB")
        tx_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.tx_listbox = tk.Listbox(tx_frame)
        self.tx_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tx_scroll = tk.Scrollbar(tx_frame, command=self.tx_listbox.yview)
        tx_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tx_listbox.configure(yscrollcommand=tx_scroll.set)
        tk.Button(tab2, text="Refresh Transactions", bg="#C39BD3", command=self._load_transactions).pack(pady=6)
        tk.Button(tab2, text="Hapus Transaksi Terpilih", command=self._delete_transaction).pack(pady=4)

        # initial load
        self._load_menu()
        self._load_transactions()

    def _pick_image(self):
        p = filedialog.askopenfilename(title="Pilih gambar", filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.gif")])
        if p:
            self.admin_image.delete(0, tk.END)
            self.admin_image.insert(0, p)

    def _load_menu(self):
        self.menu_listbox.delete(0, tk.END)
        rows = self.db.get_all_cakes()
        for r in rows:
            self.menu_listbox.insert(tk.END, f"{r[0]} | {r[1]} - {format_currency(r[2])} | {r[3]}")

    def _admin_add(self):
        name = self.admin_name.get().strip()
        price = self.admin_price.get().strip()
        image = self.admin_image.get().strip() or None
        if not name or not price:
            messagebox.showwarning("Peringatan", "Nama & harga harus diisi")
            return
        try:
            price_int = int(price)
        except ValueError:
            messagebox.showwarning("Peringatan", "Harga harus angka")
            return
        self.db.add_cake(name, price_int, image)
        messagebox.showinfo("Sukses", "Kue baru ditambahkan")
        self._load_menu()
        self.refresh_callback()

    def _admin_delete(self):
        sel = self.menu_listbox.curselection()
        if not sel:
            messagebox.showwarning("Peringatan", "Pilih kue yang ingin dihapus")
            return
        idx = sel[0]
        txt = self.menu_listbox.get(idx)
        id_ = int(txt.split("|")[0].strip())
        if messagebox.askyesno("Konfirmasi", "Hapus kue ini?"):
            self.db.delete_cake(id_)
            messagebox.showinfo("Sukses", "Kue dihapus")
            self._load_menu()
            self.refresh_callback()

    def _load_transactions(self):
        self.tx_listbox.delete(0, tk.END)
        rows = self.db.get_all_transactions()
        for r in rows:
            self.tx_listbox.insert(tk.END, f"{r[0]} | {r[1]} | {format_currency(r[2])} | {r[3]}")

    def _delete_transaction(self):
        sel = self.tx_listbox.curselection()
        if not sel:
            messagebox.showwarning("Peringatan", "Pilih transaksi untuk dihapus")
            return
        idx = sel[0]
        txt = self.tx_listbox.get(idx)
        id_ = int(txt.split("|")[0].strip())
        if messagebox.askyesno("Konfirmasi", "Hapus transaksi ini?"):
            self.db.delete_transaction(id_)
            messagebox.showinfo("Sukses", "Transaksi dihapus")
            self._load_transactions()


# -------------------------
# Main Application
# -------------------------
class PurplyBakeryApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Purply Bakery")
        self.root.geometry("1000x640")
        self.root.configure(bg="#F3E8FB")

        # DB
        self.db = BakeryDatabase()

        # state
        self.current_user: Optional[str] = None
        self.logged_in: bool = False
        self.cart = Cart()
        self.cakes: List[Cake] = []  # will be loaded from DB
        self._image_cache = {}

        # UI variables
        self.buyer_name_var = tk.StringVar()
        self.qty_var = tk.IntVar(value=1)

        self._setup_style()
        self._build_ui()

        # enforce login first
        self._open_login()

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#8E44AD", height=70)
        header.pack(fill=tk.X)
        title = tk.Label(header, text="💜 Purply Bakery", font=("Segoe UI", 20, "bold"), bg="#8E44AD", fg="#FFFFFF")
        title.pack(side=tk.LEFT, padx=12, pady=12)

        btn_frame = tk.Frame(header, bg="#8E44AD")
        btn_frame.pack(side=tk.RIGHT, padx=12)
        tk.Button(btn_frame, text="Register Kasir", bg="#C39BD3", command=self._open_register).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_frame, text="Laporan Harian", bg="#C39BD3", command=self._open_report).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_frame, text="Admin Panel", bg="#C39BD3", command=self._open_admin).pack(side=tk.LEFT, padx=6)

        # Content
        content = tk.Frame(self.root, bg="#F3E8FB")
        content.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        left = tk.Frame(content, bg="#F3E8FB")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right = tk.Frame(content, width=380, bg="#F3E8FB")
        right.pack(side=tk.RIGHT, fill=tk.Y)

        # left: product list
        self._build_product_list(left)

        # right: buyer, selected, cart
        self._build_right_panel(right)

        self._load_cakes_from_db()

    def _open_login(self):
        LoginWindow(self.root, self.db, self._on_login_success)

    def _open_register(self):
        RegisterWindow(self.root, self.db)

    def _open_report(self):
        if not self.logged_in:
            # require login first
            LoginWindow(self.root, self.db, lambda u: ReportWindow(self.root, self.db))
            return
        ReportWindow(self.root, self.db)

    def _open_admin(self):
        if not self.logged_in:
            LoginWindow(self.root, self.db, lambda u: AdminWindow(self.root, self.db, self._load_cakes_from_db))
            return
        AdminWindow(self.root, self.db, self._load_cakes_from_db)

    def _on_login_success(self, username: str):
        self.current_user = username
        self.logged_in = True
        messagebox.showinfo("Halo", f"Selamat datang, {username}!")

    def _load_cakes_from_db(self):
        rows = self.db.get_all_cakes()
        self.cakes.clear()
        for r in rows:
            c = Cake(r[0], r[1], r[2], r[3])
            self.cakes.append(c)
        # refresh UI
        self._refresh_product_list()

    def _build_product_list(self, parent: tk.Frame):
        frame = tk.LabelFrame(parent, text="Our Cakes", bg="#F3E8FB", fg="#4A235A")
        frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        canvas = tk.Canvas(frame, bg="#F3E8FB", highlightthickness=0)
        scrollbar = tk.Scrollbar(frame, orient=tk.VERTICAL, command=canvas.yview)
        self.product_container = tk.Frame(canvas, bg="#F3E8FB")
        self.product_container.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.product_container, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _refresh_product_list(self):
        # clear
        for w in self.product_container.winfo_children():
            w.destroy()
        for cake in self.cakes:
            self._create_product_card(self.product_container, cake)

    def _create_product_card(self, parent: tk.Frame, cake: Cake):
        card = tk.Frame(parent, bg="#FFFFFF", bd=1, relief=tk.FLAT)
        card.pack(fill=tk.X, padx=8, pady=8)

        img_label = tk.Label(card, bg="#FFFFFF")
        img_label.pack(side=tk.LEFT, padx=8, pady=8)
        img = self._load_image(cake.get_image(), (80, 80))
        if img:
            img_label.configure(image=img)
            self._image_cache[cake.get_id()] = img
        else:
            img_label.configure(text="No Image", width=10, height=5, bg="#EDE6F6")

        info = tk.Frame(card, bg="#FFFFFF")
        info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6)
        tk.Label(info, text=cake.get_name(), font=("Arial", 11, "bold"), bg="#FFFFFF", fg="#4A235A").pack(anchor='w')
        tk.Label(info, text=format_currency(cake.get_price()), bg="#FFFFFF", fg="#6C3483").pack(anchor='w')

        btn_frame = tk.Frame(card, bg="#FFFFFF")
        btn_frame.pack(side=tk.RIGHT, padx=8)
        tk.Button(btn_frame, text="Pilih", bg="#C39BD3", command=lambda c=cake: self._select_cake(c)).pack()

    def _load_image(self, path: Optional[str], size: tuple) -> Optional[tk.PhotoImage]:
        if not path:
            return None
        if not os.path.exists(path):
            return None
        try:
            if PIL_AVAILABLE:
                im = Image.open(path).convert('RGBA')
                im = im.resize(size, Image.LANCZOS)
                return ImageTk.PhotoImage(im)
            else:
                return tk.PhotoImage(file=path)
        except Exception:
            return None

    def _build_right_panel(self, parent: tk.Frame):
        frame = tk.Frame(parent, bg="#F3E8FB")
        frame.pack(fill=tk.BOTH, expand=True, padx=6)

        tk.Label(frame, text="Nama Pembeli:", bg="#F3E8FB", fg="#4A235A").pack(anchor='w')
        tk.Entry(frame, textvariable=self.buyer_name_var).pack(fill=tk.X, pady=4)

        self.selected_img = tk.Label(frame, bg="#F3E8FB")
        self.selected_img.pack(pady=6)
        self.selected_name = tk.Label(frame, text="Pilih kue", bg="#F3E8FB", fg="#4A235A")
        self.selected_name.pack()

        qty_frame = tk.Frame(frame, bg="#F3E8FB")
        qty_frame.pack(pady=6, fill=tk.X)
        tk.Label(qty_frame, text="Jumlah:", bg="#F3E8FB").pack(side=tk.LEFT)
        tk.Spinbox(qty_frame, from_=1, to=99, textvariable=self.qty_var, width=6).pack(side=tk.LEFT, padx=6)

        tk.Button(frame, text="Tambah ke Keranjang", bg="#C39BD3", command=self._add_selected_to_cart).pack(fill=tk.X, pady=6)

        cart_frame = tk.LabelFrame(frame, text="Keranjang", bg="#F3E8FB", fg="#4A235A")
        cart_frame.pack(fill=tk.BOTH, expand=True, pady=6)
        self.cart_listbox = tk.Listbox(cart_frame)
        self.cart_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = tk.Scrollbar(cart_frame, command=self.cart_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.cart_listbox.configure(yscrollcommand=scrollbar.set)

        tk.Button(frame, text="Hapus Terpilih", command=self._remove_selected_cart).pack(fill=tk.X, pady=4)
        tk.Button(frame, text="Kosongkan Keranjang", command=self._clear_cart).pack(fill=tk.X, pady=4)

        self.total_label = tk.Label(frame, text="Total: Rp 0", font=("Arial", 12, "bold"), bg="#F3E8FB", fg="#4A235A")
        self.total_label.pack(pady=6)

        tk.Button(frame, text="Checkout", bg="#8E44AD", fg="white", command=self._checkout_flow).pack(fill=tk.X, pady=6)

    # -------------------------
    # Actions
    # -------------------------
    def _select_cake(self, cake: Cake):
        self.selected_cake = cake
        self.selected_name.config(text=f"{cake.get_name()} - {format_currency(cake.get_price())}")
        img = self._load_image(cake.get_image(), (120, 120))
        if img:
            self.selected_img.configure(image=img, width=120, height=120)
            self._image_cache[f"sel_{cake.get_id()}"] = img
        else:
            self.selected_img.configure(text='[No Image]', image="", width=16, height=8, bg="#EDE6F6")

    def _add_selected_to_cart(self):
        if not hasattr(self, 'selected_cake') or self.selected_cake is None:
            messagebox.showwarning("Peringatan", "Pilih kue terlebih dahulu")
            return
        qty = int(self.qty_var.get())
        buyer = self.buyer_name_var.get().strip()
        if not buyer:
            if not messagebox.askyesno("Konfirmasi", "Nama pembeli kosong. Lanjut tanpa nama?"):
                return
        try:
            self.cart.add_item(self.selected_cake, qty)
            self._refresh_cart_ui()
            messagebox.showinfo("Sukses", f"{qty}x {self.selected_cake.get_name()} ditambahkan ke keranjang")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _refresh_cart_ui(self):
        self.cart_listbox.delete(0, tk.END)
        for it in self.cart.items:
            self.cart_listbox.insert(tk.END, f"{it.qty}x {it.cake.get_name()} — {format_currency(it.subtotal())}")
        total = self.cart.total()
        self.total_label.config(text=f"Total: {format_currency(total)}")

    def _remove_selected_cart(self):
        sel = self.cart_listbox.curselection()
        if not sel:
            messagebox.showwarning("Peringatan", "Pilih item di keranjang")
            return
        idx = sel[0]
        self.cart.remove_item(idx)
        self._refresh_cart_ui()

    def _clear_cart(self):
        if messagebox.askyesno("Konfirmasi", "Kosongkan keranjang?"):
            self.cart.clear()
            self._refresh_cart_ui()

    def _checkout_flow(self):
        if self.cart.is_empty():
            messagebox.showwarning("Kosong", "Keranjang kosong")
            return
        buyer = self.buyer_name_var.get().strip() or "(Tidak diisi)"
        total = self.cart.total()
        discount = int(total * DISCOUNT_RATE)
        final = total - discount

        # Save transaction (stores date only)
        self.db.save_transaction(buyer, final)

        # Aesthetic popup
        p = tk.Toplevel(self.root)
        p.title("Checkout")
        p.geometry("420x500")
        p.configure(bg="#F5E6FA")

        tk.Label(p, text="💜 Purply Bakery", font=("Arial", 18, "bold"), bg="#F5E6FA", fg="#6C3483").pack(pady=8)
        tk.Label(p, text=f"Pembeli: {buyer}", bg="#F5E6FA", fg="#4A235A", font=("Arial", 11)).pack()
        tk.Label(p, text="Rincian:", bg="#F5E6FA", fg="#4A235A", font=("Arial", 12, "bold")).pack(pady=8)

        frame = tk.Frame(p, bg="#F5E6FA")
        frame.pack(padx=12, fill=tk.BOTH, expand=True)
        for it in self.cart.items:
            tk.Label(frame, text=f"{it.qty}x {it.cake.get_name()} — {format_currency(it.subtotal())}", bg="#F5E6FA", fg="#4A235A").pack(anchor='w')

        tk.Label(p, text=f"Total: {format_currency(total)}", bg="#F5E6FA", font=("Arial", 11, "bold")).pack(pady=8)
        tk.Label(p, text=f"Diskon {int(DISCOUNT_RATE*100)}%: -{format_currency(discount)}", bg="#F5E6FA", fg="#A93226").pack()
        tk.Label(p, text=f"Total Akhir: {format_currency(final)}", bg="#F5E6FA", fg="#145A32", font=("Arial", 14, "bold")).pack(pady=10)

        tk.Button(p, text="Tutup", bg="#8E44AD", fg="white", command=p.destroy).pack(pady=12)

        # Clear cart
        self.cart.clear()
        self._refresh_cart_ui()

    # -------------------------
    # Run
    # -------------------------
    def run(self):
        self.root.mainloop()


# -------------------------
# Entry point
# -------------------------
def main():
    # ensure images folder exists
    if not os.path.exists(IMAGES_DIR):
        os.makedirs(IMAGES_DIR)

    root = tk.Tk()
    app = PurplyBakeryApp(root)
    app.run()

if __name__ == "__main__":
    main()