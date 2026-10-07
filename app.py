from flask import Flask, render_template
import os

app = Flask(__name__)

@app.route("/")
def index():
    return render_template('main.html')

@app.route("/author")
def author():
    return render_template('author.html')
