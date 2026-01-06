import json
import re
from typing import Dict, List, Optional

from bs4 import BeautifulSoup


class FacebookParser:
    @staticmethod
    def extract_config_value(html: str, name: str) -> Optional[Dict]:
        # fb embeds config data like: ["ConfigName",[],{data},id]
        pattern = rf'\["{name}",\[\],(\{{.+?\}}),\d+\]'
        match = re.search(pattern, html)

        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None

    @staticmethod
    def extract_current_user(html: str) -> Optional[Dict]:
        data = FacebookParser.extract_config_value(html, "CurrentUserInitialData")

        if data:
            return {
                "user_id": data.get("USER_ID"),
                "name": data.get("NAME"),
                "username": data.get("SHORT_NAME"),
                "account_id": data.get("ACCOUNT_ID"),
            }
        return None

    @staticmethod
    def extract_json_scripts(html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        scripts = soup.find_all("script", type="application/json")

        data = []
        for script in scripts:
            try:
                obj = json.loads(script.text)
                data.append(obj)
            except json.JSONDecodeError:
                continue

        return data

    @staticmethod
    def search_in_json_data(json_data: List[Dict], keyword: str) -> List[Dict]:
        results = []

        def search_dict(obj, path=""):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    new_path = f"{path}.{key}" if path else key
                    if (
                        keyword.lower() in str(key).lower()
                        or keyword.lower() in str(value).lower()
                    ):
                        results.append(
                            {
                                "path": new_path,
                                "key": key,
                                "value": value,
                                "type": type(value).__name__,
                            }
                        )
                    search_dict(value, new_path)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    search_dict(item, f"{path}[{i}]")

        for data in json_data:
            search_dict(data)

        return results

    @staticmethod
    def extract_profile_data(html: str, user_id: str) -> Optional[Dict]:
        current_user = FacebookParser.extract_current_user(html)

        if current_user and current_user["user_id"] == user_id:
            return {
                "user_id": current_user["user_id"],
                "name": current_user["name"],
                "username": current_user["username"],
                "profile_url": f"https://www.facebook.com/profile.php?id={user_id}",
                "bio": "N/A",
                "followers_count": 0,
                "friends_count": 0,
            }

        return None

    @staticmethod
    def extract_posts(html: str) -> List[Dict]:
        # TODO: parse posts from HTML - usually in JSON scripts
        return []

    @staticmethod
    def find_graphql_data(html: str) -> List[Dict]:
        results = []

        # fb embeds graphql data in __bbox.result patterns
        pattern = r'"__bbox":\s*\{"result":\s*(\{.+?\})\s*\}'
        matches = re.finditer(pattern, html, re.DOTALL)

        for match in matches:
            try:
                data = json.loads(match.group(1))
                results.append(data)
            except json.JSONDecodeError:
                continue

        return results


def analyze_facebook_html(html_file: str):
    with open(html_file, "r", encoding="utf-8") as f:
        html = f.read()

    print("=" * 60)
    print(f"Analyzing {html_file}")
    print("=" * 60)

    user = FacebookParser.extract_current_user(html)
    if user:
        print(f"\nCurrent User:")
        print(f"  Name: {user['name']}")
        print(f"  User ID: {user['user_id']}")
        print(f"  Username: {user['username']}")

    data = FacebookParser.extract_json_scripts(html)
    print(f"\nFound {len(data)} JSON script tags")

    keywords = ["post", "story", "feed", "timeline"]
    for kw in keywords:
        results = FacebookParser.search_in_json_data(data, kw)
        if results:
            print(f"\nFound '{kw}' in {len(results)} locations")
            for result in results[:3]:
                print(f"  - {result['path']}: {result['type']}")

    gql = FacebookParser.find_graphql_data(html)
    if gql:
        print(f"\nFound {len(gql)} GraphQL responses")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        analyze_facebook_html(sys.argv[1])
    else:
        analyze_facebook_html("profile_response.html")
