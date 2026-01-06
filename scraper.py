import json
import os
import re
from typing import Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from facebook_api import FacebookAPI
from facebook_graphql import FacebookGraphQL
from facebook_parser import FacebookParser


class FacebookScraper:
    def __init__(self):
        load_dotenv()

        self.session = requests.Session()
        self.base_url = "https://www.facebook.com"
        self.api = FacebookAPI(self.session)
        self.graphql = FacebookGraphQL(self.session)
        self._setup_session()

    def _setup_session(self):
        cookies = os.getenv("FB_COOKIES", "")

        self.session.headers.update(  # this was not fun
            {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
            }
        )

        if cookies:
            for cookie in cookies.split(";"):
                if "=" in cookie:
                    name, value = cookie.strip().split("=", 1)
                    self.session.cookies.set(name, value, domain=".facebook.com")

    def _make_request(self, url: str) -> Optional[str]:
        try:
            response = self.session.get(url, timeout=15, allow_redirects=True)

            if "login" in response.url.lower():
                print(f"Redirected to login - cookies may be invalid or expired")
                print(f"Response status: {response.status_code}")
                return None

            if response.status_code != 200:
                print(f"Bad status code: {response.status_code}")
                print(f"Final URL: {response.url}")
                return None

            return response.text
        except requests.RequestException as e:
            print(f"Error making request to {url}: {str(e)}")
            return None

    def get_profile(self, user_id: str) -> Optional[Dict]:
        url = f"{self.base_url}/{user_id}"
        html = self._make_request(url)

        if not html:
            return None

        profile_data = FacebookParser.extract_profile_data(html, user_id)

        if profile_data:
            return profile_data

        current_user = FacebookParser.extract_current_user(html)
        if current_user and current_user["user_id"] == user_id:
            return {
                "user_id": current_user["user_id"],
                "name": current_user["name"],
                "username": current_user["username"],
                "profile_url": url,
                "bio": "N/A",
                "followers_count": 0,
                "friends_count": 0,
            }

        return None

    def get_posts(self, user_id: str, limit: int = 10) -> Optional[List[Dict]]:
        url = f"{self.base_url}/{user_id}"
        html = self._make_request(url)

        if not html:
            return []

        if not self.graphql.extract_tokens_from_html(html):
            print("Failed to extract tokens from HTML")
            return []

        graphql_response = self.graphql.fetch_timeline_posts(user_id, count=limit)

        if not graphql_response:
            print("Failed to fetch posts via GraphQL")
            return []

        posts = self.graphql.parse_timeline_response(graphql_response)

        if posts:
            results = []
            for post in posts:
                p = {
                    "post_id": post.get("post_id", "unknown"),
                    "author": user_id,
                    "author_name": post.get("author_name", ""),
                    "content": post.get("content", ""),
                    "timestamp": post.get("timestamp", ""),
                    "likes_count": post.get("likes_count", 0),
                    "comments_count": post.get("comments_count", 0),
                    "shares_count": post.get("shares_count", 0),
                    "post_url": post.get("post_url", f"{self.base_url}/{user_id}"),
                }
                results.append(p)
            return results

        return []

    def get_post_likes(self, post_id: str, limit: int = 50) -> Optional[List[Dict]]:
        html = self.api.get_post_page(post_id)

        if not html:
            return []

        reactions = self.api.parse_reactions_from_html(html, limit=limit)

        if reactions:
            return reactions

        return []

    def get_post_comments(self, post_id: str, limit: int = 50) -> Optional[List[Dict]]:
        html = self.api.get_post_page(post_id)

        if not html:
            return []

        comments = self.api.parse_comments_from_html(html, limit=limit)

        if comments:
            results = []
            for comment in comments:
                c = {
                    "comment_id": comment.get("comment_id", "unknown"),
                    "author": comment.get("author", "Unknown"),
                    "author_id": comment.get("author_id", ""),
                    "content": comment.get("content", ""),
                    "timestamp": comment.get("timestamp", ""),
                    "likes_count": comment.get("likes_count", 0),
                    "replies_count": comment.get("replies_count", 0),
                }
                results.append(c)
            return results

        return []

    def get_friends(self, user_id: str, limit: int = 100) -> Optional[List[Dict]]:
        html = self.api.get_friends_page(user_id)

        if not html:
            return []

        friends = self.api.parse_friends_from_html(html, limit=limit)

        if friends:
            results = []
            for friend in friends:
                f = {
                    "user_id": friend.get("user_id", ""),
                    "name": friend.get("name", "Unknown"),
                    "profile_url": friend.get("profile_url", ""),
                    "mutual_friends": friend.get("mutual_friends", 0),
                    "friend_since": friend.get("friend_since", ""),
                }
                results.append(f)
            return results

        return []
