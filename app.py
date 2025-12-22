from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory
from flask_swagger_ui import get_swaggerui_blueprint
from markupsafe import escape

from db import get_value, key_exists, set_value
from helpers import generate_channelid, generate_userid
from objects import Channel, ChannelUpdate, Message, User, UserUpdate

app = Flask(__name__)

SWAGGER_URL = "/apidocs"
API_URL = "/static/swagger.yml"

swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL, API_URL, config={"app_name": "ChatAPI"}
)
app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)


@app.route(API_URL)
def show_swagger_yml():
    return send_from_directory("static", "swagger.yml")


@app.route("/updates/user/<userid>", methods=["GET"])
def pull_user_updates(userid: str):
    last_time = request.args.get("last_time", "")
    user_data = get_value(userid)

    if not user_data:
        return jsonify(UserUpdate(userid, {}).json_friendly()), 200

    updates = {}
    for channelid in user_data.get("channels", []):  # type: ignore
        messages = get_value(f"MSG {channelid}")
        if not messages:
            messages = []
        filtered = [Message(**msg) for msg in messages if msg["time"] >= last_time]
        if filtered:
            updates[channelid] = filtered

    return jsonify(UserUpdate(userid, updates).json_friendly()), 200


@app.route("/updates/user", methods=["POST"])
def push_user_updates():
    data = request.get_json()
    if not data or "userid" not in data or "update" not in data:
        return jsonify({"error": "userid and update required"}), 400

    userid = data["userid"]
    update = data["update"]

    user_data = get_value(userid)
    if not user_data:
        return jsonify({"error": "user not found"}), 404

    current_time = datetime.now().isoformat()
    saved_messages = {}

    for channelid, messages in update.items():
        channel_data = get_value(channelid)
        if not channel_data:
            continue
        if userid not in channel_data.get("current_users", []):  # type: ignore
            continue

        existing = get_value(f"MSG {channelid}")
        if not existing:
            existing = []

        channel_msgs = []
        for msg_data in messages:
            msg = Message(
                time=current_time,
                channelid=channelid,
                userid=userid,
                message=str(escape(msg_data.get("message", ""))),
            )
            existing.append(msg.json_friendly())  # type: ignore
            channel_msgs.append(msg)

        set_value(f"MSG {channelid}", existing)
        channel_data["time_updated"] = current_time  # type: ignore
        set_value(channelid, channel_data)
        if channel_msgs:
            saved_messages[channelid] = channel_msgs

    return jsonify(UserUpdate(userid, saved_messages).json_friendly()), 201


@app.route("/updates/channel/<channelid>", methods=["GET"])
def pull_channel_update(channelid: str):
    last_time = request.args.get("last_time", "")
    messages = get_value(f"MSG {channelid}")
    if not messages:
        messages = []
    filtered = [Message(**msg) for msg in messages if msg["time"] >= last_time]
    return jsonify(ChannelUpdate(channelid, filtered).json_friendly()), 200


@app.route("/updates/channel/<channelid>", methods=["POST"])
def push_channel_update(channelid: str):
    data = request.get_json()
    if not data or "update" not in data:
        return jsonify({"error": "update required"}), 400

    channel_data = get_value(channelid)
    if not channel_data:
        return jsonify({"error": "channel not found"}), 404

    update = data["update"]
    current_time = datetime.now().isoformat()

    existing = get_value(f"MSG {channelid}")
    if not existing:
        existing = []

    saved_messages = []
    for msg_data in update:
        userid = msg_data.get("userid", "")
        if userid not in channel_data.get("current_users", []):  # type: ignore
            continue
        msg = Message(
            time=current_time,
            channelid=channelid,
            userid=userid,
            message=str(escape(msg_data.get("message", ""))),
        )
        existing.append(msg.json_friendly())  # type: ignore
        saved_messages.append(msg)

    set_value(f"MSG {channelid}", existing)
    channel_data["time_updated"] = current_time  # type: ignore
    set_value(channelid, channel_data)

    return jsonify(ChannelUpdate(channelid, saved_messages).json_friendly()), 201


@app.route("/user/<userid>", methods=["GET"])
def get_user_info(userid: str):
    user = get_value(userid)
    if not user:
        return jsonify({"error": "user not found"}), 404
    return jsonify(user), 200


@app.route("/channel/<channelid>", methods=["GET"])
def get_channel_info(channelid: str):
    channel = get_value(channelid)
    if not channel:
        return jsonify({"error": "channel not found"}), 404
    return jsonify(channel), 200


@app.route("/user", methods=["POST"])
def create_user():
    data = request.get_json()
    if not data or "username" not in data:
        return jsonify({"error": "username required"}), 400

    username = str(escape(data["username"]))
    userid = generate_userid(username)
    if not userid:
        return jsonify({"error": "invalid username"}), 400
    if key_exists(userid):
        return jsonify({"error": "user already exists"}), 400

    user = User(username=username, userid=userid, channels=[])
    set_value(userid, user.json_friendly())
    return jsonify(user.json_friendly()), 201


@app.route("/channel", methods=["POST"])
def create_channel():
    data = request.get_json()
    if not data or "channelname" not in data or "user_ids" not in data:
        return jsonify({"error": "channelname and user_ids required"}), 400

    channelname = str(escape(data["channelname"]))
    user_ids = data["user_ids"]

    if not isinstance(user_ids, list) or len(user_ids) == 0:
        return jsonify({"error": "user_ids must be a non-empty list"}), 400

    channelid = generate_channelid(channelname, user_ids)
    if not channelid:
        return jsonify({"error": "invalid channel"}), 400
    if key_exists(channelid):
        return jsonify({"error": "channel already exists"}), 400

    for uid in user_ids:
        if not key_exists(uid):
            return jsonify({"error": f"user {uid} not found"}), 404

    current_time = datetime.now().isoformat()
    channel = Channel(
        channelname=channelname,
        channelid=channelid,
        original_users=user_ids,
        current_users=user_ids.copy(),
        time_created=current_time,
        time_updated=current_time,
    )
    set_value(channelid, channel.json_friendly())
    set_value(f"MSG {channelid}", [])

    for uid in user_ids:
        user_data = get_value(uid)
        if user_data:
            user_data["channels"].append(channelid)  # type: ignore
            set_value(uid, user_data)

    return jsonify(channel.json_friendly()), 201


@app.route("/generate/userid/<username>", methods=["GET"])
def public_generate_userid(username: str):
    userid = generate_userid(username)
    if not userid:
        return jsonify({"error": "invalid username"}), 400
    return jsonify({"username": username, "userid": userid}), 200


@app.route("/generate/channelid", methods=["POST"])
def public_generate_channelid():
    data = request.get_json()
    if not data or "channelname" not in data or "user_ids" not in data:
        return jsonify({"error": "channelname and user_ids required"}), 400

    channelname = data["channelname"]
    user_ids = data["user_ids"]

    if not isinstance(user_ids, list) or len(user_ids) == 0:
        return jsonify({"error": "user_ids must be a non-empty list"}), 400

    channelid = generate_channelid(channelname, user_ids)
    if not channelid:
        return jsonify({"error": "invalid input"}), 400

    return jsonify(
        {"channelname": channelname, "user_ids": user_ids, "channelid": channelid}
    ), 200


if __name__ == "__main__":
    app.run(debug=True)
