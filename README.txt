EDUTRACK - SCHOOL DROPOUT TRACKING & FOLLOW-UP SYSTEM
======================================================

REQUIREMENTS
- Python 3.10 or newer
- Visual Studio Code
- Internet is NOT required to run the application. (The Google font is optional.)

HOW TO RUN ON WINDOWS
1. Extract the EduTrack.zip file.
2. Open Visual Studio Code.
3. Choose File > Open Folder and select the EduTrack folder.
4. Open Terminal > New Terminal.
5. Run these commands one at a time:

   py -m venv venv
   venv\Scripts\activate
   py -m pip install Flask
   py app.py

   If the activation command is blocked by PowerShell, use Command Prompt terminal
   in VS Code, or run:
   venv\Scripts\python.exe -m pip install Flask
   venv\Scripts\python.exe app.py

6. Open your browser and visit:
   http://127.0.0.1:5000

DEMO TEACHER LOGIN
Username: teacher
Password: edutrack123

FEATURES
- Teacher login
- Dashboard summary
- Add and delete student records
- Daily attendance (Present, Absent, Late)
- Automatic attendance percentage and early-warning risk categories
- Follow-up notes and action history
- Risk overview report and print option
- SQLite database is created automatically as edutrack.db

RISK RULES
Uses up to the latest 30 recorded attendance entries per student:
- High: below 60%
- Medium: 60% to 74%
- Low: 75% or above
- Not rated: no attendance entries

These are example thresholds for a student-support demonstration, not a validated
prediction model. Teachers must review the student's circumstances; the system
must not label a student as certain to drop out.

IMPORTANT PRIVACY / DEMO NOTES
- Use fictional student information for your project demonstration.
- Do not enter real children's personal information without school authorization,
  guardian consent where required, and appropriate safeguards.
- This is a local academic prototype, not a production-ready school system.
- Before public deployment, change app.secret_key, add proper account management,
  enforce HTTPS, add role-based access, backups, audit logs and stronger security.
