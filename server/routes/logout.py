from flask import redirect, url_for

from . import bp


@bp.route("/logout", methods=['POST','GET'])
def logout():
    resp = redirect(url_for("routes.root"))
    resp.set_cookie("login", '', expires=0)
    return resp
