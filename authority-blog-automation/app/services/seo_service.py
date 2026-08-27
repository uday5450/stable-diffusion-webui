import re
from typing import Dict, Any, List
from app.config import logger

def generate_slug(text: str) -> str:
    """
    Converts input text to a URL-safe slug:
    - Lowercase
    - Hyphen separated
    - Remove unnecessary punctuation
    - No spaces
    - No duplicate hyphens
    """
    if not text:
        return ""
    text = text.lower()
    # Replace non-word characters (except spaces, hyphens) with empty string
    text = re.sub(r"[^\w\s-]", "", text)
    # Replace spaces and underscores with hyphens
    text = re.sub(r"[\s_]+", "-", text)
    # Remove duplicate hyphens
    text = re.sub(r"-+", "-", text)
    # Strip leading/trailing hyphens
    return text.strip("-")

class SEOService:
    @staticmethod
    def validate_seo(blog_data: dict) -> dict:
        """
        Validates the generated blog post for SEO and content quality.
        Returns a dictionary with:
        - passed: bool
        - score: int (0-100)
        - issues: List[str]
        - warnings: List[str]
        """
        score = 100
        issues = []
        warnings = []

        title = blog_data.get("title", "").strip()
        seo_title = blog_data.get("seo_title", "").strip()
        meta_description = blog_data.get("meta_description", "").strip()
        slug = blog_data.get("slug", "").strip()
        primary_keyword = blog_data.get("primary_keyword", "").strip()
        content_html = blog_data.get("content_html", "").strip()

        # 1. Check Title
        if not title:
            issues.append("Article title is missing.")
            score -= 30
        
        # 2. Check SEO Title
        if not seo_title:
            issues.append("SEO Title is missing.")
            score -= 15
        else:
            if len(seo_title) < 30 or len(seo_title) > 70:
                warnings.append(f"SEO Title length ({len(seo_title)}) should be between 30 and 70 characters.")
                score -= 3

        # 3. Check Meta Description
        if not meta_description:
            issues.append("Meta Description is missing.")
            score -= 15
        else:
            if len(meta_description) < 110 or len(meta_description) > 165:
                warnings.append(f"Meta Description length ({len(meta_description)}) should be between 110 and 165 characters.")
                score -= 3

        # 4. Check Slug
        if not slug:
            issues.append("URL slug is missing.")
            score -= 10
        else:
            expected_slug = generate_slug(slug)
            if slug != expected_slug:
                warnings.append(f"Slug '{slug}' is not fully optimized. Suggestion: '{expected_slug}'")
                score -= 2
            # Check for URL safety
            if not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", slug):
                issues.append("Slug contains invalid characters. Only lowercase letters, numbers, and hyphens are allowed.")
                score -= 8

        # 5. Check Content & Word Count
        if not content_html:
            issues.append("Article content body is empty.")
            score -= 40
        else:
            # Strip HTML tags to count words
            plain_text = re.sub(r"<[^>]*>", " ", content_html)
            words = [w for w in plain_text.split() if w.strip()]
            word_count = len(words)

            if word_count < 100:
                issues.append(f"Article is extremely short ({word_count} words). Minimum word count is 100 words.")
                score -= 30
            elif word_count < 500:
                warnings.append(f"Article is thin content ({word_count} words). Recommended word count is at least 500 words.")
                score -= 10

            # 6. Check H2 elements
            h2_tags = re.findall(r"<h2[^>]*>", content_html, re.IGNORECASE)
            if not h2_tags:
                warnings.append("Article does not contain any H2 subheadings. Use H2 for logical readability.")
                score -= 10

            # 7. Check Primary Keyword usage
            if primary_keyword:
                kw_lower = primary_keyword.lower()
                title_lower = title.lower()
                text_lower = plain_text.lower()

                # Check in title
                if kw_lower not in title_lower:
                    warnings.append(f"Primary keyword '{primary_keyword}' was not found in the article title.")
                    score -= 5

                # Check in content
                occurrences = text_lower.count(kw_lower)
                if occurrences == 0:
                    warnings.append(f"Primary keyword '{primary_keyword}' was not found in the body content.")
                    score -= 10
                else:
                    # Density
                    density = (occurrences / word_count) * 100
                    if density > 4.5:
                        warnings.append(f"Keyword stuffing warning: Density of '{primary_keyword}' is high ({density:.2f}%).")
                        score -= 5
            else:
                issues.append("Primary keyword is missing from metadata.")
                score -= 10

        # Adjust score bounds
        score = max(0, min(100, score))
        passed = len(issues) == 0

        logger.info(f"SEO Validation complete. Score: {score}/100. Passed: {passed}")

        return {
            "passed": passed,
            "score": score,
            "issues": issues,
            "warnings": warnings
        }
