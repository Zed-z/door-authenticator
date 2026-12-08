import os

from flask import Flask, request, session
from flask_babel import Babel

from database import db
from routes import bp


def get_locale():
    lang = session.get('lang')
    if lang in app.config['LANGUAGES']:
        return lang
    return request.accept_languages.best_match(app.config['LANGUAGES'])


# Flask application setup
app = Flask(__name__)
app.secret_key = '!@#$%^&*()!@#$%^&*()!@#$%^&*()'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['BABEL_DEFAULT_LOCALE'] = 'en'
app.config['LANGUAGES'] = ['en', 'pl']
app.config['DOOR_AUTHENTICATOR_API_KEY'] = os.environ.get('DOOR_AUTHENTICATOR_API_KEY')

db.init_app(app)
babel = Babel(app, locale_selector=get_locale)
babel.init_app(app, locale_selector=get_locale)

app.register_blueprint(bp)
