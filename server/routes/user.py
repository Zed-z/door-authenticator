from flask import request, get_flashed_messages, render_template
from sqlalchemy import desc

from . import bp
from database import Users, Config, generate_access_code, Logs, AccessHours
from errors import errors


@bp.route('/user', methods=['GET','POST'])
def user():
    try:
        # Find user record
        print(request.cookies.get('login'))
        user = Users.query.filter(Users.name == request.cookies.get('login')).first()
        assert(user is not None)

        # Find config
        conf = Config.query.first()

        # Generate one time use codes
        code = generate_access_code(user, False) if conf.generate_codes else None
        bind_code = generate_access_code(user, True) if user.card_id is None else None

    except Exception as e:
        print(repr(e))
        return errors["unknown_error"]

    # Find user data
    user_logs = Logs.query.filter(Logs.user_id == user.id).order_by(desc(Logs.time_stamp)).all()
    hours = AccessHours.query.filter(AccessHours.user_id == user.id).all()
    alerts = get_flashed_messages(with_categories=True)

    return render_template(
        'user.html',
        alerts=alerts,
        user=user,
        code=code,
        bind_code=bind_code,
        logs=user_logs,
        access_hours=hours,
        config=conf
    )
