# Project 27 — Student Feedback Routing System
AI-assisted learning prototype; obtain instructor approval and acknowledge assistance. Use fictional records only. Python 3.10+ and Flutter SDK required. Backend selection subject to instructor approval.

## Windows / VS Code
Open this folder. In terminal 1, set local passwords (replace examples with your own local values; do not capture them):
```powershell
$env:P27_STUDENT_PASSWORD = Read-Host 'Student demo password'
$env:P27_COORDINATOR_PASSWORD = Read-Host 'Coordinator demo password'
$env:P27_REVIEWER_PASSWORD = Read-Host 'Reviewer demo password'
$env:P27_ADMIN_PASSWORD = Read-Host 'Admin demo password'
py -3 backend/server.py
```
Terminal 2:
```powershell
cd frontend
flutter create --platforms=web .
flutter pub get
flutter run -d chrome --web-hostname localhost --web-port 7357
```
If flutter create changes lib/main.dart restore the supplied version. Sign in with role and local password. For coordinator/reviewer choose the routed office. Submit fictional feedback as student, sign in as coordinator to acknowledge, respond, close. Admin sees logs and can run worker. Refresh to see delivery state. Normal delivers in one attempt; transient on second; permanent routes to manual review on third. Reminder at 30 seconds and escalation at 60 seconds (accelerated demonstration thresholds). No real notifications are sent.

## Week 13 only (SA7)
Run isolated API verification in another terminal: `py -3 backend/verify_week13.py`.
Architecture: Flutter Web -> local JSON API -> SQLite; a background worker polls every 5 seconds. The role logins are basic demo safeguards, not Week 14 security evidence. No real messages are sent. Do not deploy. See docs/WEEK13.md for scope, API contract and capture order. Use fictional data and acknowledge AI assistance. Flutter browser build must be verified locally. Do not share credentials or tokens.
