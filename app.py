import os

from dotenv import load_dotenv
from flask import Flask, request
from flask_restx import Api, Resource, fields

from scraper import FacebookScraper

load_dotenv()

app = Flask(__name__)
app.config["RESTX_MASK_SWAGGER"] = False

api = Api(
    app,
    version="1.0",
    title="Facebook Scraper API",
    description="A Flask-based API for scraping Facebook data",
    doc="/swagger",
)

ns = api.namespace("facebook", description="Facebook scraping operations")

profile_model = api.model(
    "Profile",
    {
        "user_id": fields.String(description="Facebook user ID"),
        "name": fields.String(description="User name"),
        "username": fields.String(description="Username"),
        "profile_url": fields.String(description="Profile URL"),
        "bio": fields.String(description="User bio"),
        "followers_count": fields.Integer(description="Number of followers"),
        "friends_count": fields.Integer(description="Number of friends"),
    },
)

post_model = api.model(
    "Post",
    {
        "post_id": fields.String(description="Post ID"),
        "author": fields.String(description="Post author"),
        "content": fields.String(description="Post content/text"),
        "timestamp": fields.String(description="Post timestamp"),
        "likes_count": fields.Integer(description="Number of likes"),
        "comments_count": fields.Integer(description="Number of comments"),
        "shares_count": fields.Integer(description="Number of shares"),
        "post_url": fields.String(description="Post URL"),
    },
)

like_model = api.model(
    "Like",
    {
        "user_id": fields.String(description="User ID who liked"),
        "name": fields.String(description="User name"),
        "profile_url": fields.String(description="Profile URL"),
        "timestamp": fields.String(description="Like timestamp"),
    },
)

comment_model = api.model(
    "Comment",
    {
        "comment_id": fields.String(description="Comment ID"),
        "author": fields.String(description="Comment author"),
        "author_id": fields.String(description="Author user ID"),
        "content": fields.String(description="Comment text"),
        "timestamp": fields.String(description="Comment timestamp"),
        "likes_count": fields.Integer(description="Number of likes on comment"),
        "replies_count": fields.Integer(description="Number of replies"),
    },
)

friend_model = api.model(
    "Friend",
    {
        "user_id": fields.String(description="User ID"),
        "name": fields.String(description="User name"),
        "profile_url": fields.String(description="Profile URL"),
        "mutual_friends": fields.Integer(description="Number of mutual friends"),
        "friend_since": fields.String(description="Friends since date"),
    },
)

scraper = FacebookScraper()


@ns.route("/profile/<string:user_id>")
class ProfileResource(Resource):
    @ns.doc("get_profile")
    @ns.marshal_with(profile_model)
    @ns.response(200, "Success")
    @ns.response(404, "Profile not found")
    @ns.response(500, "Server error")
    def get(self, user_id):
        try:
            profile = scraper.get_profile(user_id)
            if profile:
                return profile, 200
            return {"message": "Profile not found"}, 404
        except Exception as e:
            api.abort(500, f"Error fetching profile: {str(e)}")


@ns.route("/posts/<string:user_id>")
class PostsResource(Resource):
    @ns.doc("get_posts")
    @ns.marshal_list_with(post_model)
    @ns.response(200, "Success")
    @ns.response(404, "User not found")
    @ns.response(500, "Server error")
    @ns.param("limit", "Maximum number of posts to return", type=int, default=10)
    def get(self, user_id):
        try:
            limit = request.args.get("limit", default=10, type=int)
            posts = scraper.get_posts(user_id, limit=limit)
            if posts is not None:
                return posts, 200
            return {"message": "User not found"}, 404
        except Exception as e:
            api.abort(500, f"Error fetching posts: {str(e)}")


@ns.route("/posts/<string:post_id>/likes")
class PostLikesResource(Resource):
    @ns.doc("get_post_likes")
    @ns.marshal_list_with(like_model)
    @ns.response(200, "Success")
    @ns.response(404, "Post not found")
    @ns.response(500, "Server error")
    @ns.param("limit", "Maximum number of likes to return", type=int, default=50)
    def get(self, post_id):
        try:
            limit = request.args.get("limit", default=50, type=int)
            likes = scraper.get_post_likes(post_id, limit=limit)
            if likes is not None:
                return likes, 200
            return {"message": "Post not found"}, 404
        except Exception as e:
            api.abort(500, f"Error fetching likes: {str(e)}")


@ns.route("/posts/<string:post_id>/comments")
class PostCommentsResource(Resource):
    @ns.doc("get_post_comments")
    @ns.marshal_list_with(comment_model)
    @ns.response(200, "Success")
    @ns.response(404, "Post not found")
    @ns.response(500, "Server error")
    @ns.param("limit", "Maximum number of comments to return", type=int, default=50)
    def get(self, post_id):
        try:
            limit = request.args.get("limit", default=50, type=int)
            comments = scraper.get_post_comments(post_id, limit=limit)
            if comments is not None:
                return comments, 200
            return {"message": "Post not found"}, 404
        except Exception as e:
            api.abort(500, f"Error fetching comments: {str(e)}")


@ns.route("/friends/<string:user_id>")
class FriendsResource(Resource):
    @ns.doc("get_friends")
    @ns.marshal_list_with(friend_model)
    @ns.response(200, "Success")
    @ns.response(404, "User not found")
    @ns.response(500, "Server error")
    @ns.param("limit", "Maximum number of friends to return", type=int, default=100)
    def get(self, user_id):
        try:
            limit = request.args.get("limit", default=100, type=int)
            friends = scraper.get_friends(user_id, limit=limit)
            if friends is not None:
                return friends, 200
            return {"message": "User not found"}, 404
        except Exception as e:
            api.abort(500, f"Error fetching friends: {str(e)}")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5001)
