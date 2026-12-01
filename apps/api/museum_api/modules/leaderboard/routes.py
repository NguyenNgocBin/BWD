import flask

import museum_api.modules.leaderboard.controller as leaderboard_controller
import museum_api.modules.auth.middleware as auth_middleware


leaderboard_bp = flask.Blueprint("leaderboard", __name__)

leaderboard_bp.route("/", methods=["GET"])(
    auth_middleware.optional_auth(leaderboard_controller.get_leaderboard)
)
