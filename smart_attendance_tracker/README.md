# Smart Attendance Tracker

A complete Python desktop application for managing student records, marking daily attendance, viewing attendance reports, and exporting records to CSV.

## Features

- Clean graphical interface built with **Tkinter** (included with most Python installations).
- SQLite database: data is saved locally and remains available after closing the app.
- Add, search, update, and delete student records.
- Mark attendance as **Present**, **Absent**, or **Late** for any date.
- Quickly set the whole class as Present or Absent.
- Dashboard with today's student and attendance counts.
- Date-range attendance report.
- Export reports to CSV for Excel or Google Sheets.
- Input validation and duplicate roll-number protection.

## Requirements

- Python 3.9 or newer
- Tkinter
- SQLite (included in Python)

No third-party Python packages are required.

## Run on Windows

1. Install Python from [python.org](https://www.python.org/downloads/).
2. During installation, enable **Add Python to PATH**.
3. Download or clone this repository.
4. Open a terminal in the project folder and run:

```bash
python main.py
```

## Run on Ubuntu / Linux

Install Python and Tkinter if they are missing:

```bash
sudo apt update
sudo apt install python3 python3-tk
```

Then run:

```bash
python3 main.py
```

## How to use

1. Open the **Students** tab and add each student. Roll number and full name are required.
2. Open **Mark Attendance**. The current date is selected automatically.
3. Double-click a student's status cell to choose Present, Absent, or Late.
4. Click **Save Attendance**.
5. Use **Reports & Export** to select a date range and export a CSV file.
6. The **Dashboard** shows today's summary.

## Data storage and backup

The SQLite database is created automatically at `data/attendance.db` on first run. Back up this file regularly. CSV reports can be saved anywhere using the Export CSV button.

## Project structure

```text
smart_attendance_tracker/
├── main.py
├── attendance_app.py
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   └── .gitkeep
└── exports/
    └── .gitkeep
```

## GitHub upload

```bash
git init
git add .
git commit -m "Add Smart Attendance Tracker Python GUI"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/smart-attendance-tracker.git
git push -u origin main
```

Replace `YOUR-USERNAME` with your GitHub username. If the repository already exists and has a README, follow Git's pull/rebase guidance before pushing.

## Notes

- Attendance is stored once per student per date. Saving again updates that student's status for the same date instead of creating duplicate records.
- Deleting a student also deletes that student's attendance history.
- This is a local desktop app, not a cloud or biometric attendance system.
