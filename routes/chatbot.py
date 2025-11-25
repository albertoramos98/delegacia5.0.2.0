# routes/chatbot.py
from flask import Blueprint, render_template

chatbot = Blueprint("chatbot", __name__, url_prefix="/chatbot")

@chatbot.route("/")
def index():
    return render_template("chatbot.html")
