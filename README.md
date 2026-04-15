# Quizify
Quizify is a modern, interactive real-time quiz platform designed to make learning, assessment, and engagement fun, competitive, and seamless. Whether for classrooms, corporate training, online communities, or casual gaming, Quizify allows users to create, host, and participate in live quizzes with instant feedback and leaderboards.

Markdown# Quizify 🚀

**Real-time Interactive Quiz Platform**  
*Make learning fun, competitive, and engaging.*

![Quizify Banner](https://via.placeholder.com/1200x400?text=Quizify+Banner)

---

## 📌 About Quizify

Quizify is a modern **real-time quiz application** that allows educators, trainers, and event organizers to create and host live quizzes. Participants can join instantly, compete with others, and see live leaderboards.

Whether it's for classrooms, corporate training, webinars, or casual fun with friends — Quizify brings excitement to assessments and knowledge testing.

---

## ✨ Key Features

- **Real-time Multiplayer Quizzes** with live updates
- **Easy Quiz Creation** – Add MCQs, True/False, Short Answer, and Image-based questions
- **Live Leaderboard** – Real-time ranking system
- **Instant Feedback** – Correct answers and explanations shown after each question
- **Multiple Quiz Modes** – Timed quizzes, instant mode, practice mode
- **User Authentication** – Admin, Host, and Player roles
- **Performance Analytics** – Track scores, accuracy, and participation
- **Mobile Responsive** – Works perfectly on phones, tablets, and desktops
- **Join via Room Code** – Simple and fast participation

---

## 🛠️ Tech Stack

| Technology       | Usage                     |
|------------------|---------------------------|
| **Backend**      | Python + Flask            |
| **Database**     | SQLite (Development) / PostgreSQL (Production) |
| **Frontend**     | HTML, CSS, JavaScript, Jinja2 |
| **Real-time**    | Socket.IO                 |
| **Authentication**| Flask-Login               |
| **Styling**      | Bootstrap 5 + Custom CSS  |
| **Deployment**   | Render / Vercel / Heroku  |

---

## 🚀 Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/yourusername/quizify.git
cd quizify
2. Create Virtual Environment
Bashpython -m venv venv
venv\Scripts\activate    # Windows
# source venv/bin/activate  # Linux/Mac
3. Install Dependencies
Bashpip install -r requirements.txt
4. Configure Environment
Copy .env.example to .env and update values if needed.
5. Run the Application
Bashpython run.py
Open your browser and go to: http://localhost:5000

📸 Screenshots
(Add screenshots here)
<img src="https://via.placeholder.com/800x450?text=Homepage" alt="Homepage">
<img src="https://via.placeholder.com/800x450?text=Create+Quiz" alt="Quiz Creation">
<img src="https://via.placeholder.com/800x450?text=Live+Quiz+Screen" alt="Live Quiz">

📂 Project Structure
textquizify/
├── app/
│   ├── templates/       # HTML templates
│   ├── static/          # CSS, JS, images
│   ├── models/          # Database models
│   ├── routes/          # Flask routes
│   └── utils/           # Helper functions
├── instance/            # Database files
├── config.py
├── run.py
└── requirements.txt

🤝 Contributing
Contributions are welcome! Feel free to:

Fork the project
Create your feature branch (git checkout -b feature/amazing-feature)
Commit your changes (git commit -m 'Add some amazing feature')
Push to the branch (git push origin feature/amazing-feature)
Open a Pull Request


📄 License
This project is licensed under the MIT License — see the LICENSE file for details.
