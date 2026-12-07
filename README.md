# ⏱️ Uptime Monitor

Ek powerful, self-hosted website uptime monitoring tool jo aapki websites ko har 1 minute mein check karta hai aur unka status (Online/Offline) aur Uptime % track karta hai. Ye ek premium dark-themed dashboard aur admin panel ke sath aata hai.

## ✨ Features

- **Real-time Monitoring:** Har 1 minute mein saari websites ko ping karta hai.
- **Public Dashboard:** Bina login ke koi bhi website ka status dekh sakta hai.
- **Admin Panel:** Website add/delete karne ke liye secure login system.
- **Hourly Breakdown:** Pichle 24 ghante ka data 1-hour bars mein (Green/Yellow/Red color coded).
- **Uptime Percentage:** Har website ka 30-din ka uptime percentage calculate karta hai.
- **SQLite Database:** Halka aur fast backend (koi external DB install nahi karna padta).
- **Premium Dark UI:** Modern glassmorphism design, fully responsive (mobile friendly).
- **REST API:** `/api/status` endpoint se raw JSON data nikal sakte hain.

## 🛠️ Tech Stack

- **Backend:** Python, Flask
- **Database:** SQLite3
- **Scheduler:** APScheduler (Background tasks)
- **HTTP Requests:** Requests
- **Frontend:** HTML, CSS (Custom Dark Theme), Vanilla JavaScript

---

## 🚀 Setup & Installation

### 1. Requirements
Aapke system mein **Python 3.8+** installed hona chahiye.

### 2. Dependencies Install Karein
Terminal / PowerShell kholein aur project folder mein jayein, phir ye command chalayein:
```bash
pip install flask apscheduler requests werkzeug
```

### 3. Run Website
Apne website ko start kara
```bash
python3 app.py
```
