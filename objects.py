from dataclasses import dataclass


@dataclass
class Message:
    time: str
    channelid: str
    userid: str
    message: str

    def json_friendly(self):
        return {
            "time": self.time,
            "channelid": self.channelid,
            "userid": self.userid,
            "message": self.message,
        }


@dataclass
class User:
    username: str
    userid: str
    channels: list[str]  # list of channelids

    def json_friendly(self):
        return {
            "username": self.username,
            "userid": self.userid,
            "channels": self.channels,
        }


@dataclass
class Channel:
    channelname: str
    channelid: str
    original_users: list[str]
    current_users: list[str]
    time_created: str
    time_updated: str

    def json_friendly(self):
        return {
            "channelname": self.channelname,
            "channelid": self.channelid,
            "original_users": self.original_users,
            "current_users": self.current_users,
            "time_created": self.time_created,
            "time_updated": self.time_updated,
        }


@dataclass
class UserUpdate:
    userid: str
    update: dict[str, list[Message]]

    def json_friendly(self):
        update_jsonable = {}
        for channelid, messages in self.update.items():
            update_jsonable[channelid] = [
                message.json_friendly() for message in messages
            ]
        return {"userid": self.userid, "update": update_jsonable}


@dataclass
class ChannelUpdate:
    channelid: str
    update: list[Message]

    def json_friendly(self):
        update_jsonable = [message.json_friendly() for message in self.update]
        return {"channelid": self.channelid, "update": update_jsonable}
