import re
from urllib.parse import urlparse
from app.config import logger

class LinkService:
    @staticmethod
    def validate_and_clean_links(
        blog_data: dict,
        allowed_internal_links: list[dict]
    ) -> dict:
        """
        Validates internal and external links in the generated blog content:
        - Removes invented internal links.
        - Validates external link URL syntax and filters out malformed URLs.
        - Updates both the structured lists and HTML content links.
        """
        # Create a set of allowed internal URLs for fast lookup (case-insensitive)
        allowed_urls = {item.get("url", "").strip().lower() for item in allowed_internal_links if item.get("url")}
        logger.info(f"Allowed internal URLs for validation: {list(allowed_urls)}")

        # 1. Process Internal Links array in the JSON response
        original_internal_links = blog_data.get("internal_links", [])
        validated_internal_links = []
        for link in original_internal_links:
            url = link.get("url", "").strip()
            if url.lower() in allowed_urls:
                validated_internal_links.append(link)
            else:
                logger.warning(f"Removing invented/unapproved internal link from JSON: {url}")

        blog_data["internal_links"] = validated_internal_links

        # 2. Process External Links array in the JSON response
        original_external_links = blog_data.get("external_links", [])
        validated_external_links = []
        for link in original_external_links:
            url = link.get("url", "").strip()
            if LinkService.is_valid_external_url(url):
                validated_external_links.append(link)
            else:
                logger.warning(f"Removing malformed/invalid external link from JSON: {url}")

        blog_data["external_links"] = validated_external_links

        # 3. Clean up the HTML content if any forbidden links are present inside <a> tags
        content_html = blog_data.get("content_html", "")
        if content_html:
            blog_data["content_html"] = LinkService.clean_html_links(content_html, allowed_urls)

        return blog_data

    @staticmethod
    def is_valid_external_url(url: str) -> bool:
        if not url:
            return False
        try:
            parsed = urlparse(url)
            # Must have scheme and netloc (e.g. domain)
            if not parsed.scheme or not parsed.netloc:
                return False
            if parsed.scheme not in ("http", "https"):
                return False
            # Check domain formatting (e.g., must contain a dot and have a valid TLD)
            if "." not in parsed.netloc or len(parsed.netloc.split(".")[-1]) < 2:
                return False
            return True
        except Exception:
            return False

    @staticmethod
    def clean_html_links(html: str, allowed_internal_urls: set[str]) -> str:
        """
        Scans HTML for <a> tags and filters them:
        - If it's an internal link, check if it's in the allowed set. If not, strip the link but keep the text.
        - If it's an external link, validate the syntax. If invalid, strip the link.
        """
        # Regex to match anchor tags
        pattern = re.compile(r'<a\s+[^>]*href=["\']([^"\']*)["\'][^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)

        def replace_link(match):
            href = match.group(1).strip()
            text = match.group(2)
            
            parsed = urlparse(href)
            
            # Determine if it's an internal link
            # Relatives like "/ivermectin-safety" or exact matches on domain (if Wix is used, or matches allowed list)
            is_relative = href.startswith("/") or not parsed.netloc
            is_in_allowed = href.lower() in allowed_internal_urls
            
            if is_relative or is_in_allowed:
                if is_in_allowed:
                    return match.group(0) # Keep approved internal link
                else:
                    logger.warning(f"Stripping unapproved/invented internal link in HTML: {href}")
                    return text # Keep text but strip the <a> tag
            else:
                # External link validation
                if LinkService.is_valid_external_url(href):
                    return match.group(0) # Keep valid external link
                else:
                    logger.warning(f"Stripping invalid/malformed external link in HTML: {href}")
                    return text # Keep text but strip <a> tag

        return pattern.sub(replace_link, html)
