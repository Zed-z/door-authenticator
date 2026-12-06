import time
from datetime import datetime

from flask import request, flash, redirect, url_for
from flask_babel import gettext

from . import bp
from database import Users, AccessHours, db, Logs
from errors import errors


@bp.route('/permsadd', methods=['POST'])
def permsadd():

    # Admin access only
    try:
        print(request.cookies.get('login'))
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)
    except:
        return errors["admin_only"]

    try:
        # Read form
        user_id = request.form["user_id"]
        week_day = request.form["week_day"]

        start_hour = datetime.strptime(request.form["start_hour"], '%H:%M').time()
        end_hour = datetime.strptime(request.form["end_hour"], '%H:%M').time()
        if start_hour >= end_hour:
            flash(gettext(u'Niewłaściwy przedział czasu!'), "error")
            return redirect(url_for("routes.admin"))

        # Add permissions
        ah = AccessHours(user_id=user_id, week_day=week_day, start_hour=start_hour, end_hour=end_hour)
        db.session.add(ah)
        db.session.commit()

        # Log event
        log = Logs(user_id=u.id, time_stamp=time.time(), message=gettext(u' dodał uprawnienia ') + str(ah.id))
        db.session.add(log)
        db.session.commit()

        flash(gettext(u'Nadano uprawnienia.'), "info")
        return redirect(url_for("routes.admin"))

    except:
        flash(gettext(u'Nie udało się nadać uprawnień!'), "error")
        return redirect(url_for("routes.admin"))
