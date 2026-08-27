import uuid
import requests
from typing import Dict, Any, Optional
from app.config import logger, WIX_TOKEN, WIX_SITE_ID, WIX_API_BASE
from fastapi import HTTPException, status
from html.parser import HTMLParser

class HTMLToRicosParser(HTMLParser):
    """
    Parses a subset of clean HTML and converts it to Wix Ricos JSON format.
    Ricos JSON consists of an array of nodes (paragraphs, headings, lists, tables, etc.)
    with formatting applied as decorations.
    """
    def __init__(self, wix_service=None):
        super().__init__()
        self.wix_service = wix_service
        self.root_nodes = []
        self.block_stack = []  # Stack of open block nodes (dicts)
        self.formatting_stack = []  # Stack of inline decorations: e.g. {"type": "BOLD"}, {"type": "ITALIC"}

    def _generate_id(self) -> str:
        return f"n-{uuid.uuid4().hex[:8]}"

    def _get_active_block(self) -> Optional[dict]:
        if self.block_stack:
            return self.block_stack[-1]
        return None

    def _append_to_active_or_root(self, node: dict):
        active = self._get_active_block()
        if active:
            active["nodes"].append(node)
        else:
            self.root_nodes.append(node)

    def _close_inline_blocks(self):
        """Closes any open PARAGRAPH or HEADING blocks to prevent invalid nesting in Ricos."""
        while self.block_stack and self.block_stack[-1]["type"] in ("PARAGRAPH", "HEADING"):
            closed = self.block_stack.pop()
            self._append_to_active_or_root(closed)

    def handle_starttag(self, tag: str, attrs: list):
        tag = tag.lower()
        attr_dict = dict(attrs)

        if tag == "p":
            self._close_inline_blocks()
            p_node = {
                "type": "PARAGRAPH",
                "id": self._generate_id(),
                "nodes": [],
                "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}
            }
            self.block_stack.append(p_node)

        elif tag in ("h2", "h3"):
            self._close_inline_blocks()
            level = 2 if tag == "h2" else 3
            h_node = {
                "type": "HEADING",
                "id": self._generate_id(),
                "nodes": [],
                "headingData": {"level": level, "textStyle": {"textAlignment": "AUTO"}}
            }
            self.block_stack.append(h_node)

        elif tag == "blockquote":
            self._close_inline_blocks()
            bq_node = {
                "type": "BLOCKQUOTE",
                "id": self._generate_id(),
                "nodes": []
            }
            p_node = {
                "type": "PARAGRAPH",
                "id": self._generate_id(),
                "nodes": [],
                "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}
            }
            bq_node["nodes"].append(p_node)
            self.block_stack.append(bq_node)
            self.block_stack.append(p_node)

        elif tag in ("ul", "ol"):
            self._close_inline_blocks()
            list_type = "BULLETED_LIST" if tag == "ul" else "ORDERED_LIST"
            list_node = {
                "type": list_type,
                "id": self._generate_id(),
                "nodes": []
            }
            self.block_stack.append(list_node)

        elif tag == "li":
            self._close_inline_blocks()
            # If we are already inside a list item, close it first
            if self.block_stack and self.block_stack[-1]["type"] == "LIST_ITEM":
                closed_li = self.block_stack.pop()
                self._append_to_active_or_root(closed_li)

            li_node = {
                "type": "LIST_ITEM",
                "id": self._generate_id(),
                "nodes": []
            }
            p_node = {
                "type": "PARAGRAPH",
                "id": self._generate_id(),
                "nodes": [],
                "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}
            }
            li_node["nodes"].append(p_node)
            self.block_stack.append(li_node)
            self.block_stack.append(p_node)

        elif tag == "table":
            self._close_inline_blocks()
            tbl_node = {
                "type": "TABLE",
                "id": self._generate_id(),
                "nodes": []
            }
            self.block_stack.append(tbl_node)

        elif tag == "tr":
            self._close_inline_blocks()
            # If we are already inside a row, close it first
            if self.block_stack and self.block_stack[-1]["type"] == "TABLE_ROW":
                closed_tr = self.block_stack.pop()
                self._append_to_active_or_root(closed_tr)

            tr_node = {
                "type": "TABLE_ROW",
                "id": self._generate_id(),
                "nodes": []
            }
            self.block_stack.append(tr_node)

        elif tag in ("td", "th"):
            self._close_inline_blocks()
            # If we are already inside a cell, close it first
            if self.block_stack and self.block_stack[-1]["type"] == "TABLE_CELL":
                closed_cell = self.block_stack.pop()
                self._append_to_active_or_root(closed_cell)

            cell_node = {
                "type": "TABLE_CELL",
                "id": self._generate_id(),
                "nodes": []
            }
            p_node = {
                "type": "PARAGRAPH",
                "id": self._generate_id(),
                "nodes": [],
                "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}
            }
            cell_node["nodes"].append(p_node)
            self.block_stack.append(cell_node)
            self.block_stack.append(p_node)

        # Inline elements (apply as decorations to subsequent text nodes)
        elif tag in ("strong", "b"):
            self.formatting_stack.append({"type": "BOLD"})
        elif tag in ("em", "i"):
            self.formatting_stack.append({"type": "ITALIC"})
        elif tag == "a":
            href = attr_dict.get("href", "")
            self.formatting_stack.append({
                "type": "LINK",
                "linkData": {
                    "link": {
                        "url": href,
                        "target": "BLANK"
                    }
                }
            })
        elif tag == "img":
            self._close_inline_blocks()
            src = attr_dict.get("src", "")
            if src and self.wix_service:
                wix_media_id = self.wix_service.import_media_file(src)
                if wix_media_id:
                    img_node = {
                        "type": "IMAGE",
                        "id": self._generate_id(),
                        "nodes": [],
                        "imageData": {
                            "image": {
                                "id": wix_media_id
                            }
                        }
                    }
                    self._append_to_active_or_root(img_node)

    def handle_endtag(self, tag: str):
        tag = tag.lower()

        if tag in ("p", "h2", "h3"):
            if self.block_stack:
                closed_node = self.block_stack.pop()
                self._append_to_active_or_root(closed_node)

        elif tag == "blockquote":
            if len(self.block_stack) >= 2:
                p_node = self.block_stack.pop()
                bq_node = self.block_stack.pop()
                self._append_to_active_or_root(bq_node)

        elif tag in ("ul", "ol"):
            if self.block_stack:
                closed_node = self.block_stack.pop()
                self._append_to_active_or_root(closed_node)

        elif tag == "li":
            if len(self.block_stack) >= 2:
                p_node = self.block_stack.pop()
                li_node = self.block_stack.pop()
                self._append_to_active_or_root(li_node)

        elif tag == "table":
            if self.block_stack:
                closed_node = self.block_stack.pop()
                self._append_to_active_or_root(closed_node)

        elif tag == "tr":
            if self.block_stack:
                closed_node = self.block_stack.pop()
                self._append_to_active_or_root(closed_node)

        elif tag in ("td", "th"):
            if len(self.block_stack) >= 2:
                p_node = self.block_stack.pop()
                cell_node = self.block_stack.pop()
                self._append_to_active_or_root(cell_node)

        elif tag in ("strong", "b"):
            self._pop_format("BOLD")
        elif tag in ("em", "i"):
            self._pop_format("ITALIC")
        elif tag == "a":
            self._pop_format("LINK")

    def _pop_format(self, dec_type: str):
        for i in range(len(self.formatting_stack) - 1, -1, -1):
            if self.formatting_stack[i]["type"] == dec_type:
                self.formatting_stack.pop(i)
                break

    def handle_data(self, data: str):
        if not data.strip():
            return

        decorations = list(self.formatting_stack)
        text_node = {
            "type": "TEXT",
            "id": self._generate_id(),
            "nodes": [],
            "textData": {
                "text": data,
                "decorations": decorations
            }
        }

        active = self._get_active_block()
        if active and active["type"] in ("PARAGRAPH", "HEADING"):
            active["nodes"].append(text_node)
        else:
            p_node = {
                "type": "PARAGRAPH",
                "id": self._generate_id(),
                "nodes": [text_node],
                "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}
            }
            self.root_nodes.append(p_node)


def convert_html_to_wix_content(html: str, wix_service=None) -> dict:
    """Helper function to isolate the HTML to Wix Ricos JSON schema conversion."""
    parser = HTMLToRicosParser(wix_service)
    parser.feed(html)
    
    spaced_nodes = []
    import uuid
    
    for i, node in enumerate(parser.root_nodes):
        spaced_nodes.append(node)
        
        # Insert an empty paragraph spacer AFTER this node if it's not the last node
        # and it's not a heading node (to keep headings close to their content)
        if i < len(parser.root_nodes) - 1:
            current_type = node.get("type")
            if current_type != "HEADING":
                spacer = {
                    "type": "PARAGRAPH",
                    "id": f"space-{uuid.uuid4().hex[:8]}",
                    "nodes": [],
                    "style": {},
                    "paragraphData": {
                        "textStyle": {
                            "textAlignment": "AUTO"
                        }
                    }
                }
                spaced_nodes.append(spacer)

    return {
        "nodes": spaced_nodes,
        "metadata": {
            "version": 1
        },
        "documentStyle": {}
    }


class WixService:
    def __init__(self):
        self.token = WIX_TOKEN
        self.site_id = WIX_SITE_ID
        self.base_url = WIX_API_BASE.rstrip("/")

    def _get_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.token}",
            "wix-site-id": self.site_id,
            "Content-Type": "application/json"
        }

    def _check_credentials(self):
        if not self.token or not self.site_id:
            logger.error("Wix credentials missing: WIX_TOKEN or WIX_SITE_ID is not configured.")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Wix API token and Site ID must be configured in environment variables."
            )

    def _get_member_id(self) -> str:
        """
        Retrieves a valid memberId (Post Author) to set in the draft post:
        1. Checks for a custom WIX_MEMBER_ID environment variable.
        2. Fallbacks to fetching the most recent published blog post and using its memberId.
        3. Fallbacks to querying the site members API.
        4. Fallbacks to a default placeholder UUID if all else fails.
        """
        import os
        env_member_id = os.getenv("WIX_MEMBER_ID", "").strip()
        if env_member_id:
            return env_member_id

        # Strategy 2: Get most recent published post author
        try:
            logger.info("Attempting to get memberId from existing blog posts...")
            url = f"{self.base_url}/blog/v3/posts"
            # Limit 1
            params = {"paging": {"limit": 1}}
            response = requests.get(url, headers=self._get_headers(), json=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                posts = data.get("posts", [])
                if posts:
                    author_id = posts[0].get("memberId")
                    if author_id:
                        logger.info(f"Automatically retrieved author memberId from recent post: {author_id}")
                        return author_id
        except Exception as e:
            logger.warning(f"Failed to retrieve memberId from recent posts: {e}")

        # Strategy 3: Query site members
        try:
            logger.info("Attempting to get memberId from site members list...")
            url = f"{self.base_url}/members/v1/members/query"
            payload = {"query": {"paging": {"limit": 1}}}
            response = requests.post(url, headers=self._get_headers(), json=payload, timeout=10)
            if response.status_code == 200:
                data = response.json()
                members = data.get("members", [])
                if members:
                    member_id = members[0].get("id")
                    if member_id:
                        logger.info(f"Automatically retrieved memberId from site member query: {member_id}")
                        return member_id
        except Exception as e:
            logger.warning(f"Failed to retrieve memberId from site members: {e}")

        # Strategy 4: Fallback
        fallback_guid = "00000000-0000-0000-0000-000000000000"
        logger.warning(f"Could not resolve memberId. Using fallback GUID: {fallback_guid}")
        return fallback_guid

    def import_media_file(self, file_url: str) -> Optional[str]:
        """
        Imports an external file (e.g. from Unsplash) to the Wix Media Manager.
        Returns the Wix Media File ID if successful, otherwise None.
        """
        self._check_credentials()
        url = f"{self.base_url}/site-media/v1/files/import"
        payload = {
            "url": file_url,
            "displayName": f"Blog Image {uuid.uuid4().hex[:6]}"
        }
        
        try:
            logger.info(f"Importing image to Wix Media Manager: {file_url}")
            response = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            if response.status_code == 200:
                res_data = response.json()
                file_obj = res_data.get("file", {})
                file_id = file_obj.get("id") or res_data.get("id")
                if file_id:
                    logger.info(f"Successfully imported image. Wix Media ID: {file_id}")
                    return file_id
            logger.warning(f"Failed to import image to Wix Media. Status: {response.status_code}, Response: {response.text}")
            return None
        except Exception as e:
            logger.error(f"Error importing media file to Wix: {e}")
            return None

    def create_draft(self, blog: dict) -> str:
        """
        Creates a draft post in Wix Blog.
        Never publishes.
        """
        self._check_credentials()
        logger.info(f"Creating Wix Blog Draft for article: '{blog.get('title')}'")

        member_id = self._get_member_id()
        wix_rich_content = convert_html_to_wix_content(blog.get("content_html", ""), wix_service=self)

        # Extract the first image node in the rich content to set as the post cover image
        cover_image_id = None
        for node in wix_rich_content.get("nodes", []):
            if node.get("type") == "IMAGE":
                cover_image_id = node.get("imageData", {}).get("image", {}).get("id")
                if cover_image_id:
                    logger.info(f"Setting cover image for draft using media ID: {cover_image_id}")
                    break

        # Build payload according to Wix DraftPost API requirements
        title = blog.get("title", "").strip()
        if not title:
            title = blog.get("topic", "").strip() or "Untitled Blog Post"
            logger.warning(f"Draft title was empty. Falling back to: '{title}'")

        payload = {
            "draftPost": {
                "title": title[:200],  # Max 200 chars
                "memberId": member_id,
                "richContent": wix_rich_content,
                "excerpt": blog.get("excerpt", "")[:500],
                "seoSlug": blog.get("slug", "")[:100],
                "seoData": {
                    "tags": [
                        {
                            "type": "title",
                            "nodes": [
                                {
                                    "type": "text",
                                    "value": blog.get("seo_title", "")
                                }
                            ]
                        },
                        {
                            "type": "meta",
                            "props": {
                                "name": "description",
                                "content": blog.get("meta_description", "")
                            }
                        }
                    ]
                }
            },
            "publish": False  # Crucial: Never publish automatically
        }

        if cover_image_id:
            payload["draftPost"]["media"] = {
                "wixMedia": {
                    "image": {
                        "id": cover_image_id
                    }
                },
                "displayed": True,
                "custom": True
            }

        # Categories
        if blog.get("categories"):
            # Wix expects categoryIds list. Since we only have category names, we can log a warning
            # or try to map them. In Wix REST API, categoryIds are existing GUIDs.
            logger.info("Wix requires pre-existing Category IDs. Skipping category string mapping.")

        url = f"{self.base_url}/blog/v3/draft-posts"
        
        try:
            response = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            
            # Error handling
            if response.status_code in (401, 403):
                logger.error(f"Wix Authentication/Permission Error ({response.status_code}): {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail="Wix authentication failure. Please verify your WIX_TOKEN and WIX_SITE_ID."
                )
            elif response.status_code == 429:
                logger.error("Wix rate limit exceeded.")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Wix API rate limit exceeded."
                )
            elif response.status_code >= 400:
                logger.error(f"Wix API error ({response.status_code}): {response.text}")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Wix API failure: {response.json().get('message', response.text)}"
                )

            res_data = response.json()
            draft_id = res_data.get("draftPost", {}).get("id")
            if not draft_id:
                logger.error(f"Unexpected Wix response structure: {res_data}")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Wix API did not return a valid draft post ID."
                )

            logger.info(f"Successfully created Wix draft post with ID: {draft_id}")
            return draft_id

        except requests.Timeout:
            logger.error("Wix API request timed out.")
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Request to Wix API timed out."
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Unexpected error calling Wix API: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Internal error connecting to Wix: {str(e)}"
            )

    def get_draft(self, draft_id: str) -> dict:
        """
        Retrieves a Wix Draft Post by ID using the query endpoint.
        """
        self._check_credentials()
        logger.info(f"Querying Wix Blog Draft for ID: '{draft_id}'")

        url = f"{self.base_url}/blog/v3/draft-posts/query"
        payload = {
            "query": {
                "filter": {
                    "id": draft_id
                }
            }
        }

        try:
            response = requests.post(url, headers=self._get_headers(), json=payload, timeout=10)

            if response.status_code in (401, 403):
                logger.error(f"Wix Authentication Error ({response.status_code}) on query: {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail="Wix authentication failure. Please check your credentials."
                )
            elif response.status_code >= 400:
                logger.error(f"Wix query error ({response.status_code}): {response.text}")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Wix query draft posts failed."
                )

            res_data = response.json()
            drafts = res_data.get("draftPosts", [])
            if not drafts:
                logger.warning(f"No Wix draft post found with ID: {draft_id}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"No draft post found in Wix with ID {draft_id}"
                )

            draft_post = drafts[0]
            logger.info(f"Successfully retrieved Wix draft post: {draft_id}")
            return draft_post

        except requests.Timeout:
            logger.error("Wix API query timed out.")
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Request to Wix API query timed out."
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Unexpected error querying Wix API: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Internal server error querying Wix: {str(e)}"
            )
