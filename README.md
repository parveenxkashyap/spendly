# Spendly

A lightweight Flask + SQLite personal expense tracker with user authentication, dashboard summaries, and full expense CRUD.

## Quick Start

```bash
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5001` in your browser.

## Features

- User registration, login, logout, and profile editing with hashed passwords (`werkzeug.security`)
- SQLite persistence (`database/db.py`) with foreign-key enforcement
- Expense dashboard with total spend and add/edit/delete workflows
- Automated `pytest` suite covering auth, profile updates, and expense CRUD isolation

## Running Tests

```bash
pytest -v
```
