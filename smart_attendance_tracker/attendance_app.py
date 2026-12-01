"""Tkinter GUI for Smart Attendance Tracker."""
import csv
import sqlite3
from datetime import date, datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "data" / "attendance.db"


class AttendanceDB:
    def __init__(self, path=DB_PATH):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()

    def create_tables(self):
        with self.conn:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roll_no TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    course TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    attendance_date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('Present','Absent','Late')),
                    marked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(student_id, attendance_date),
                    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
                );
            """)

    def add_student(self, roll, name, course, email):
        with self.conn:
            self.conn.execute(
                "INSERT INTO students(roll_no,name,course,email) VALUES(?,?,?,?)",
                (roll.strip(), name.strip(), course.strip(), email.strip())
            )

    def update_student(self, sid, roll, name, course, email):
        with self.conn:
            self.conn.execute(
                "UPDATE students SET roll_no=?,name=?,course=?,email=? WHERE id=?",
                (roll.strip(), name.strip(), course.strip(), email.strip(), sid)
            )

    def delete_student(self, sid):
        with self.conn:
            self.conn.execute("DELETE FROM students WHERE id=?", (sid,))

    def students(self, search=""):
        term = f"%{search.strip()}%"
        return self.conn.execute("""
            SELECT * FROM students
            WHERE roll_no LIKE ? OR name LIKE ? OR course LIKE ?
            ORDER BY roll_no COLLATE NOCASE
        """, (term, term, term)).fetchall()

    def mark_attendance(self, sid, day, status):
        with self.conn:
            self.conn.execute("""
                INSERT INTO attendance(student_id,attendance_date,status)
                VALUES(?,?,?)
                ON CONFLICT(student_id,attendance_date)
                DO UPDATE SET status=excluded.status, marked_at=CURRENT_TIMESTAMP
            """, (sid, day, status))

    def attendance_for_day(self, day):
        return self.conn.execute("""
            SELECT s.id, s.roll_no, s.name, s.course, a.status
            FROM students s LEFT JOIN attendance a
              ON a.student_id=s.id AND a.attendance_date=?
            ORDER BY s.roll_no COLLATE NOCASE
        """, (day,)).fetchall()

    def dashboard(self, day):
        total = self.conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        rows = self.conn.execute("""
            SELECT status, COUNT(*) AS n FROM attendance
            WHERE attendance_date=? GROUP BY status
        """, (day,)).fetchall()
        counts = {r["status"]: r["n"] for r in rows}
        marked = sum(counts.values())
        return total, counts.get("Present", 0), counts.get("Absent", 0), counts.get("Late", 0), marked

    def report_rows(self, start, end, student_id=None):
        sql = """
            SELECT s.roll_no,s.name,s.course,a.attendance_date,a.status
            FROM attendance a JOIN students s ON s.id=a.student_id
            WHERE a.attendance_date BETWEEN ? AND ?
        """
        params = [start, end]
        if student_id:
            sql += " AND s.id=?"
            params.append(student_id)
        sql += " ORDER BY a.attendance_date DESC, s.roll_no"
        return self.conn.execute(sql, params).fetchall()

    def close(self):
        self.conn.close()


class AttendanceApp(tk.Tk):
    BG = "#f3f6fb"
    NAVY = "#172554"
    BLUE = "#2563eb"

    def __init__(self):
        super().__init__()
        self.title("Smart Attendance Tracker")
        self.geometry("1120x720")
        self.minsize(920, 620)
        self.configure(bg=self.BG)
        self.db = AttendanceDB()
        self.selected_student_id = None
        self.status_vars = {}
        self.setup_style()
        self.build_ui()
        self.refresh_all()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=29, font=("Segoe UI", 10),
                        background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#e8eef8", foreground=self.NAVY)
        style.map("Treeview", background=[("selected", "#dbeafe")],
                  foreground=[("selected", self.NAVY)])
        style.configure("TButton", font=("Segoe UI", 10), padding=7)
        style.configure("Accent.TButton", background=self.BLUE, foreground="white")
        style.map("Accent.TButton", background=[("active", "#1d4ed8")])
        style.configure("TLabel", background=self.BG, font=("Segoe UI", 10))
        style.configure("TLabelframe", background=self.BG)
        style.configure("TLabelframe.Label", background=self.BG,
                        foreground=self.NAVY, font=("Segoe UI", 11, "bold"))

    def build_ui(self):
        header = tk.Frame(self, bg=self.NAVY, height=78)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="SMART ATTENDANCE TRACKER", bg=self.NAVY,
                 fg="white", font=("Segoe UI", 19, "bold")).pack(anchor="w", padx=24, pady=(13, 0))
        tk.Label(header, text="Manage students • Mark daily attendance • Export reports",
                 bg=self.NAVY, fg="#c7d2fe", font=("Segoe UI", 10)).pack(anchor="w", padx=25)

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=16)
        self.dashboard_tab = ttk.Frame(self.tabs, padding=16)
        self.students_tab = ttk.Frame(self.tabs, padding=16)
        self.attendance_tab = ttk.Frame(self.tabs, padding=16)
        self.reports_tab = ttk.Frame(self.tabs, padding=16)
        self.tabs.add(self.dashboard_tab, text="  Dashboard  ")
        self.tabs.add(self.students_tab, text="  Students  ")
        self.tabs.add(self.attendance_tab, text="  Mark Attendance  ")
        self.tabs.add(self.reports_tab, text="  Reports & Export  ")
        self.build_dashboard()
        self.build_students()
        self.build_attendance()
        self.build_reports()
        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, anchor="w").pack(fill="x", padx=22, pady=(0, 8))

    def build_dashboard(self):
        ttk.Label(self.dashboard_tab, text="Overview", font=("Segoe UI", 18, "bold"),
                  foreground=self.NAVY).pack(anchor="w")
        ttk.Label(self.dashboard_tab, text="Today's attendance summary").pack(anchor="w", pady=(2, 14))
        cards = ttk.Frame(self.dashboard_tab)
        cards.pack(fill="x")
        self.card_values = {}
        for key, label in [("total", "Total Students"), ("present", "Present"),
                           ("absent", "Absent"), ("late", "Late"), ("marked", "Marked Today")]:
            card = tk.Frame(cards, bg="white", highlightbackground="#dbe3ef", highlightthickness=1)
            card.pack(side="left", fill="both", expand=True, padx=(0, 10), ipady=13)
            tk.Label(card, text=label, bg="white", fg="#64748b",
                     font=("Segoe UI", 10)).pack(pady=(12, 4))
            val = tk.Label(card, text="0", bg="white", fg=self.NAVY,
                           font=("Segoe UI", 23, "bold"))
            val.pack(pady=(0, 10))
            self.card_values[key] = val
        ttk.Separator(self.dashboard_tab).pack(fill="x", pady=24)
        ttk.Label(self.dashboard_tab, text="Quick actions", font=("Segoe UI", 13, "bold"),
                  foreground=self.NAVY).pack(anchor="w", pady=(0, 10))
        actions = ttk.Frame(self.dashboard_tab)
        actions.pack(anchor="w")
        ttk.Button(actions, text="＋ Add Student", command=lambda: self.tabs.select(self.students_tab)).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="✓ Mark Attendance", command=lambda: self.tabs.select(self.attendance_tab)).pack(side="left", padx=8)
        ttk.Button(actions, text="▤ View Reports", command=lambda: self.tabs.select(self.reports_tab)).pack(side="left", padx=8)
        self.dashboard_date = ttk.Label(self.dashboard_tab, text="")
        self.dashboard_date.pack(anchor="w", pady=(30, 0))

    def build_students(self):
        ttk.Label(self.students_tab, text="Student Management", font=("Segoe UI", 17, "bold"),
                  foreground=self.NAVY).pack(anchor="w", pady=(0, 12))
        form = ttk.LabelFrame(self.students_tab, text="Student details", padding=12)
        form.pack(fill="x")
        self.student_entries = {}
        fields = [("roll", "Roll number"), ("name", "Full name"),
                  ("course", "Course / Class"), ("email", "Email (optional)")]
        for i, (key, label) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=0, column=i, sticky="w", padx=6, pady=(0, 5))
            ent = ttk.Entry(form, width=24)
            ent.grid(row=1, column=i, sticky="ew", padx=6)
            self.student_entries[key] = ent
            form.columnconfigure(i, weight=1)
        btns = ttk.Frame(self.students_tab)
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="Add Student", style="Accent.TButton", command=self.add_student).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Update Selected", command=self.update_student).pack(side="left", padx=6)
        ttk.Button(btns, text="Delete Selected", command=self.delete_student).pack(side="left", padx=6)
        ttk.Button(btns, text="Clear Form", command=self.clear_student_form).pack(side="left", padx=6)
        searchrow = ttk.Frame(self.students_tab)
        searchrow.pack(fill="x", pady=(3, 7))
        ttk.Label(searchrow, text="Search:").pack(side="left")
        self.student_search = tk.StringVar()
        search = ttk.Entry(searchrow, textvariable=self.student_search, width=34)
        search.pack(side="left", padx=8)
        search.bind("<KeyRelease>", lambda e: self.refresh_students())
        cols = ("roll_no", "name", "course", "email")
        self.student_tree = ttk.Treeview(self.students_tab, columns=cols, show="headings", height=12)
        for col, title, width in zip(cols, ("Roll No.", "Student Name", "Course / Class", "Email"),
                                     (130, 250, 190, 260)):
            self.student_tree.heading(col, text=title)
            self.student_tree.column(col, width=width, anchor="w")
        self.student_tree.pack(fill="both", expand=True)
        self.student_tree.bind("<<TreeviewSelect>>", self.on_student_select)

    def build_attendance(self):
        top = ttk.Frame(self.attendance_tab)
        top.pack(fill="x")
        ttk.Label(top, text="Daily Attendance", font=("Segoe UI", 17, "bold"),
                  foreground=self.NAVY).pack(side="left")
        ttk.Label(top, text="Date (YYYY-MM-DD):").pack(side="left", padx=(30, 6))
        self.att_date = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(top, textvariable=self.att_date, width=14).pack(side="left")
        ttk.Button(top, text="Load", command=self.refresh_attendance).pack(side="left", padx=6)
        ttk.Label(self.attendance_tab, text="Choose a status for each student, then save all changes.",
                  foreground="#64748b").pack(anchor="w", pady=(8, 12))
        cols = ("roll", "name", "course", "status")
        self.att_tree = ttk.Treeview(self.attendance_tab, columns=cols, show="headings", height=15)
        for c, title, width in zip(cols, ("Roll No.", "Student Name", "Course / Class", "Current Status"),
                                   (130, 280, 220, 180)):
            self.att_tree.heading(c, text=title)
            self.att_tree.column(c, width=width, anchor="w")
        self.att_tree.pack(fill="both", expand=True)
        bottom = ttk.Frame(self.attendance_tab)
        bottom.pack(fill="x", pady=10)
        ttk.Button(bottom, text="Set All Present", command=lambda: self.set_all_status("Present")).pack(side="left", padx=(0, 7))
        ttk.Button(bottom, text="Set All Absent", command=lambda: self.set_all_status("Absent")).pack(side="left", padx=7)
        ttk.Button(bottom, text="Save Attendance", style="Accent.TButton", command=self.save_attendance).pack(side="right")

    def build_reports(self):
        ttk.Label(self.reports_tab, text="Attendance Reports", font=("Segoe UI", 17, "bold"),
                  foreground=self.NAVY).pack(anchor="w", pady=(0, 12))
        filters = ttk.LabelFrame(self.reports_tab, text="Report period", padding=12)
        filters.pack(fill="x")
        self.report_start = tk.StringVar(value=date.today().replace(day=1).isoformat())
        self.report_end = tk.StringVar(value=date.today().isoformat())
        ttk.Label(filters, text="From:").grid(row=0, column=0, padx=5)
        ttk.Entry(filters, textvariable=self.report_start, width=14).grid(row=0, column=1, padx=5)
        ttk.Label(filters, text="To:").grid(row=0, column=2, padx=5)
        ttk.Entry(filters, textvariable=self.report_end, width=14).grid(row=0, column=3, padx=5)
        ttk.Button(filters, text="Generate Report", command=self.refresh_report).grid(row=0, column=4, padx=12)
        ttk.Button(filters, text="Export CSV", style="Accent.TButton", command=self.export_csv).grid(row=0, column=5, padx=5)
        cols = ("date", "roll", "name", "course", "status")
        self.report_tree = ttk.Treeview(self.reports_tab, columns=cols, show="headings", height=16)
        for c, title, width in zip(cols, ("Date", "Roll No.", "Student Name", "Course", "Status"),
                                   (130, 120, 250, 190, 120)):
            self.report_tree.heading(c, text=title)
            self.report_tree.column(c, width=width, anchor="w")
        self.report_tree.pack(fill="both", expand=True, pady=(12, 0))

    def validate_date(self, value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except ValueError:
            return False

    def refresh_all(self):
        self.refresh_students()
        self.refresh_attendance()
        self.refresh_report()
        self.refresh_dashboard()

    def refresh_dashboard(self):
        day = date.today().isoformat()
        total, present, absent, late, marked = self.db.dashboard(day)
        for key, value in [("total", total), ("present", present), ("absent", absent),
                           ("late", late), ("marked", marked)]:
            self.card_values[key].configure(text=str(value))
        self.dashboard_date.configure(text=f"Today's date: {day}")

    def refresh_students(self):
        if not hasattr(self, "student_tree"):
            return
        self.student_tree.delete(*self.student_tree.get_children())
        for s in self.db.students(self.student_search.get()):
            self.student_tree.insert("", "end", iid=str(s["id"]),
                                     values=(s["roll_no"], s["name"], s["course"], s["email"]))

    def clear_student_form(self):
        self.selected_student_id = None
        for ent in self.student_entries.values():
            ent.delete(0, "end")
        for item in self.student_tree.selection():
            self.student_tree.selection_remove(item)

    def student_form_values(self):
        values = {k: e.get().strip() for k, e in self.student_entries.items()}
        if not values["roll"] or not values["name"]:
            messagebox.showwarning("Missing details", "Roll number and full name are required.")
            return None
        return values

    def add_student(self):
        v = self.student_form_values()
        if not v:
            return
        try:
            self.db.add_student(v["roll"], v["name"], v["course"], v["email"])
            self.clear_student_form()
            self.refresh_all()
            self.status.set("Student added successfully.")
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate roll number", "That roll number already exists.")

    def on_student_select(self, _event=None):
        selected = self.student_tree.selection()
        if not selected:
            return
        self.selected_student_id = int(selected[0])
        vals = self.student_tree.item(selected[0], "values")
        for key, value in zip(("roll", "name", "course", "email"), vals):
            self.student_entries[key].delete(0, "end")
            self.student_entries[key].insert(0, value)

    def update_student(self):
        if not self.selected_student_id:
            messagebox.showinfo("Select student", "Select a student from the table first.")
            return
        v = self.student_form_values()
        if not v:
            return
        try:
            self.db.update_student(self.selected_student_id, v["roll"], v["name"], v["course"], v["email"])
            self.clear_student_form()
            self.refresh_all()
            self.status.set("Student details updated.")
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate roll number", "That roll number is already in use.")

    def delete_student(self):
        if not self.selected_student_id:
            messagebox.showinfo("Select student", "Select a student from the table first.")
            return
        if messagebox.askyesno("Confirm deletion", "Delete this student and their attendance history?"):
            self.db.delete_student(self.selected_student_id)
            self.clear_student_form()
            self.refresh_all()
            self.status.set("Student deleted.")

    def refresh_attendance(self):
        day = self.att_date.get().strip()
        if not self.validate_date(day):
            messagebox.showerror("Invalid date", "Enter date in YYYY-MM-DD format.")
            return
        self.att_tree.delete(*self.att_tree.get_children())
        self.status_vars.clear()
        for row in self.db.attendance_for_day(day):
            status = row["status"] or "Present"
            iid = str(row["id"])
            self.status_vars[iid] = tk.StringVar(value=status)
            self.att_tree.insert("", "end", iid=iid,
                                 values=(row["roll_no"], row["name"], row["course"], status))
        self.att_tree.bind("<Double-1>", self.edit_attendance_status)
        self.status.set(f"Loaded attendance list for {day}.")

    def edit_attendance_status(self, event):
        item = self.att_tree.identify_row(event.y)
        col = self.att_tree.identify_column(event.x)
        if not item or col != "#4":
            return
        menu = tk.Menu(self, tearoff=0)
        for status in ("Present", "Absent", "Late"):
            menu.add_command(label=status, command=lambda s=status, i=item: self.set_row_status(i, s))
        menu.tk_popup(event.x_root, event.y_root)

    def set_row_status(self, iid, status):
        vals = list(self.att_tree.item(iid, "values"))
        vals[3] = status
        self.att_tree.item(iid, values=vals)

    def set_all_status(self, status):
        for iid in self.att_tree.get_children():
            self.set_row_status(iid, status)

    def save_attendance(self):
        day = self.att_date.get().strip()
        if not self.validate_date(day):
            messagebox.showerror("Invalid date", "Enter date in YYYY-MM-DD format.")
            return
        for iid in self.att_tree.get_children():
            status = self.att_tree.item(iid, "values")[3]
            self.db.mark_attendance(int(iid), day, status)
        self.refresh_dashboard()
        self.refresh_report()
        self.status.set(f"Attendance saved for {day}.")

    def refresh_report(self):
        if not hasattr(self, "report_tree"):
            return
        start, end = self.report_start.get().strip(), self.report_end.get().strip()
        if not self.validate_date(start) or not self.validate_date(end) or start > end:
            return
        self.report_tree.delete(*self.report_tree.get_children())
        for i, row in enumerate(self.db.report_rows(start, end)):
            self.report_tree.insert("", "end", iid=str(i),
                                    values=(row["attendance_date"], row["roll_no"],
                                            row["name"], row["course"], row["status"]))

    def export_csv(self):
        start, end = self.report_start.get().strip(), self.report_end.get().strip()
        if not self.validate_date(start) or not self.validate_date(end) or start > end:
            messagebox.showerror("Invalid date range", "Check the dates. Use YYYY-MM-DD and ensure From is not after To.")
            return
        rows = self.db.report_rows(start, end)
        if not rows:
            messagebox.showinfo("No records", "There are no attendance records in this date range.")
            return
        path = filedialog.asksaveasfilename(
            title="Save attendance report", defaultextension=".csv",
            initialfile=f"attendance_{start}_to_{end}.csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Roll Number", "Student Name", "Course", "Status"])
            for r in rows:
                writer.writerow([r["attendance_date"], r["roll_no"], r["name"], r["course"], r["status"]])
        messagebox.showinfo("Export complete", f"Report exported successfully:\n{path}")
        self.status.set(f"CSV exported: {path}")

    def on_close(self):
        self.db.close()
        self.destroy()
