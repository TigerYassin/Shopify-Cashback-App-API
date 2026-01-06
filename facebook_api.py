import requests
import re
import json
from typing import Dict, List, Optional
from bs4 import BeautifulSoup


class FacebookAPI:
    def __init__(self, session: requests.Session):
        self.session = session
        self.fb_dtsg = None
        self.lsd_token = None
        self.user_id = None

    def extract_tokens(self, html: str) -> bool:
        dtsg_pattern = r'"DTSGInitialData"[^}]*"token":"([^"]+)"'
        dtsg_match = re.search(dtsg_pattern, html)
        if dtsg_match:
            self.fb_dtsg = dtsg_match.group(1)

        lsd_pattern = r'"LSD"[^}]*"token":"([^"]+)"'
        lsd_match = re.search(lsd_pattern, html)
        if lsd_match:
            self.lsd_token = lsd_match.group(1)

        user_pattern = r'"USER_ID":"(\d+)"'
        user_match = re.search(user_pattern, html)
        if user_match:
            self.user_id = user_match.group(1)

        return bool(self.fb_dtsg and self.lsd_token)

    def parse_posts_from_html(self, html: str, limit: int = 10) -> List[Dict]:
        posts = []
        seen = set()

        soup = BeautifulSoup(html, 'lxml')
        scripts = soup.find_all('script', type='application/json')

        for script in scripts:
            try:
                data = json.loads(script.text)
                found = self._extract_posts_from_json(data)

                for post in found:
                    post_id = post.get('post_id', '')

                    if post_id in seen:
                        continue

                    if self._is_garbage_post(post):
                        continue

                    seen.add(post_id)
                    posts.append(post)

                    if len(posts) >= limit:
                        break

                if len(posts) >= limit:
                    break

            except (json.JSONDecodeError, AttributeError):
                continue

        return posts[:limit]

    def _extract_posts_from_json(self, obj, posts=None) -> List[Dict]:
        if posts is None:
            posts = []

        if isinstance(obj, dict):
            if self._looks_like_post(obj):
                post_data = self._parse_post_object(obj)
                if post_data:
                    posts.append(post_data)

            for value in obj.values():
                self._extract_posts_from_json(value, posts)

        elif isinstance(obj, list):
            for item in obj:
                self._extract_posts_from_json(item, posts)

        return posts

    def _looks_like_post(self, obj: dict) -> bool:
        indicators = [
            'message', 'story', 'created_time', 'post_id',
            'comet_sections', 'feedback', 'attachments'
        ]

        matches = sum(1 for ind in indicators if ind in str(obj).lower())
        return matches >= 2

    def _is_garbage_post(self, post: dict) -> bool:
        post_id = post.get('post_id', '')
        content = post.get('content', '')

        skip = [
            'WebWorkerV2',
            'adp_',
            'Meta AI',
            'By using Meta AI',
        ]

        for indicator in skip:
            if indicator in post_id:
                return True

        for indicator in skip:
            if indicator in content:
                return True

        if not content and post_id.isdigit() and len(post_id) > 10:
            return True

        return False

    def _parse_post_object(self, obj: dict) -> Optional[Dict]:
        try:
            post = {}

            pid = self._find_value_recursive(obj, ['id', 'post_id', 'story_id'])
            if pid:
                post['post_id'] = str(pid)

            content = self._find_value_recursive(obj, ['message', 'text', 'story', 'content'])
            if content and isinstance(content, str):
                post['content'] = content[:500]

            ts = self._find_value_recursive(obj, ['created_time', 'publish_time', 'timestamp', 'time'])
            if ts:
                if isinstance(ts, (int, float)):
                    post['timestamp'] = str(ts)
                elif isinstance(ts, str):
                    post['timestamp'] = ts

            feedback = self._find_value_recursive(obj, ['feedback'])
            if feedback and isinstance(feedback, dict):
                reactions = self._find_value_recursive(feedback, ['reaction_count', 'like_count'])
                if isinstance(reactions, dict):
                    post['likes_count'] = reactions.get('count', 0)
                elif isinstance(reactions, int):
                    post['likes_count'] = reactions

                comments = self._find_value_recursive(feedback, ['total_comment_count', 'comment_count'])
                if isinstance(comments, int):
                    post['comments_count'] = comments

                shares = self._find_value_recursive(feedback, ['share_count'])
                if isinstance(shares, dict):
                    post['shares_count'] = shares.get('count', 0)
                elif isinstance(shares, int):
                    post['shares_count'] = shares

            if 'post_id' in post or 'content' in post:
                return post

        except Exception:
            pass

        return None

    def _find_value_recursive(self, obj, keys: List[str], depth: int = 0, max_depth: int = 5):
        if depth > max_depth:
            return None

        if isinstance(obj, dict):
            for key in keys:
                if key in obj:
                    value = obj[key]
                    if not isinstance(value, (dict, list)):
                        return value
                    if value:
                        return value

            for value in obj.values():
                result = self._find_value_recursive(value, keys, depth + 1, max_depth)
                if result is not None:
                    return result

        elif isinstance(obj, list):
            for item in obj:
                result = self._find_value_recursive(item, keys, depth + 1, max_depth)
                if result is not None:
                    return result

        return None

    def get_post_page(self, post_id: str) -> Optional[str]:
        url = f"https://www.facebook.com/{post_id}"
        try:
            response = self.session.get(url, timeout=15, allow_redirects=True)
            if response.status_code == 200 and 'login' not in response.url.lower():
                return response.text
        except requests.RequestException:
            pass
        return None

    def parse_reactions_from_html(self, html: str, limit: int = 50) -> List[Dict]:
        # TODO: need to parse the reactions dialog HTML
        return []

    def parse_comments_from_html(self, html: str, limit: int = 50) -> List[Dict]:
        comments = []
        soup = BeautifulSoup(html, 'lxml')
        scripts = soup.find_all('script', type='application/json')

        for script in scripts:
            try:
                data = json.loads(script.text)
                found_comments = self._extract_comments_from_json(data)
                comments.extend(found_comments)

                if len(comments) >= limit:
                    break
            except (json.JSONDecodeError, AttributeError):
                continue

        return comments[:limit]

    def _extract_comments_from_json(self, obj, comments=None) -> List[Dict]:
        if comments is None:
            comments = []

        if isinstance(obj, dict):
            if self._looks_like_comment(obj):
                comment_data = self._parse_comment_object(obj)
                if comment_data:
                    comments.append(comment_data)

            for value in obj.values():
                self._extract_comments_from_json(value, comments)

        elif isinstance(obj, list):
            for item in obj:
                self._extract_comments_from_json(item, comments)

        return comments

    def _looks_like_comment(self, obj: dict) -> bool:
        indicators = ['comment', 'author', 'body', 'text', 'message']
        matches = sum(1 for ind in indicators if ind in str(obj).lower())
        return matches >= 2

    def _parse_comment_object(self, obj: dict) -> Optional[Dict]:
        try:
            comment = {}

            if 'id' in obj:
                comment['comment_id'] = str(obj['id'])

            if 'author' in obj:
                if isinstance(obj['author'], dict):
                    comment['author'] = obj['author'].get('name', 'Unknown')
                    comment['author_id'] = str(obj['author'].get('id', ''))
                else:
                    comment['author'] = str(obj['author'])

            for field in ['body', 'text', 'message', 'content']:
                if field in obj and obj[field]:
                    comment['content'] = str(obj[field])[:500]
                    break

            for field in ['created_time', 'timestamp']:
                if field in obj:
                    comment['timestamp'] = str(obj[field])
                    break

            if 'comment_id' in comment or 'content' in comment:
                return comment

        except Exception:
            pass

        return None

    def get_friends_page(self, user_id: str) -> Optional[str]:
        url = f"https://www.facebook.com/{user_id}/friends"
        try:
            response = self.session.get(url, timeout=15, allow_redirects=True)
            if response.status_code == 200 and 'login' not in response.url.lower():
                return response.text
        except requests.RequestException:
            pass
        return None

    def parse_friends_from_html(self, html: str, limit: int = 100) -> List[Dict]:
        friends = []
        soup = BeautifulSoup(html, 'lxml')
        scripts = soup.find_all('script', type='application/json')

        for script in scripts:
            try:
                data = json.loads(script.text)
                found_friends = self._extract_friends_from_json(data)
                friends.extend(found_friends)

                if len(friends) >= limit:
                    break
            except (json.JSONDecodeError, AttributeError):
                continue

        return friends[:limit]

    def _extract_friends_from_json(self, obj, friends=None) -> List[Dict]:
        if friends is None:
            friends = []

        if isinstance(obj, dict):
            if self._looks_like_friend(obj):
                friend_data = self._parse_friend_object(obj)
                if friend_data:
                    friends.append(friend_data)

            for value in obj.values():
                self._extract_friends_from_json(value, friends)

        elif isinstance(obj, list):
            for item in obj:
                self._extract_friends_from_json(item, friends)

        return friends

    def _looks_like_friend(self, obj: dict) -> bool:
        indicators = ['name', 'profile_url', 'mutual_friends', 'friend']
        matches = sum(1 for ind in indicators if ind in str(obj).lower())
        return matches >= 2

    def _parse_friend_object(self, obj: dict) -> Optional[Dict]:
        try:
            friend = {}

            if 'id' in obj:
                friend['user_id'] = str(obj['id'])

            if 'name' in obj:
                friend['name'] = str(obj['name'])

            if 'url' in obj:
                friend['profile_url'] = str(obj['url'])
            elif 'profile_url' in obj:
                friend['profile_url'] = str(obj['profile_url'])

            if 'mutual_friends_count' in obj:
                friend['mutual_friends'] = int(obj['mutual_friends_count'])

            if 'user_id' in friend or 'name' in friend:
                return friend

        except Exception:
            pass

        return None
