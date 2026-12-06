import time

from flask import request, make_response, redirect, url_for, flash, get_flashed_messages, render_template
from flask_babel import gettext

from . import bp
from database import user_login, Logs, db, Config


@bp.route('/', methods=['GET','POST'])
def root():
    if request.method == 'POST':

        # Read Form
        login = request.form['login']
        password = request.form['password']

        try:
            user = user_login(login, password)
            assert(user is not None)

            # Log the event
            log = Logs(user_id=user.id, time_stamp=time.time(), message=gettext(u' zalogował się'))

            # Redirect to Admin
            if user.type == "A":
                resp = make_response(redirect(url_for("routes.admin")))
                resp.set_cookie('login', login)
                db.session.add(log)
                db.session.commit()
                return resp

            # Redirect to User
            elif user.type == "N":
                resp = make_response(redirect(url_for("routes.user")))
                resp.set_cookie('login', login)
                db.session.add(log)
                db.session.commit()
                return resp

        except Exception as e:
            print(e)
            flash(gettext(u'Niepowodzenie logowania!'), "error")
            return redirect(url_for("routes.root"))

    # Find Config
    conf = Config.query.first()

    alerts = get_flashed_messages(with_categories=True)
    return render_template('index.html', alerts=alerts, config=conf)
