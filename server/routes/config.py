from flask import request, flash, redirect, url_for
from flask_babel import gettext

from . import bp
from database import Users, Config, db
from errors import errors


@bp.route('/config',methods=['GET','POST'])
def configure():
    if request.method != "POST":
        return errors["post_only"]

    # Admin access only
    try:
        print(request.cookies.get('login'))
        u = Users.query.filter(Users.name == request.cookies.get('login')).filter(Users.type == "A").first()
        assert(u is not None)
    except:
        return errors["admin_only"]

    # Change config
    configuration = Config.query.first()
    configuration.require_password =  1 if request.form.get('require_password') else 0
    configuration.enforce_access_hours = 1 if request.form.get('enforce_access_hours') else 0
    configuration.user_limit = request.form['user_limit']
    configuration.code_lifetime = request.form['code_lifetime']
    configuration.generate_codes = 1 if request.form.get('generate_codes') else 0
    db.session.commit()

    flash(gettext(u"Zmieniono konfigurację."), "info")
    return redirect(url_for('admin'))
