import random
import time
from datetime import datetime

from flask_babel import gettext
from flask_sqlalchemy import SQLAlchemy
from password_hasher import password_hasher

db = SQLAlchemy()


# Server Configuration
class Config(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_limit = db.Column(db.Integer)  # Limit the number of users in the same room
    enforce_access_hours = db.Column(db.Integer)  # Enforce access hours
    require_password = db.Column(db.Integer)  # Enforce password requirements
    generate_codes = db.Column(db.Integer)  # Allow for one time use code generation
    code_lifetime = db.Column(db.Integer)  # Lifetime of one time use codes


# Users
class Users(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    password_hash = db.Column(db.String(100), nullable=False)
    display_name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(1), nullable=False)
    card_id = db.Column(db.String(30), nullable=True)

    def _repr_(self):
        return '<User %r>' % self.id % "  " % self.name


def user_register(name, password, display_name, type, card_id):
    passw = password_hasher.hash(password)

    user = Users(name=name, password_hash=passw, display_name=display_name, type=type, card_id=card_id)
    db.session.add(user)
    db.session.commit()

    print(gettext(f"Registered user %(name)s", name=name))
    return user


def user_login(name, password):
    user = Users.query.filter(Users.name == name).first()

    confi = Config.query.first()
    if not confi.require_password:
        return (user)

    if user == None:
        return None

    print(password_hasher.hash(password), user.password_hash)
    if not password_hasher.verify(user.password_hash, password):
        return None

    return (user)


# One time use codes
class AccessCodes(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    code = db.Column(db.String(6))
    bind_user = db.Column(db.String(1))  # Y/N
    expires = db.Column(db.Integer)  # Unix timestamp

    def _repr_(self):
        return '<Code %r>' % self.id % " " % self.user_id % " " % self.code % " " % self.bind_user

    def __str__(self):
        return '<Code %r>' % self.code


def generate_access_code(user, bind_user):
    # Delete expired
    AccessCodes.query.filter(AccessCodes.expires < time.time()).delete()
    db.session.commit()

    # Generate random (guarantees uniqueness)
    while True:
        code = "".join([str(random.randint(0, 9)) for _ in range(6)])
        duplicates = AccessCodes.query.filter(AccessCodes.code == code).all()
        if len(duplicates) == 0:
            break

    # Find configuration
    conf = Config.query.first()

    # Set expiration time
    expires = time.time() + conf.code_lifetime

    # Set binding mode
    bind_user_bool = "Y" if bind_user else "N"

    # Add code to the database
    db.session.add(AccessCodes(user_id=user.id, code=code, bind_user=bind_user_bool, expires=expires))
    db.session.commit()

    return code


# Admin logs
class Logs(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    time_stamp = db.Column(db.Integer)  # unix timestamp
    message = db.Column(db.String(120))

    def _repr_(self):
        try:
            return 'user' % self.user.id % 'has "' % self.message % '" at' % self.time_stamp
        except:
            return gettext(u'could not fetch log')

    def __str__(self):
        user = Users.query.filter(Users.id == self.user_id).first()
        if user is None: user = Users(display_name=gettext('deleted user (%(id)s)', id=self.user_id))

        return f"[{str(datetime.utcfromtimestamp(self.time_stamp))}] {user.display_name} {self.message}"


# Access hours
class AccessHours(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    week_day = db.Column(db.Integer, nullable=False)
    start_hour = db.Column(db.Time, nullable=False)
    end_hour = db.Column(db.Time, nullable=False)

    @property
    def user_name(self):
        user = Users.query.filter(Users.id == self.user_id).first()
        if user is None: user = Users(display_name=gettext('deleted user (%(id)s)', id=self.user_id))
        return user.display_name

    @property
    def week_day_name(self):
        week_days = ["", gettext(u'Poniedziałek'), gettext(u'Wtorek'), gettext(u'Środa'), gettext(u'Czwartek'),
                     gettext(u'Piątek'), gettext(u'Sobota'), gettext(u'Niedziela')]
        return week_days[self.week_day]

    @property
    def start_hour_formatted(self):
        return self.start_hour.strftime("%H:%M")

    @property
    def end_hour_formatted(self):
        return self.end_hour.strftime("%H:%M")


def check_access_hours(user, now):
    hours = AccessHours.query.filter(AccessHours.user_id == user.id) \
        .filter(AccessHours.week_day == now.weekday() + 1) \
        .filter(AccessHours.start_hour <= now.time()) \
        .filter(AccessHours.end_hour >= now.time()) \
        .count()
    return hours > 0


# Check for presence in the room
class UserPresence(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    time_stamp = db.Column(db.Integer)  # unix timestamp

    @property
    def user_name(self):
        user = Users.query.filter(Users.id == self.user_id).first()
        if user == None:
            return gettext(u'<Nieznany użytkownik>')
        return f"{user.display_name} ({user.name})"

    @property
    def date(self):
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.time_stamp))
