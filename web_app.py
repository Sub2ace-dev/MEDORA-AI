
import os
import uuid
from datetime import datetime, timezone

from flask import (
    Flask, render_template, redirect, url_for,
    flash, session, request
)
from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import (
    StringField, PasswordField, SubmitField,
    TextAreaField, SelectField
)
from wtforms.validators import DataRequired, Length, Email
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import inspect, text

from main import ask_medora


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "MEDORA_SECRET_KEY",
    "local-development-key-change-before-launch"
)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///medora.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# PREFERENCES

AGE_GROUPS = [
    ("under_10", "Under 10"),
    ("10_17", "10–17"),
    ("18_24", "18–24"),
    ("25_34", "25–34"),
    ("35_49", "35–49"),
    ("50_plus", "50+"),
]

LANGUAGES = [
    ("English", "English"),
    ("Nepali", "Nepali"),
    ("Hindi", "Hindi"),
    ("Spanish", "Spanish"),
    ("French", "French"),
    ("German", "German"),
    ("Portuguese", "Portuguese"),
    ("Arabic", "Arabic"),
    ("Chinese", "Chinese"),
    ("Japanese", "Japanese"),
    ("Korean", "Korean"),
    ("Bengali", "Bengali"),
    ("Urdu", "Urdu"),
    ("Russian", "Russian"),
    ("Italian", "Italian"),
    ("Turkish", "Turkish"),
    ("Thai", "Thai"),
    ("Indonesian", "Indonesian"),
]

AGE_INSTRUCTIONS = {
    "under_10": (
        "Use very simple, child-friendly words and short sentences. "
        "Explain medical terms gently."
    ),
    "10_17": (
        "Use clear, approachable language suitable for teenagers. "
        "Explain medical terms in simple words."
    ),
    "18_24": (
        "Use accessible adult language with helpful medical terminology."
    ),
    "25_34": (
        "Give moderately detailed explanations and explain relevant "
        "medical terminology."
    ),
    "35_49": (
        "Give detailed, well-organized explanations with relevant "
        "medical terminology."
    ),
    "50_plus": (
        "Give comprehensive but clear explanations. Define medical "
        "terms and organize information carefully."
    ),
}


def preference_instruction(user):
    age_instruction = AGE_INSTRUCTIONS.get(
        user.age_group,
        AGE_INSTRUCTIONS["18_24"]
    )

    language = user.language or "English"

    return (
        "MEDORA RESPONSE PREFERENCES:\n"
        f"Preferred response language: {language}.\n"
        f"Explanation style: {age_instruction}\n"
        "Follow these preferences. Keep medical accuracy and safety "
        "consistent. Do not diagnose, invent facts, or provide "
        "personalized medication dosages. Explain medical terms clearly. "
        "If the user explicitly requests another language, follow that "
        "request for that answer.\n\n"
        "USER'S MEDICAL QUESTION:\n"
    )


# DATABASE

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    age_group = db.Column(
        db.String(20),
        nullable=False,
        default="18_24"
    )

    language = db.Column(
        db.String(30),
        nullable=False,
        default="English"
    )

    preferences_completed = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    chats = db.relationship("Chat", backref="owner", lazy=True)


class Chat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    conversation_id = db.Column(
        db.String(36),
        nullable=True,
        index=True
    )


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# FORMS

class RegisterForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[DataRequired(), Length(min=3, max=40)]
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=10)]
    )
    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired()]
    )
    submit = SubmitField("Log in")


class ChatForm(FlaskForm):
    question = TextAreaField(
        "Ask MEDORA",
        validators=[DataRequired(), Length(max=2000)]
    )
    submit = SubmitField("Send")


class PreferencesForm(FlaskForm):
    age_group = SelectField(
        "Age group",
        choices=AGE_GROUPS,
        validators=[DataRequired()]
    )
    language = SelectField(
        "Preferred language",
        choices=LANGUAGES,
        validators=[DataRequired()]
    )
    submit = SubmitField("Save and continue")


# HELPERS

def get_recent_conversations():
    all_chats = Chat.query.filter_by(
        user_id=current_user.id
    ).order_by(Chat.created_at.desc()).all()

    recent = []
    seen = set()

    for chat in all_chats:
        conversation_id = chat.conversation_id or "legacy"

        if conversation_id not in seen:
            seen.add(conversation_id)
            recent.append({
                "id": conversation_id,
                "title": chat.title or "Medical conversation",
                "created_at": chat.created_at
            })

    return recent[:30]


def get_preferences_form():
    form = PreferencesForm()
    form.age_group.data = current_user.age_group or "18_24"
    form.language.data = current_user.language or "English"
    return form


# ROUTES

@app.route("/")
def home():
    if current_user.is_authenticated:
        if not current_user.preferences_completed:
            return redirect(url_for("preferences"))
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    form = RegisterForm()

    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()

        if User.query.filter_by(username=username).first():
            flash("That username is already taken.")

        elif User.query.filter_by(email=email).first():
            flash("That email already has an account.")

        else:
            user = User(
                username=username,
                email=email,
                password_hash=generate_password_hash(form.password.data)
            )

            db.session.add(user)
            db.session.commit()

            login_user(user)
            session["active_conversation_id"] = str(uuid.uuid4())

            return redirect(url_for("preferences"))

    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(
            user.password_hash,
            form.password.data
        ):
            login_user(user)
            session["active_conversation_id"] = str(uuid.uuid4())

            if not user.preferences_completed:
                return redirect(url_for("preferences"))

            return redirect(url_for("dashboard"))

        flash("Incorrect email or password.")

    return render_template("login.html", form=form)


@app.route("/preferences", methods=["GET", "POST"])
@login_required
def preferences():
    form = PreferencesForm()

    if request.method == "GET":
        form.age_group.data = current_user.age_group or "18_24"
        form.language.data = current_user.language or "English"

    if form.validate_on_submit():
        if request.form.get("action") == "skip":
            # Keep the account's current/default preferences.
            current_user.preferences_completed = True
        else:
            current_user.age_group = form.age_group.data
            current_user.language = form.language.data
            current_user.preferences_completed = True

        db.session.commit()
        return redirect(url_for("dashboard"))

    return render_template(
        "preferences.html",
        form=form,
        onboarding=not current_user.preferences_completed
    )


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    form = PreferencesForm()

    if request.method == "GET":
        form.age_group.data = current_user.age_group or "18_24"
        form.language.data = current_user.language or "English"

    if form.validate_on_submit():
        current_user.age_group = form.age_group.data
        current_user.language = form.language.data
        current_user.preferences_completed = True

        db.session.commit()
        flash("Your preferences have been saved.")
        return redirect(url_for("settings"))

    return render_template(
        "preferences.html",
        form=form,
        onboarding=False
    )


@app.route("/dashboard")
@login_required
def dashboard():
    if not current_user.preferences_completed:
        return redirect(url_for("preferences"))

    if not session.get("active_conversation_id"):
        session["active_conversation_id"] = str(uuid.uuid4())

    conversation_id = session["active_conversation_id"]

    if conversation_id == "legacy":
        chats = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=None
        ).order_by(Chat.created_at.asc()).all()
    else:
        chats = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=conversation_id
        ).order_by(Chat.created_at.asc()).all()

    return render_template(
        "chat.html",
        chats=chats,
        form=ChatForm(),
        recent_conversations=get_recent_conversations(),
        active_conversation_id=conversation_id
    )


@app.route("/new_conversation")
@login_required
def new_conversation():
    session["active_conversation_id"] = str(uuid.uuid4())
    return redirect(url_for("dashboard"))


@app.route("/conversation/<conversation_id>")
@login_required
def open_conversation(conversation_id):
    if conversation_id == "legacy":
        exists = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=None
        ).first()
    else:
        exists = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=conversation_id
        ).first()

    if not exists:
        flash("That conversation could not be found.")
        return redirect(url_for("dashboard"))

    session["active_conversation_id"] = conversation_id
    return redirect(url_for("dashboard"))


@app.route("/chat", methods=["POST"])
@login_required
def chat():
    if not current_user.preferences_completed:
        return redirect(url_for("preferences"))

    form = ChatForm()

    if not form.validate_on_submit():
        flash("Please enter a valid question.")
        return redirect(url_for("dashboard"))

    question = form.question.data.strip()

    if not question:
        flash("Please enter a medical question.")
        return redirect(url_for("dashboard"))

    conversation_id = session.get("active_conversation_id")

    if not conversation_id:
        conversation_id = str(uuid.uuid4())
        session["active_conversation_id"] = conversation_id

    if conversation_id == "legacy":
        previous_chats = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=None
        ).order_by(Chat.created_at.asc()).all()
    else:
        previous_chats = Chat.query.filter_by(
            user_id=current_user.id,
            conversation_id=conversation_id
        ).order_by(Chat.created_at.asc()).all()

    history = [
        {"question": item.question, "answer": item.answer}
        for item in previous_chats[-10:]
    ]

    try:
        medora_question = preference_instruction(current_user) + question
        answer = ask_medora(medora_question, history)

        if not isinstance(answer, str):
            answer = str(answer)

        new_chat = Chat(
            title=question[:60],
            question=question,
            answer=answer,
            user_id=current_user.id,
            conversation_id=conversation_id
        )

        db.session.add(new_chat)
        db.session.commit()

    except Exception as error:
        db.session.rollback()
        print("MEDORA error:", error)
        flash("MEDORA is temporarily unavailable. Please try again.")

    return redirect(url_for("dashboard"))


@app.route("/logout")
@login_required
def logout():
    logout_user()
    session.pop("active_conversation_id", None)
    return redirect(url_for("login"))


# DATABASE SETUP AND MIGRATIONS

with app.app_context():
    db.create_all()

    user_columns = [
        column["name"]
        for column in inspect(db.engine).get_columns("user")
    ]

    chat_columns = [
        column["name"]
        for column in inspect(db.engine).get_columns("chat")
    ]

    with db.engine.begin() as connection:
        if "age_group" not in user_columns:
            connection.execute(text(
                "ALTER TABLE user ADD COLUMN "
                "age_group VARCHAR(20) NOT NULL DEFAULT '18_24'"
            ))

        if "language" not in user_columns:
            connection.execute(text(
                "ALTER TABLE user ADD COLUMN "
                "language VARCHAR(30) NOT NULL DEFAULT 'English'"
            ))

        if "preferences_completed" not in user_columns:
            connection.execute(text(
                "ALTER TABLE user ADD COLUMN "
                "preferences_completed BOOLEAN NOT NULL DEFAULT 0"
            ))

        if "conversation_id" not in chat_columns:
            connection.execute(text(
                "ALTER TABLE chat ADD COLUMN conversation_id VARCHAR(36)"
            ))


if __name__ == "__main__":
    app.run(debug=True)
