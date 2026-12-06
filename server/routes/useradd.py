import time

from flask import request, flash, redirect, url_for
from flask_babel import gettext

from . import bp
from database import Users, user_register, db, Logs
from errors import errors


@bp.route("/useradd",methods=['POST'])
def useradd():
    if request.method != "POST":
        return errors["post_only"]

    # Admin access only
    try:
        print(request.cookies.get('login'))
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)
    except:
        return errors["admin_only"]

    try:
        # Read form
        username = request.form['name']
        display_name = request.form['display_name']
        password = request.form['passwd']
        user_type = "A" if request.form.get('is_admin') else "N"

        # Add user
        user = user_register(username,password,display_name,user_type,None)
        assert(user is not None)

        # Log event
        log = Logs(user_id=u.id, time_stamp=time.time(), message=gettext(u' dodał użytkownika ') + display_name)
        db.session.add(log)
        db.session.commit()

        flash(gettext(u'Dodano pracownika.'), "info")
        return redirect(url_for("routes.admin"))

    except Exception as e:
        print(e)
        flash(gettext(u'Nie udało się dodać pracownika!'), "error")
        return redirect(url_for("routes.admin"))
