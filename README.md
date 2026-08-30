# 💰 Expense Tracker

> A modern full-stack personal finance web application built with Flask and PostgreSQL to help users manage income, expenses, savings, and financial activity from one place.

---

## ✨ Overview

**Expense Tracker** is a web-based personal finance management application designed to make everyday money tracking simple and organized.

Users can record their income, expenses, and savings, view financial summaries, analyze spending patterns, and maintain a complete transaction history.

The application also includes an **Admin Dashboard** where authorized administrators can view registered users, login activity, and complete transaction details.

---

## 🚀 Key Features

### 👤 User Authentication
- 🔐 User registration and login
- 🔑 Secure password hashing
- 🚪 Logout functionality
- 📝 Login activity tracking

### 💸 Transaction Management
- ➕ Add income
- ➖ Add expenses
- 💰 Add savings
- 📅 Select transaction date
- 🏷️ Categorize transactions
- ✏️ Add custom details for `Other` expenses

### 📊 Financial Dashboard
- 💵 Total income
- 💳 Total expenses
- 🏦 Total savings
- ⚖️ Current balance
- 📌 Outstanding amount
- 📈 Financial visualization

### 📚 Transaction History
- Complete transaction history
- Date-wise records
- Category-wise records
- Transaction type
- Amount tracking
- Custom `Other` expense descriptions

### 📈 Statistics & Analysis
- Date-based filtering
- Category-based filtering
- Income analysis
- Expense analysis
- Savings analysis
- Balance calculation
- Category-wise expense breakdown

### 🤖 Smart Spending Analysis
The application analyzes spending activity and provides useful financial suggestions based on recorded transactions.

### 👨‍💼 Admin Dashboard
Authorized administrators can:

- 👥 View all registered users
- 🔐 View user login history
- 💰 View individual user income
- 💸 View individual user expenses
- 🏦 View individual user savings
- 📊 View category-wise expenses
- 📋 View complete transaction history

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| 🎨 Frontend | HTML5, CSS3 |
| ⚙️ Backend | Python, Flask |
| 🗄️ Database | PostgreSQL |
| 📊 Visualization | Matplotlib |
| 🔐 Authentication | Werkzeug Password Hashing |
| 🐍 Language | Python 3 |
| 📦 Database Driver | Psycopg2 |
| 🔧 Configuration | python-dotenv |
| 🌱 Version Control | Git & GitHub |

---

## 📂 Project Structure

```text
Expense-Tracker/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env
│
├── static/
│   ├── css/
│   │   └── style.css
│   │
│   ├── image/
│   │   └── icon.jpg
│   │
│   └── graphs/
│       └── generated graphs
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── dashboard.html
│   ├── add_expense.html
│   ├── history.html
│   ├── statistics.html
│   ├── stats_result.html
│   ├── profile.html
│   ├── admin_users.html
│   └── admin_user_detail.html
│
└── utils/
    ├── analyzer.py
    ├── filters.py
    └── graph.py

    

## 👨‍💻 Author

### UTKARSH VERMA

🎓 Computer Science Student  
💻 Full-Stack Developer in Progress  
🚀 Interested in Python, Flask, PostgreSQL and Software Development

### 🔗 GitHub

https://github.com/utkarshverma7222-jpg

---

## ⭐ Support

If you found this project useful, consider giving the repository a ⭐ on GitHub!

> Built with Python 🐍 + Flask ⚡ + PostgreSQL 🐘