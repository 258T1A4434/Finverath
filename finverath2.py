"""
FINVERATH - Take Control of Your Money
======================================
Premium personal finance & expense tracker (Python + CustomTkinter).

Install:   pip install customtkinter
Run:       python finverath.py

All data lives in memory only. Closing the app clears everything.
Available Balance = Total Income + Total Extra Money - Total Expenses
(The balance is never allowed to go below Rs 0.00.)
"""

import calendar
import tkinter as tk
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# --- LOGIC START (no GUI imports needed below this line until LOGIC END) ---

# ----------------------------------------------------------------------------
# Theme
# ----------------------------------------------------------------------------
GREEN = "#00C04B"        # primary
GREEN_HOVER = "#00A840"
DARK = "#003B1B"         # dark green
BG = "#F5F8F6"
CARD = "#FFFFFF"
TEXT = "#1C2520"
SECOND = "#78857D"
RED = "#E74C3C"
BLUE = "#2E86DE"         # extra money accent
AMBER = "#F39C12"
BORDER = "#E3EAE5"
TINT_GREEN = "#E3F8EA"
TINT_RED = "#FDECEA"
TINT_BLUE = "#E6F0FC"
FONT = "Segoe UI"

CATEGORIES = ["Food", "Transportation", "Education", "Shopping", "Entertainment",
              "Bills", "Health", "Rent", "Personal", "Other"]

KIND_LABEL = {"income": "Income", "expense": "Expense", "extra": "Extra Money"}
KIND_COLOR = {"income": GREEN, "expense": RED, "extra": BLUE}
KIND_TINT = {"income": TINT_GREEN, "expense": TINT_RED, "extra": TINT_BLUE}


# ----------------------------------------------------------------------------
# Formatting & validation helpers
# ----------------------------------------------------------------------------
def money(value):
    """Format a number as Indian Rupees with Indian digit grouping (1,23,456.00)."""
    v = Decimal(value).quantize(Decimal("0.01"))
    sign = "-" if v < 0 else ""
    whole, frac = f"{abs(v):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}\u20b9{whole}.{frac}"


def parse_amount(text):
    """Validate an amount string and return a 2-decimal Decimal."""
    raw = (text or "").strip().replace("\u20b9", "").replace(",", "").replace(" ", "")
    if not raw:
        raise ValueError("Please enter an amount.")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError("Amount must be a valid number (for example 1500 or 249.50).")
    if not value.is_finite():
        raise ValueError("Amount must be a valid number.")
    if value <= 0:
        raise ValueError("Amount must be greater than zero.")
    if value > Decimal("9999999999"):
        raise ValueError("Amount is too large.")
    return value.quantize(Decimal("0.01"))


def parse_name(text, label):
    name = (text or "").strip()
    if not name:
        raise ValueError(f"{label} cannot be empty.")
    if len(name) > 60:
        raise ValueError(f"{label} must be 60 characters or fewer.")
    return name


def parse_date(text):
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Please select a date.")
    try:
        d = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Invalid date. Use the format YYYY-MM-DD (for example 2026-12-19).")
    if not 2000 <= d.year <= 2100:
        raise ValueError("Date must be between the years 2000 and 2100.")
    return d


def category_text(item):
    """Text for the 'Category / Source' column."""
    if item["kind"] == "expense":
        return item["category"]
    if item["kind"] == "income":
        return "Monthly Recurring" if item["recurring"] else "One-time"
    return "Extra Money"


def ellipsize(text, n):
    return text if len(text) <= n else text[:n - 1] + "\u2026"


# ----------------------------------------------------------------------------
# In-memory data store (no files, no database)
# ----------------------------------------------------------------------------
class BalanceError(ValueError):
    """Raised when an operation would make the available balance negative."""


class Store:
    def __init__(self):
        self.reset()

    def reset(self):
        self.items = []
        self._next_id = 1

    # -- totals ---------------------------------------------------------
    @staticmethod
    def _sum(items, kind):
        return sum((i["amount"] for i in items if i["kind"] == kind), Decimal("0.00"))

    @classmethod
    def _balance(cls, items):
        return (cls._sum(items, "income") + cls._sum(items, "extra")
                - cls._sum(items, "expense"))

    def total(self, kind):
        return self._sum(self.items, kind)

    def balance(self):
        return self._balance(self.items)

    def count(self, kind):
        return sum(1 for i in self.items if i["kind"] == kind)

    def recurring_income(self):
        return sum((i["amount"] for i in self.items
                    if i["kind"] == "income" and i["recurring"]), Decimal("0.00"))

    # -- CRUD -----------------------------------------------------------
    def get(self, item_id):
        return next((i for i in self.items if i["id"] == item_id), None)

    def add(self, kind, name, amount, when, category="", notes="", recurring=False):
        if kind == "expense" and amount > self.balance():
            raise BalanceError(
                f"Insufficient balance! You have {money(self.balance())} available, "
                f"but this expense is {money(amount)}.")
        item = {"id": self._next_id, "kind": kind, "name": name, "amount": amount,
                "date": when, "category": category, "notes": notes,
                "recurring": recurring}
        self._next_id += 1
        self.items.append(item)
        return item

    def update(self, item_id, **fields):
        old = self.get(item_id)
        if old is None:
            raise ValueError("This entry no longer exists.")
        others = [i for i in self.items if i["id"] != item_id]
        shortfall = -self._balance(others + [dict(old, **fields)])
        if shortfall > 0:
            raise BalanceError(
                f"This change would leave your balance short by {money(shortfall)}. "
                "The available balance cannot go below \u20b90.00.")
        old.update(fields)
        return old

    def delete(self, item_id):
        old = self.get(item_id)
        if old is None:
            raise ValueError("This entry no longer exists.")
        others = [i for i in self.items if i["id"] != item_id]
        shortfall = -self._balance(others)
        if shortfall > 0:
            raise BalanceError(
                f"Cannot delete: removing this entry would make your balance negative "
                f"({money(shortfall)} short). Delete or reduce some expenses first.")
        self.items = others

    def recent(self, n=5):
        return sorted(self.items, key=lambda i: (i["date"], i["id"]), reverse=True)[:n]

# --- LOGIC END ---

import customtkinter as ctk

TKF = (FONT, 10)
TKFB = (FONT, 10, "bold")

_FONTS = {}


def font(size=13, weight="normal"):
    """Cached CTkFont factory (fonts need a Tk root, so they are created lazily)."""
    key = (size, weight)
    if key not in _FONTS:
        _FONTS[key] = ctk.CTkFont(family=FONT, size=size, weight=weight)
    return _FONTS[key]


# ----------------------------------------------------------------------------
# Small UI helpers
# ----------------------------------------------------------------------------
BTN_STYLES = {
    "primary": (GREEN, GREEN_HOVER, "white"),
    "secondary": ("#EEF2EF", "#E1E8E3", TEXT),
    "danger": (RED, "#C93B2C", "white"),
    "soft": (TINT_GREEN, "#CFF1DB", DARK),
    "soft_red": (TINT_RED, "#FADBD8", RED),
}


def make_button(master, text, command, style="primary", width=140, height=40, size=13):
    fg, hover, tc = BTN_STYLES[style]
    return ctk.CTkButton(master, text=text, command=command, width=width, height=height,
                         corner_radius=12, fg_color=fg, hover_color=hover,
                         text_color=tc, font=font(size, "bold"))


def make_entry(master, placeholder="", width=280):
    return ctk.CTkEntry(master, placeholder_text=placeholder, width=width, height=40,
                        corner_radius=10, border_width=1, border_color=BORDER,
                        fg_color="#FBFDFC", text_color=TEXT,
                        placeholder_text_color="#A9B4AD", font=font(13))


def make_menu(master, values, command=None, width=150):
    return ctk.CTkOptionMenu(master, values=values, command=command, width=width,
                             height=36, corner_radius=10, fg_color=TINT_GREEN,
                             button_color=GREEN, button_hover_color=GREEN_HOVER,
                             text_color=DARK, dropdown_fg_color=CARD,
                             dropdown_text_color=TEXT, dropdown_hover_color=TINT_GREEN,
                             font=font(13), dropdown_font=font(13))


def make_card(master):
    return ctk.CTkFrame(master, fg_color=CARD, corner_radius=18,
                        border_width=1, border_color=BORDER)


def bind_hover(widget, on_enter, on_leave):
    """Hover effect that does not flicker when the pointer moves over child widgets."""
    def leave(event):
        try:
            w = widget.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            w = None
        while w is not None:
            if w is widget:
                return
            w = getattr(w, "master", None)
        on_leave()

    def attach(w):
        try:
            w.bind("<Enter>", lambda e: on_enter(), add="+")
            w.bind("<Leave>", leave, add="+")
        except Exception:
            pass
        for child in w.winfo_children():
            attach(child)
    attach(widget)


def center_geometry(parent, w, h):
    parent.update_idletasks()
    x = parent.winfo_rootx() + max((parent.winfo_width() - w) // 2, 0)
    y = parent.winfo_rooty() + max((parent.winfo_height() - h) // 3, 0)
    return f"{w}x{h}+{x}+{y}"


# ----------------------------------------------------------------------------
# Toast notifications
# ----------------------------------------------------------------------------
class Toast(ctk.CTkFrame):
    STYLES = {"success": ("\u2714", GREEN, "Success"),
              "error": ("\u2716", RED, "Error"),
              "warning": ("\u26a0", AMBER, "Warning")}

    def __init__(self, root, message, kind="success", title=None):
        icon, color, default_title = self.STYLES[kind]
        super().__init__(root, fg_color=CARD, corner_radius=14,
                         border_width=2, border_color=color)
        ctk.CTkLabel(self, text=icon, width=36, height=36, corner_radius=18,
                     fg_color=color, text_color="white",
                     font=font(15, "bold")).grid(row=0, column=0, rowspan=2,
                                                 padx=(14, 10), pady=14)
        ctk.CTkLabel(self, text=title or default_title, font=font(14, "bold"),
                     text_color=TEXT, anchor="w").grid(row=0, column=1, sticky="w",
                                                       padx=(0, 16), pady=(12, 0))
        ctk.CTkLabel(self, text=message, font=font(12), text_color=SECOND,
                     wraplength=300, justify="left", anchor="w").grid(
            row=1, column=1, sticky="w", padx=(0, 16), pady=(0, 12))
        self.place(relx=1.0, x=-24, y=24, anchor="ne")
        self.lift()
        self.after(3800, self.dismiss)

    def dismiss(self):
        try:
            self.destroy()
        except Exception:
            pass


# ----------------------------------------------------------------------------
# Modal dialogs
# ----------------------------------------------------------------------------
class ConfirmDialog(ctk.CTkToplevel):
    """Modern confirmation modal with Cancel / Confirm buttons."""

    def __init__(self, app, title, message, confirm_text, on_confirm,
                 cancel_text="Cancel"):
        super().__init__(app)
        self.on_confirm = on_confirm
        self.title(title)
        self.geometry(center_geometry(app, 470, 270))
        self.resizable(False, False)
        self.configure(fg_color=CARD)
        self.transient(app)
        ctk.CTkLabel(self, text="\u26a0", width=60, height=60, corner_radius=30,
                     fg_color=TINT_RED, text_color=RED,
                     font=font(26, "bold")).pack(pady=(24, 8))
        ctk.CTkLabel(self, text=title, font=font(19, "bold"), text_color=TEXT).pack()
        ctk.CTkLabel(self, text=message, font=font(13), text_color=SECOND,
                     wraplength=400, justify="center").pack(padx=30, pady=(8, 16))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=30)
        row.columnconfigure((0, 1), weight=1, uniform="b")
        make_button(row, cancel_text, self.close, "secondary").grid(
            row=0, column=0, sticky="ew", padx=(0, 6))
        make_button(row, confirm_text, self.confirm, "danger").grid(
            row=0, column=1, sticky="ew", padx=(6, 0))
        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(150, self._focus)

    def _focus(self):
        try:
            self.lift()
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def close(self):
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass

    def confirm(self):
        self.close()
        self.on_confirm()


class CalendarPopup(ctk.CTkToplevel):
    """Small month-grid date picker (no extra packages needed)."""

    def __init__(self, owner, current, on_pick):
        super().__init__(owner)
        self.owner_top = owner.winfo_toplevel()
        self.on_pick = on_pick
        self.selected = current
        self.year, self.month = current.year, current.month
        self.title("Select Date")
        self.resizable(False, False)
        self.configure(fg_color=CARD)
        self.transient(self.owner_top)
        x = owner.winfo_rootx()
        y = owner.winfo_rooty() + owner.winfo_height() + 4
        self.geometry(f"316x372+{x}+{y}")

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(14, 6))
        head.columnconfigure(1, weight=1)
        make_button(head, "\u2039", lambda: self.shift(-1), "soft", 36, 32, 16).grid(row=0, column=0)
        self.title_lbl = ctk.CTkLabel(head, text="", font=font(15, "bold"), text_color=TEXT)
        self.title_lbl.grid(row=0, column=1)
        make_button(head, "\u203a", lambda: self.shift(1), "soft", 36, 32, 16).grid(row=0, column=2)
        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(padx=14)
        make_button(self, "Today", lambda: self.pick_date(date.today()),
                    "soft", 90, 32, 12).pack(pady=(8, 10))
        self.build()
        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(150, self._focus)

    def _focus(self):
        try:
            self.lift()
            self.grab_set()
        except tk.TclError:
            pass

    def shift(self, delta):
        self.month += delta
        if self.month < 1:
            self.month, self.year = 12, self.year - 1
        elif self.month > 12:
            self.month, self.year = 1, self.year + 1
        self.build()

    def build(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.title_lbl.configure(text=f"{calendar.month_name[self.month]} {self.year}")
        for c, d in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            ctk.CTkLabel(self.grid_frame, text=d, width=36, font=font(11, "bold"),
                         text_color=SECOND).grid(row=0, column=c, pady=(0, 2))
        weeks = calendar.Calendar(0).monthdayscalendar(self.year, self.month)
        for r, week in enumerate(weeks, start=1):
            for c, day in enumerate(week):
                if day == 0:
                    continue
                sel = date(self.year, self.month, day) == self.selected
                ctk.CTkButton(self.grid_frame, text=str(day), width=36, height=32,
                              corner_radius=8, font=font(12),
                              fg_color=GREEN if sel else "transparent",
                              text_color="white" if sel else TEXT,
                              hover_color=TINT_GREEN if not sel else GREEN_HOVER,
                              command=lambda d=day: self.pick_date(
                                  date(self.year, self.month, d))
                              ).grid(row=r, column=c, padx=1, pady=1)

    def pick_date(self, d):
        self.on_pick(d)
        self.close()

    def close(self):
        top = self.owner_top
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass
        # give the modal grab back to an edit dialog if we were opened from one
        if isinstance(top, ctk.CTkToplevel):
            try:
                top.grab_set()
            except tk.TclError:
                pass


class DateField(ctk.CTkFrame):
    """Date entry (YYYY-MM-DD) with a calendar picker button."""

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.columnconfigure(0, weight=1)
        self.entry = make_entry(self, "YYYY-MM-DD", width=200)
        self.entry.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(self, text="\u25be", width=46, height=40, corner_radius=10,
                      fg_color=TINT_GREEN, hover_color="#CFF1DB", text_color=DARK,
                      font=font(15), command=self.open_picker).grid(
            row=0, column=1, padx=(8, 0))
        self.set(date.today())

    def get(self):
        return self.entry.get()

    def set(self, d):
        self.entry.delete(0, "end")
        self.entry.insert(0, d.strftime("%Y-%m-%d"))

    def open_picker(self):
        try:
            cur = datetime.strptime(self.get().strip(), "%Y-%m-%d").date()
        except ValueError:
            cur = date.today()
        CalendarPopup(self, cur, self.set)


# ----------------------------------------------------------------------------
# Entry form (used for adding on pages and for editing in a dialog)
# ----------------------------------------------------------------------------

# ----------------------------------------------------------------------------
# Entry form (used for saving on pages and for editing in a dialog)
# ----------------------------------------------------------------------------
class EntryForm(ctk.CTkFrame):
    LABELS = {"income": ("Income Source", "e.g. Salary, Freelance, Stipend"),
              "expense": ("Expense Name", "e.g. Lunch, Bus pass, Notebook"),
              "extra": ("Money Source", "e.g. Gift, Pocket money, Refund")}
    SAVE = {"income": "Save Income", "expense": "Save Expense", "extra": "Save Money"}
    INCOME_TYPES = ["Monthly Recurring", "One-time"]

    def __init__(self, master, app, kind, item=None, on_done=None, on_cancel=None):
        super().__init__(master, fg_color="transparent")
        self.app, self.kind, self.item, self.on_done = app, kind, item, on_done
        label, placeholder = self.LABELS[kind]
        self.name_label = label

        # Footer is packed first so the Save button is ALWAYS visible at the bottom.
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        self.error = ctk.CTkLabel(footer, text="", text_color=RED, font=font(12),
                                  wraplength=290, justify="left", anchor="w")
        self.error.pack(fill="x", pady=(8, 0))
        row = ctk.CTkFrame(footer, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        row.columnconfigure(0, weight=1)
        make_button(row, "Save Changes" if item else self.SAVE[kind], self.submit,
                    "primary", height=44).grid(row=0, column=0, sticky="ew")
        if item and on_cancel:
            make_button(row, "Cancel", on_cancel, "secondary", 100, 44).grid(
                row=0, column=1, padx=(8, 0))

        # Fields live in a scrollable area (only scrolls on very short screens).
        self.fields = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                             width=300, height=120)
        self.fields.pack(fill="both", expand=True)
        f = self.fields
        self._label(label)
        self.name = make_entry(f, placeholder)
        self.name.pack(fill="x")
        self._label("Amount (\u20b9)")
        self.amount = make_entry(f, "0.00")
        self.amount.pack(fill="x")
        if kind == "income":
            self._label("Income Type")
            self.rtype = make_menu(f, self.INCOME_TYPES, width=200)
            self.rtype.pack(fill="x")
        if kind == "expense":
            self._label("Category")
            self.category = make_menu(f, CATEGORIES, width=200)
            self.category.pack(fill="x")
        self._label("Date")
        self.date = DateField(f)
        self.date.pack(fill="x")
        if kind == "expense":
            self._label("Notes (optional)")
            self.notes = make_entry(f, "Add a short description")
            self.notes.pack(fill="x")

        for e in (self.name, self.amount):
            e.bind("<Return>", lambda ev: self.submit())
        if item:
            self.load(item)

    def _label(self, text):
        ctk.CTkLabel(self.fields, text=text, font=font(12, "bold"), text_color=SECOND,
                     anchor="w").pack(fill="x", pady=(10, 4))

    def load(self, item):
        self.name.insert(0, item["name"])
        self.amount.insert(0, f"{item['amount']:.2f}")
        self.date.set(item["date"])
        if self.kind == "income":
            self.rtype.set("Monthly Recurring" if item["recurring"] else "One-time")
        if self.kind == "expense":
            self.category.set(item["category"])
            if item["notes"]:
                self.notes.insert(0, item["notes"])

    def clear(self):
        self.name.delete(0, "end")
        self.amount.delete(0, "end")
        self.date.set(date.today())
        if self.kind == "expense":
            self.category.set(CATEGORIES[0])
            self.notes.delete(0, "end")
        if self.kind == "income":
            self.rtype.set(self.INCOME_TYPES[0])
        self.error.configure(text="")

    def submit(self):
        try:
            name = parse_name(self.name.get(), self.name_label)
            amount = parse_amount(self.amount.get())
            when = parse_date(self.date.get())
            category = self.category.get() if self.kind == "expense" else ""
            notes = self.notes.get().strip()[:200] if self.kind == "expense" else ""
            recurring = (self.kind == "income"
                         and self.rtype.get() == "Monthly Recurring")
            store = self.app.store
            if self.item:
                store.update(self.item["id"], name=name, amount=amount, date=when,
                             category=category, notes=notes, recurring=recurring)
            else:
                store.add(self.kind, name, amount, when, category, notes, recurring)
        except BalanceError as exc:
            self.error.configure(text=str(exc))
            self.app.toast(str(exc), "warning", "Insufficient Balance")
            return
        except ValueError as exc:
            self.error.configure(text=str(exc))
            self.app.toast(str(exc), "error", "Please check your input")
            return
        self.error.configure(text="")
        verb = "updated" if self.item else "saved"
        self.app.toast(f"{KIND_LABEL[self.kind]} entry {verb} successfully.", "success")
        if not self.item:
            self.clear()
        self.app.refresh_all()
        if self.on_done:
            self.on_done()


class EditDialog(ctk.CTkToplevel):
    HEIGHTS = {"income": 560, "expense": 640, "extra": 500}

    def __init__(self, app, item):
        super().__init__(app)
        label = KIND_LABEL[item["kind"]]
        self.title(f"Edit {label}")
        self.geometry(center_geometry(app, 450, self.HEIGHTS[item["kind"]]))
        self.resizable(False, False)
        self.configure(fg_color=CARD)
        self.transient(app)
        ctk.CTkLabel(self, text=f"Edit {label}", font=font(20, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=28, pady=(24, 0))
        ctk.CTkLabel(self, text="Update the details. Your balance is recalculated.",
                     font=font(12), text_color=SECOND).pack(anchor="w", padx=28)
        EntryForm(self, app, item["kind"], item=item, on_done=self.close,
                  on_cancel=self.close).pack(fill="both", expand=True, padx=28,
                                             pady=(0, 20))
        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(150, self._focus)

    def _focus(self):
        try:
            self.lift()
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def close(self):
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass


# ----------------------------------------------------------------------------
# Reusable widgets: KPI card, mini stat, history table
# ----------------------------------------------------------------------------
class KPICard(ctk.CTkFrame):
    def __init__(self, master, title, icon, color, tint, note):
        super().__init__(master, fg_color=CARD, corner_radius=18,
                         border_width=2, border_color=BORDER)
        self.columnconfigure(1, weight=1)
        ctk.CTkLabel(self, text=icon, width=46, height=46, corner_radius=14,
                     fg_color=tint, text_color=color,
                     font=font(21, "bold")).grid(row=0, column=0, padx=(18, 12),
                                                 pady=(18, 0))
        ctk.CTkLabel(self, text=title, font=font(13, "bold"), text_color=SECOND,
                     anchor="w").grid(row=0, column=1, sticky="w", pady=(18, 0))
        self.value = ctk.CTkLabel(self, text="\u20b90.00", font=font(24, "bold"),
                                  text_color=color, anchor="w")
        self.value.grid(row=1, column=0, columnspan=2, sticky="w", padx=18, pady=(10, 0))
        ctk.CTkLabel(self, text=note, font=font(11), text_color=SECOND,
                     anchor="w").grid(row=2, column=0, columnspan=2, sticky="w",
                                      padx=18, pady=(0, 16))
        bind_hover(self, lambda: self.configure(border_color=color),
                   lambda: self.configure(border_color=BORDER))

    def set(self, value):
        self.value.configure(text=money(value))


class MiniStat(ctk.CTkFrame):
    def __init__(self, master, title, color=TEXT):
        super().__init__(master, fg_color=CARD, corner_radius=14,
                         border_width=1, border_color=BORDER)
        ctk.CTkLabel(self, text=title, font=font(12), text_color=SECOND,
                     anchor="w").pack(anchor="w", padx=16, pady=(10, 0))
        self.value = ctk.CTkLabel(self, text="\u20b90.00", font=font(20, "bold"),
                                  text_color=color, anchor="w")
        self.value.pack(anchor="w", padx=16, pady=(0, 10))

    def set(self, text):
        self.value.configure(text=text)


class TransactionTable(ctk.CTkFrame):
    """Plain history table; optionally scrollable and with Edit/Delete actions."""
    MAX_ROWS = 80

    def __init__(self, master, on_edit=None, on_delete=None, show_type=True,
                 scroll=True, name_title="Name", cat_title="Details",
                 empty_text="Nothing here yet."):
        super().__init__(master, fg_color="transparent")
        self.on_edit, self.on_delete = on_edit, on_delete
        self.empty_text = empty_text
        self.cols = [(name_title, 4, "name")]
        if show_type:
            self.cols.append(("Type", 3, "type"))
        if cat_title:
            self.cols.append((cat_title, 3, "cat"))
        self.cols += [("Amount", 3, "amount"), ("Date", 3, "date")]
        if on_edit is not None:
            self.cols.append(("Actions", 4, "actions"))

        header = ctk.CTkFrame(self, fg_color="#EAF6EE", corner_radius=10)
        header.pack(fill="x", pady=(0, 6), padx=(0, 16 if scroll else 0))
        for c, (title, weight, _) in enumerate(self.cols):
            header.columnconfigure(c, weight=weight, uniform="tbl")
            ctk.CTkLabel(header, text=title, font=font(12, "bold"), text_color=DARK,
                         anchor="w").grid(row=0, column=c, sticky="w", padx=12, pady=8)
        if scroll:
            self.body = ctk.CTkScrollableFrame(self, fg_color="transparent", height=200)
        else:
            self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True)

    def set_rows(self, items):
        for w in self.body.winfo_children():
            w.destroy()
        if not items:
            ctk.CTkLabel(self.body, text=self.empty_text, font=font(13),
                         text_color=SECOND).pack(pady=40)
            return
        for idx, item in enumerate(items[:self.MAX_ROWS]):
            self._row(idx, item)
        if len(items) > self.MAX_ROWS:
            ctk.CTkLabel(self.body, font=font(12), text_color=SECOND,
                         text=f"Showing the latest {self.MAX_ROWS} of {len(items)} entries."
                         ).pack(pady=10)

    def _row(self, idx, item):
        bg = CARD if idx % 2 == 0 else "#F7FAF8"
        row = tk.Frame(self.body, bg=bg)
        row.pack(fill="x", pady=1)
        kind = item["kind"]
        for c, (_, weight, key) in enumerate(self.cols):
            row.columnconfigure(c, weight=weight, uniform="tbl")
            if key == "name":
                tk.Label(row, text=ellipsize(item["name"], 24), bg=bg, fg=TEXT,
                         font=TKFB, anchor="w").grid(row=0, column=c, sticky="w",
                                                     padx=12, pady=10)
            elif key == "type":
                ctk.CTkLabel(row, text=KIND_LABEL[kind], width=92, height=24,
                             corner_radius=12, fg_color=KIND_TINT[kind],
                             text_color=KIND_COLOR[kind],
                             font=font(11, "bold")).grid(row=0, column=c, sticky="w",
                                                         padx=12, pady=8)
            elif key == "cat":
                tk.Label(row, text=ellipsize(category_text(item), 20), bg=bg,
                         fg=SECOND, font=TKF, anchor="w").grid(
                    row=0, column=c, sticky="w", padx=12)
            elif key == "amount":
                sign = "-" if kind == "expense" else "+"
                tk.Label(row, text=f"{sign}{money(item['amount'])}", bg=bg,
                         fg=KIND_COLOR[kind], font=TKFB, anchor="w").grid(
                    row=0, column=c, sticky="w", padx=12)
            elif key == "date":
                tk.Label(row, text=item["date"].strftime("%d %b %Y"), bg=bg,
                         fg=SECOND, font=TKF, anchor="w").grid(
                    row=0, column=c, sticky="w", padx=12)
            elif key == "actions":
                box = tk.Frame(row, bg=bg)
                box.grid(row=0, column=c, sticky="w", padx=12)
                make_button(box, "Edit", lambda i=item["id"]: self.on_edit(i),
                            "soft", 54, 28, 12).pack(side="left")
                make_button(box, "Delete", lambda i=item["id"]: self.on_delete(i),
                            "soft_red", 64, 28, 12).pack(side="left", padx=(6, 0))


class HistoryView(ctk.CTkFrame):
    """A titled card showing the history of one or more entry types (newest first)."""

    def __init__(self, master, app, kinds, title, name_title="Name",
                 cat_title="Details", show_type=False, empty_text="Nothing here yet."):
        super().__init__(master, fg_color=CARD, corner_radius=18,
                         border_width=1, border_color=BORDER)
        self.app, self.kinds = app, kinds
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        head.columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text=title, font=font(17, "bold"), text_color=TEXT,
                     anchor="w").grid(row=0, column=0, sticky="w")
        self.count_lbl = ctk.CTkLabel(head, text="", font=font(12), text_color=SECOND)
        self.count_lbl.grid(row=0, column=1, sticky="e")
        self.table = TransactionTable(self, on_edit=app.edit_item,
                                      on_delete=app.delete_item, show_type=show_type,
                                      name_title=name_title, cat_title=cat_title,
                                      empty_text=empty_text)
        self.table.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 16))

    def visible_items(self):
        items = [i for i in self.app.store.items if i["kind"] in self.kinds]
        items.sort(key=lambda i: (i["date"], i["id"]), reverse=True)
        return items

    def refresh(self):
        items = self.visible_items()
        self.table.set_rows(items)
        self.count_lbl.configure(text=f"{len(items)} entries")

    def reset(self):
        self.refresh()


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
class Page(ctk.CTkFrame):
    title = ""
    subtitle = ""

    def __init__(self, app):
        super().__init__(app.container, fg_color="transparent")
        self.app, self.store = app, app.store
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        head.columnconfigure(0, weight=1)
        self.title_lbl = ctk.CTkLabel(head, text=self.title, font=font(28, "bold"),
                                      text_color=TEXT, anchor="w")
        self.title_lbl.grid(row=0, column=0, sticky="w")
        self.subtitle_lbl = ctk.CTkLabel(head, text=self.subtitle, font=font(13),
                                         text_color=SECOND, anchor="w")
        self.subtitle_lbl.grid(row=1, column=0, sticky="w")
        self.header_right = ctk.CTkFrame(head, fg_color="transparent", width=1, height=1)
        self.header_right.grid(row=0, column=1, rowspan=2, sticky="e")

    def build_split(self, kind, form_title, stat_specs):
        """Left: save form. Right: stat cards (row 0) and history (row 1)."""
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        card = make_card(body)
        card.grid(row=0, column=0, sticky="ns", padx=(0, 18))
        ctk.CTkLabel(card, text=form_title, font=font(17, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 0))
        self.form = EntryForm(card, self.app, kind)
        self.form.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        stats = ctk.CTkFrame(right, fg_color="transparent")
        stats.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        n = len(stat_specs)
        stats.columnconfigure(tuple(range(n)), weight=1, uniform="s")
        self.stat_widgets = []
        for i, (title, color) in enumerate(stat_specs):
            ms = MiniStat(stats, title, color)
            ms.grid(row=0, column=i, sticky="ew",
                    padx=(0 if i == 0 else 6, 0 if i == n - 1 else 6))
            self.stat_widgets.append(ms)
        return right

    def refresh(self):
        pass

    def reset_state(self):
        pass


class DashboardPage(Page):
    title = "Welcome back"
    subtitle = "Take Control of Your Money"

    def __init__(self, app):
        super().__init__(app)
        self._date_job = None
        self.date_badge = ctk.CTkLabel(self.header_right, text="", font=font(13, "bold"),
                                       text_color=DARK, fg_color=TINT_GREEN,
                                       corner_radius=12, height=34)
        self.date_badge.pack(anchor="e", pady=(0, 8))
        buttons = ctk.CTkFrame(self.header_right, fg_color="transparent")
        buttons.pack(anchor="e")
        for text, target, style in (("+ Add Income", "Income", "primary"),
                                    ("+ Add Expense", "Expenses", "soft_red"),
                                    ("+ Add Money", "Add Money", "soft")):
            make_button(buttons, text, lambda t=target: app.show_page(t),
                        style, 130, 38, 12).pack(side="left", padx=(8, 0))

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure((0, 1, 2, 3), weight=1, uniform="k")

        specs = [("Total Income", "\u2193", GREEN, TINT_GREEN, "All income you saved"),
                 ("Total Expenses", "\u2191", RED, TINT_RED, "Everything you spent"),
                 ("Available Balance", "\u20b9", TEXT, "#E8EEEA", "Income + Extra - Expenses"),
                 ("Extra Money Added", "+", BLUE, TINT_BLUE, "Money added separately")]
        self.cards = []
        for i, spec in enumerate(specs):
            card = KPICard(body, *spec)
            card.grid(row=0, column=i, sticky="nsew",
                      padx=(0 if i == 0 else 8, 0 if i == 3 else 8))
            self.cards.append(card)

        recent = make_card(body)
        recent.grid(row=1, column=0, columnspan=4, sticky="nsew", pady=(16, 0))
        top = ctk.CTkFrame(recent, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(top, text="Recent Transactions", font=font(17, "bold"),
                     text_color=TEXT).pack(side="left")
        make_button(top, "View All", lambda: app.show_page("Transactions"),
                    "soft", 90, 32, 12).pack(side="right")
        self.recent = TransactionTable(recent, scroll=False, show_type=True,
                                       cat_title="Details",
                                       empty_text="No transactions yet. Save your income to get started.")
        self.recent.pack(fill="x", padx=18, pady=(0, 16))
        self._tick()

    def update_header(self):
        """Shows the REAL current date and the user's name (re-checked every 30 s)."""
        now = datetime.now()
        self.date_badge.configure(
            text=f"   Today: {now.strftime('%A')}, {now.day} {now.strftime('%B %Y')}   ")
        name = self.app.user_name
        self.title_lbl.configure(
            text=f"Welcome back, {ellipsize(name, 24)}" if name else "Welcome back")

    def _tick(self):
        self.update_header()
        self._date_job = self.after(30000, self._tick)

    def stop(self):
        if self._date_job:
            try:
                self.after_cancel(self._date_job)
            except Exception:
                pass

    def refresh(self):
        s = self.store
        self.update_header()
        for card, val in zip(self.cards, (s.total("income"), s.total("expense"),
                                          s.balance(), s.total("extra"))):
            card.set(val)
        self.recent.set_rows(s.recent(6))


class IncomePage(Page):
    title = "Income"
    subtitle = "Save your monthly and one-time income"

    def __init__(self, app):
        super().__init__(app)
        right = self.build_split("income", "Add Income",
                                 [("Total Income", GREEN), ("Monthly Income", DARK)])
        self.history = HistoryView(right, app, ["income"], "Income History",
                                   name_title="Income Source", cat_title="Income Type",
                                   empty_text="No income saved yet.")
        self.history.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        self.stat_widgets[0].set(money(self.store.total("income")))
        self.stat_widgets[1].set(money(self.store.recurring_income()))
        self.history.refresh()

    def reset_state(self):
        self.form.clear()
        self.history.reset()


class ExpensePage(Page):
    title = "Expenses"
    subtitle = "Save what you spend and see how much of your money is left"

    def __init__(self, app):
        super().__init__(app)
        right = self.build_split("expense", "Add Expense",
                                 [("Total Expenses", RED), ("Available Balance", DARK)])
        self.history = HistoryView(right, app, ["expense"], "Expense History",
                                   name_title="Expense", cat_title="Category",
                                   empty_text="No expenses saved yet.")
        self.history.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        self.stat_widgets[0].set(money(self.store.total("expense")))
        self.stat_widgets[1].set(money(self.store.balance()))
        self.history.refresh()

    def reset_state(self):
        self.form.clear()
        self.history.reset()


class AddMoneyPage(Page):
    title = "Add Money"
    subtitle = "Save extra money such as gifts or refunds"

    def __init__(self, app):
        super().__init__(app)
        right = self.build_split("extra", "Add Extra Money",
                                 [("Total Extra Money", BLUE), ("Available Balance", DARK)])
        self.history = HistoryView(right, app, ["extra"], "Extra Money History",
                                   name_title="Money Source", cat_title=None,
                                   empty_text="No extra money saved yet.")
        self.history.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        self.stat_widgets[0].set(money(self.store.total("extra")))
        self.stat_widgets[1].set(money(self.store.balance()))
        self.history.refresh()

    def reset_state(self):
        self.form.clear()
        self.history.reset()


class TransactionsPage(Page):
    title = "Transaction History"
    subtitle = "All your income, expenses and extra money in one list"

    def __init__(self, app):
        super().__init__(app)
        self.history = HistoryView(self, app, ["income", "expense", "extra"],
                                   "All Transactions", name_title="Name",
                                   cat_title="Details", show_type=True,
                                   empty_text="No transactions yet.")
        self.history.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        self.history.refresh()

    def reset_state(self):
        self.history.reset()


class SettingsPage(Page):
    title = "Settings"
    subtitle = "Manage your session and application data"

    def __init__(self, app):
        super().__init__(app)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)

        c1 = make_card(body)
        c1.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(c1, text="Session Overview", font=font(17, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=22, pady=(20, 10))
        grid = ctk.CTkFrame(c1, fg_color="transparent")
        grid.pack(fill="x", padx=22, pady=(0, 20))
        grid.columnconfigure((0, 1, 2, 3), weight=1, uniform="s")
        self.stats = {}
        for i, (key, title, color) in enumerate((("income", "Income Entries", GREEN),
                                                 ("expense", "Expense Entries", RED),
                                                 ("extra", "Extra Money Entries", BLUE),
                                                 ("balance", "Available Balance", DARK))):
            ms = MiniStat(grid, title, color)
            ms.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
            self.stats[key] = ms

        c2 = make_card(body)
        c2.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        ctk.CTkLabel(c2, text="Data Management", font=font(17, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=22, pady=(20, 4))
        ctk.CTkLabel(c2, font=font(13), text_color=SECOND, justify="left", anchor="w",
                     wraplength=700,
                     text="FINVERATH keeps everything in memory only. Nothing is saved to disk, "
                          "and all data disappears when you close the app. You can also clear "
                          "everything right now."
                     ).pack(anchor="w", padx=22)
        make_button(c2, "Reset All Data", app.confirm_reset, "danger", 180).pack(
            anchor="w", padx=22, pady=(16, 22))

        c3 = make_card(body)
        c3.grid(row=2, column=0, sticky="ew", pady=(16, 0))
        ctk.CTkLabel(c3, text="About FINVERATH", font=font(17, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=22, pady=(20, 4))
        ctk.CTkLabel(c3, font=font(13), text_color=SECOND, justify="left", anchor="w",
                     text="Version 1.0   \u2022   Take Control of Your Money\n"
                          "Built with Python and CustomTkinter.\n"
                          "Available Balance = Total Income + Total Extra Money \u2212 Total Expenses"
                     ).pack(anchor="w", padx=22)
        ctk.CTkLabel(c3, text="Created by Dheeraj", font=font(14, "bold"),
                     text_color=DARK).pack(anchor="w", padx=22, pady=(10, 20))

    def refresh(self):
        s = self.store
        self.stats["income"].set(str(s.count("income")))
        self.stats["expense"].set(str(s.count("expense")))
        self.stats["extra"].set(str(s.count("extra")))
        self.stats["balance"].set(money(s.balance()))


# ----------------------------------------------------------------------------
# Welcome screen (asks for the user's name once per launch)
# ----------------------------------------------------------------------------
class WelcomeScreen(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app, fg_color=BG, corner_radius=0)
        self.app = app
        self.place(x=0, y=0, relwidth=1, relheight=1)
        card = make_card(self)
        card.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(card, text="\u2197", width=68, height=68, corner_radius=22,
                     fg_color=GREEN, text_color="white",
                     font=font(32, "bold")).pack(padx=80, pady=(36, 12))
        ctk.CTkLabel(card, text="Welcome to FINVERATH", font=font(26, "bold"),
                     text_color=TEXT).pack()
        ctk.CTkLabel(card, text="Take Control of Your Money", font=font(13),
                     text_color=SECOND).pack(pady=(2, 22))
        ctk.CTkLabel(card, text="What is your name?", font=font(13, "bold"),
                     text_color=DARK, anchor="w").pack(fill="x", padx=44)
        self.entry = make_entry(card, "Type your name here", width=320)
        self.entry.pack(padx=44, pady=(6, 0))
        self.entry.bind("<Return>", lambda e: self.submit())
        self.error = ctk.CTkLabel(card, text="", text_color=RED, font=font(12),
                                  anchor="w")
        self.error.pack(fill="x", padx=44, pady=(6, 0))
        make_button(card, "Continue", self.submit, "primary", 320, 46, 14).pack(
            padx=44, pady=(8, 36))
        self.lift()
        self.after(250, self.focus_name)

    def focus_name(self):
        try:
            self.entry.focus_set()
        except Exception:
            pass

    def submit(self):
        name = " ".join(self.entry.get().split())
        if not name:
            self.error.configure(text="Please enter your name to continue.")
            return
        if len(name) > 30:
            self.error.configure(text="Name must be 30 characters or fewer.")
            return
        self.app.user_name = name
        self.destroy()
        self.app.show_page("Dashboard")
        self.app.refresh_all()


# ----------------------------------------------------------------------------
# Main application
# ----------------------------------------------------------------------------
NAV_ITEMS = [("Dashboard", "\u25a6", DashboardPage), ("Income", "\u2193", IncomePage),
             ("Expenses", "\u2191", ExpensePage), ("Add Money", "\uff0b", AddMoneyPage),
             ("Transactions", "\u2630", TransactionsPage),
             ("Settings", "\u2699", SettingsPage)]


class FinverathApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("FINVERATH \u2013 Take Control of Your Money")
        self._fit_window()
        self.configure(fg_color=BG)
        self.store = Store()
        self.user_name = ""
        self._toast = None
        self.current = None
        self.nav = {}
        self.pages = {}

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_sidebar()
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=28, pady=(20, 14))
        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(0, weight=1)
        for name, _icon, cls in NAV_ITEMS:
            page = cls(self)
            page.grid(row=0, column=0, sticky="nsew")
            page.grid_remove()
            self.pages[name] = page
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_page("Dashboard")
        self.refresh_all()
        self.welcome = WelcomeScreen(self)   # asks for the name first

    def _fit_window(self):
        """Size the window to the screen, accounting for Windows DPI scaling."""
        try:
            scale = float(self._get_window_scaling())
        except Exception:
            scale = 1.0
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(1360, int(screen_w / scale) - 40)
        h = min(820, int(screen_h / scale) - 110)
        x = max((screen_w - int(w * scale)) // 2, 0)
        y = max((screen_h - int(h * scale)) // 3, 0)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(min(1100, w), min(640, h))

    def on_close(self):
        self.pages["Dashboard"].stop()
        self.quit()
        self.destroy()

    # -- sidebar --------------------------------------------------------
    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=DARK)
        bar.grid(row=0, column=0, sticky="nsew")
        bar.pack_propagate(False)
        logo = ctk.CTkFrame(bar, fg_color="transparent")
        logo.pack(fill="x", padx=22, pady=(28, 4))
        ctk.CTkLabel(logo, text="\u2197", width=42, height=42, corner_radius=12,
                     fg_color=GREEN, text_color="white",
                     font=font(22, "bold")).pack(side="left")
        ctk.CTkLabel(logo, text="FINVERATH", font=font(21, "bold"),
                     text_color="white").pack(side="left", padx=12)
        ctk.CTkLabel(bar, text="Take Control of Your Money", font=font(11),
                     text_color="#7DDBA3", anchor="w").pack(fill="x", padx=24, pady=(0, 28))
        for name, icon, _cls in NAV_ITEMS:
            row = ctk.CTkFrame(bar, fg_color="transparent")
            row.pack(fill="x", padx=(6, 16), pady=3)
            ind = ctk.CTkFrame(row, width=5, height=30, corner_radius=3, fg_color=DARK)
            ind.pack(side="left", padx=(4, 8))
            btn = ctk.CTkButton(row, text=f"  {icon}    {name}", anchor="w", height=44,
                                corner_radius=12, fg_color="transparent",
                                hover_color="#0B5A2E", text_color="#D5EBDD",
                                font=font(14, "bold"),
                                command=lambda n=name: self.show_page(n))
            btn.pack(side="left", fill="x", expand=True)
            self.nav[name] = (ind, btn)
        ctk.CTkLabel(bar, text="Session data is kept in memory only\nand cleared when you exit.",
                     font=font(11), text_color="#7DDBA3", justify="left",
                     anchor="w").pack(side="bottom", fill="x", padx=24, pady=22)

    def show_page(self, name):
        if self.current:
            self.pages[self.current].grid_remove()
        self.current = name
        page = self.pages[name]
        page.grid()
        page.refresh()
        for n, (ind, btn) in self.nav.items():
            active = n == name
            ind.configure(fg_color="white" if active else DARK)
            btn.configure(fg_color=GREEN if active else "transparent",
                          text_color="white" if active else "#D5EBDD",
                          hover_color=GREEN_HOVER if active else "#0B5A2E")

    def refresh_all(self):
        for page in self.pages.values():
            page.refresh()

    # -- notifications & actions -----------------------------------------
    def toast(self, message, kind="success", title=None):
        if self._toast is not None:
            self._toast.dismiss()
        self._toast = Toast(self, message, kind, title)

    def edit_item(self, item_id):
        item = self.store.get(item_id)
        if item:
            EditDialog(self, item)

    def delete_item(self, item_id):
        item = self.store.get(item_id)
        if not item:
            return

        def do_delete():
            try:
                self.store.delete(item_id)
            except BalanceError as exc:
                self.toast(str(exc), "warning", "Cannot Delete")
                return
            except ValueError as exc:
                self.toast(str(exc), "error")
                return
            self.refresh_all()
            self.toast("Entry deleted and balance updated.", "success")

        ConfirmDialog(self, "Delete Entry",
                      f"Delete '{item['name']}' ({money(item['amount'])})? "
                      "Your totals and balance will be updated.",
                      "Delete", do_delete)

    def confirm_reset(self):
        ConfirmDialog(self, "Reset All Data",
                      "Are you sure you want to reset all FINVERATH data? "
                      "This action cannot be undone.",
                      "Confirm Reset", self.reset_all)

    def reset_all(self):
        self.store.reset()
        for page in self.pages.values():
            page.reset_state()
        self.refresh_all()
        self.toast("All FINVERATH data has been reset.", "success", "Reset Complete")


def main():
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("green")
    FinverathApp().mainloop()


if __name__ == "__main__":
    main()
