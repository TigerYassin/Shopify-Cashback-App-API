from hashlib import sha256


def generate_userid(username: str) -> str:
    if len(username) == 0:
        return ""
    encoded = username.encode()
    hashed = sha256(encoded).hexdigest()
    return hashed


def generate_channelid(channelname: str, original_userids: list[str]) -> str:
    if len(original_userids) == 0 or channelname == "":
        return ""
    unique_id_list = sorted(original_userids)
    concat_ids = " ".join(unique_id_list) + channelname
    channelid = sha256(concat_ids.encode()).hexdigest()
    return channelid
