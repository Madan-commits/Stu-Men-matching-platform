# MentorLink – Student-Mentor Matching and Progress Tracking Platform

## Setup
1. Install: `pip install -r requirements.txt`
2. Create DB: `mysql -u root -p < schema.sql`
3. Edit the `DB` password in `app.py`.
4. Run: `python app.py` → open http://127.0.0.1:5000

Admin login (created on first run): admin@mentor.com / admin123

## Demo flow
Register a mentor (add expertise) → register a student (add interests/skills/goals) →
student requests a ranked mentor → mentor accepts, adds tasks + feedback →
student updates task status → admin monitors progress.
