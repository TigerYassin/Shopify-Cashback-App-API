import requests
import json
import re
from typing import Dict, List, Optional
from urllib.parse import urlencode


class FacebookGraphQL:
    def __init__(self, session: requests.Session):
        self.session = session
        self.graphql_url = "https://www.facebook.com/api/graphql/"

        # tokens we pull from page HTML
        self.fb_dtsg = None
        self.lsd_token = None
        self.user_id = None
        self.jazoest = None
        self.spin_r = None
        self.spin_b = "trunk"
        self.spin_t = None

    def extract_tokens_from_html(self, html: str) -> bool:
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

        spin_r_pattern = r'"__spin_r":(\d+)'
        spin_r_match = re.search(spin_r_pattern, html)
        if spin_r_match:
            self.spin_r = spin_r_match.group(1)

        spin_t_pattern = r'"__spin_t":(\d+)'
        spin_t_match = re.search(spin_t_pattern, html)
        if spin_t_match:
            self.spin_t = spin_t_match.group(1)

        if self.user_id:
            self.jazoest = self._generate_jazoest(self.user_id)

        return bool(self.fb_dtsg and self.lsd_token and self.user_id)

    def _generate_jazoest(self, user_id: str) -> str:
        # jazoest is basically a checksum - sum the digits
        total = sum(int(c) for c in user_id if c.isdigit())
        return f"2{total}"

    def fetch_timeline_posts(self, profile_id: str, cursor: Optional[str] = None, count: int = 10) -> Optional[Dict]:
        if not self.fb_dtsg:
            print("Error: Tokens not initialized. Call extract_tokens_from_html first.")
            return None

        doc_id = "25654625257558458"

        variables = {
            "afterTime": None,
            "beforeTime": None,
            "count": count,
            "cursor": cursor,
            "feedLocation": "TIMELINE",
            "feedbackSource": 0,
            "focusCommentID": None,
            "memorializedSplitTimeFilter": None,
            "omitPinnedPost": True,
            "postedBy": {"group": "OWNER"},
            "privacy": None,
            "privacySelectorRenderLocation": "COMET_STREAM",
            "renderLocation": "timeline",
            "scale": 2,
            "stream_count": 1,
            "taggedInOnly": None,
            "trackingCode": None,
            "useDefaultActor": False,
            "id": profile_id,
            # bunch of relay provider stuff fb needs
            "__relay_internal__pv__GHLShouldChangeAdIdFieldNamerelayprovider": True,
            "__relay_internal__pv__GHLShouldChangeSponsoredDataFieldNamerelayprovider": True,
            "__relay_internal__pv__CometUFICommentAvatarStickerAnimatedImagerelayprovider": False,
            "__relay_internal__pv__IsWorkUserrelayprovider": False,
            "__relay_internal__pv__TestPilotShouldIncludeDemoAdUseCaserelayprovider": False,
            "__relay_internal__pv__FBReels_deprecate_short_form_video_context_gkrelayprovider": True,
            "__relay_internal__pv__FeedDeepDiveTopicPillThreadViewEnabledrelayprovider": False,
            "__relay_internal__pv__FBReels_enable_view_dubbed_audio_type_gkrelayprovider": True,
            "__relay_internal__pv__CometImmersivePhotoCanUserDisable3DMotionrelayprovider": False,
            "__relay_internal__pv__WorkCometIsEmployeeGKProviderrelayprovider": False,
            "__relay_internal__pv__IsMergQAPollsrelayprovider": False,
            "__relay_internal__pv__FBReels_enable_meta_ai_label_gkrelayprovider": True,
            "__relay_internal__pv__FBReelsMediaFooter_comet_enable_reels_ads_gkrelayprovider": True,
            "__relay_internal__pv__FBUnifiedLightweightVideoAttachmentWrapper_wearable_attribution_on_comet_reels_qerelayprovider": False,
            "__relay_internal__pv__CometUFIReactionsEnableShortNamerelayprovider": False,
            "__relay_internal__pv__CometUFIShareActionMigrationrelayprovider": True,
            "__relay_internal__pv__CometUFI_dedicated_comment_routable_dialog_gkrelayprovider": False,
            "__relay_internal__pv__StoriesArmadilloReplyEnabledrelayprovider": True,
            "__relay_internal__pv__FBReelsIFUTileContent_reelsIFUPlayOnHoverrelayprovider": True,
            "__relay_internal__pv__GroupsCometGYSJFeedItemHeightrelayprovider": 150,
            "__relay_internal__pv__ShouldEnableBakedInTextStoriesrelayprovider": False,
            "__relay_internal__pv__StoriesShouldIncludeFbNotesrelayprovider": False
        }

        form_data = {
            "__aaid": "0",
            "__user": self.user_id,
            "__a": "1",
            "__req": "1",
            "__hs": "20459.HCSV2:comet_pkg.2.1...0",
            "dpr": "2",
            "__ccg": "UNKNOWN",
            "__rev": self.spin_r or "1031674866",
            "__s": "",
            "__hsi": "",
            "__dyn": "",
            "__csr": "",
            "__comet_req": "15",
            "fb_dtsg": self.fb_dtsg,
            "jazoest": self.jazoest,
            "lsd": self.lsd_token,
            "__spin_r": self.spin_r or "1031674866",
            "__spin_b": self.spin_b,
            "__spin_t": self.spin_t or "",
            "__crn": "comet.fbweb.CometProfileTimelineListViewRoute",
            "fb_api_caller_class": "RelayModern",
            "fb_api_req_friendly_name": "ProfileCometTimelineFeedRefetchQuery",
            "variables": json.dumps(variables),
            "server_timestamps": "true",
            "doc_id": doc_id
        }

        headers = {
            "accept": "*/*",
            "content-type": "application/x-www-form-urlencoded",
            "x-fb-friendly-name": "ProfileCometTimelineFeedRefetchQuery",
            "x-fb-lsd": self.lsd_token,
            "origin": "https://www.facebook.com",
            "referer": f"https://www.facebook.com/{profile_id}",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin"
        }

        try:
            response = self.session.post(
                self.graphql_url,
                data=urlencode(form_data),
                headers=headers,
                timeout=15
            )

            if response.status_code == 200:
                # fb sometimes returns multiple json objects split by newlines
                text = response.text.strip()

                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    lines = text.split('\n')
                    for line in lines:
                        if line.strip():
                            try:
                                data = json.loads(line)
                                if 'data' in data:
                                    return data
                            except json.JSONDecodeError:
                                continue

                print("Could not parse GraphQL response")
                return None
            else:
                print(f"GraphQL request failed with status {response.status_code}")
                return None

        except Exception as e:
            print(f"Error making GraphQL request: {str(e)}")
            return None

    def parse_timeline_response(self, response: Dict) -> List[Dict]:
        posts = []

        try:
            data = response.get('data', {})
            node = data.get('node', {})

            timeline_data = node.get('timeline_list_feed_units') or node.get('timeline_list_data', {})

            edges = []
            if isinstance(timeline_data, dict):
                edges = timeline_data.get('edges', [])
            elif isinstance(timeline_data, list):
                edges = timeline_data

            for edge in edges:
                if isinstance(edge, dict):
                    node_data = edge.get('node', {})
                    post = self._extract_story_post(node_data)
                    if post and post.get('post_id'):
                        posts.append(post)

        except Exception as e:
            print(f"Error parsing timeline response: {str(e)}")
            import traceback
            traceback.print_exc()

        return posts

    def _extract_story_post(self, story: Dict) -> Optional[Dict]:
        try:
            post = {}

            post['post_id'] = story.get('id', '')

            feedback = story.get('feedback', {})
            if feedback:
                author = feedback.get('owning_profile', {})
                post['author_name'] = author.get('name', '')
                post['author_id'] = author.get('id', '')
                post['post_url'] = feedback.get('url', '')

            sections = story.get('comet_sections', {})

            ts_section = sections.get('timestamp', {})
            if ts_section:
                ts_story = ts_section.get('story', {})
                created = ts_story.get('creation_time')
                if created:
                    post['timestamp'] = str(created)
                url = ts_story.get('url', '')
                if url:
                    post['post_url'] = url
            if sections:
                content_sec = sections.get('content', {})
                if content_sec:
                    content_story = content_sec.get('story', {})
                    inner_sections = content_story.get('comet_sections', {})

                    msg_sec = inner_sections.get('message', {})
                    if msg_sec:
                        msg_story = msg_sec.get('story', {})
                        msg = msg_story.get('message', {})
                        text = msg.get('text', '')
                        if text:
                            post['content'] = text

                    if not post.get('content'):
                        container = inner_sections.get('message_container', {})
                        if container:
                            c_story = container.get('story', {})
                            c_msg = c_story.get('message', {})
                            text = c_msg.get('text', '')
                            if text:
                                post['content'] = text

            if not post.get('content'):
                attachments = story.get('attachments', [])
                for att in attachments:
                    if isinstance(att, dict):
                        media = att.get('media', {})
                        if isinstance(media, dict):
                            cap = media.get('accessibility_caption') or media.get('alt_text', '')
                            if cap:
                                post['content'] = cap
                                break

            # engagement stuff is nested pretty deep
            if sections:
                fb_section = sections.get('feedback', {})
                if fb_section:
                    fb_story = fb_section.get('story', {})
                    ufi = fb_story.get('story_ufi_container', {})
                    ufi_story = ufi.get('story', {})
                    ctx = ufi_story.get('feedback_context', {})
                    target = ctx.get('feedback_target_with_context', {})

                    renderer = target.get('comet_ufi_summary_and_actions_renderer', {})
                    if renderer:
                        fb = renderer.get('feedback', {})

                        reactions = fb.get('reaction_count', {})
                        if isinstance(reactions, dict):
                            post['likes_count'] = reactions.get('count', 0)

                        shares = fb.get('share_count', {})
                        if isinstance(shares, dict):
                            post['shares_count'] = shares.get('count', 0)

                        c_renderer = fb.get('comments_count_summary_renderer', {})
                        if c_renderer:
                            c_fb = c_renderer.get('feedback', {})
                            c_inst = c_fb.get('comment_rendering_instance', {})
                            c_obj = c_inst.get('comments', {})
                            post['comments_count'] = c_obj.get('total_count', 0)

            return post if post.get('post_id') else None

        except Exception as e:
            print(f"Error extracting story post: {str(e)}")
            return None

    def _extract_post_from_node(self, node: Dict, sections: Dict) -> Optional[Dict]:
        try:
            post = {}

            post['post_id'] = node.get('id', '')
            post['post_url'] = node.get('url', '')
            post['timestamp'] = node.get('creation_time', '')

            msg_sec = sections.get('message', {})
            if msg_sec:
                story = msg_sec.get('story', {})
                msg = story.get('message', {})
                post['content'] = msg.get('text', '')

            feedback = node.get('feedback', {})
            if feedback:
                reactions = feedback.get('reaction_count', {})
                post['likes_count'] = reactions.get('count', 0)

                comments = feedback.get('total_comment_count', 0)
                post['comments_count'] = comments

                shares = feedback.get('share_count', {})
                post['shares_count'] = shares.get('count', 0)

            actors = node.get('actors', [])
            if actors:
                author = actors[0]
                post['author_name'] = author.get('name', '')
                post['author_id'] = author.get('id', '')

            return post if post.get('post_id') else None

        except Exception as e:
            return None
