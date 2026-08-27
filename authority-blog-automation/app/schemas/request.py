from pydantic import BaseModel, Field, field_validator
from typing import List, Optional

class InternalLinkInput(BaseModel):
    title: str = Field(..., min_length=1, description="The title of the internal page to link to")
    url: str = Field(..., min_length=1, description="The URL of the internal page")

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not (v.startswith("http://") or v.startswith("https://") or v.startswith("/")):
            raise ValueError("URL must start with http://, https://, or /")
        return v

class BlogCreateRequest(BaseModel):
    topic: str = Field(..., min_length=5, max_length=300, description="The main topic of the blog post")
    primary_keyword: Optional[str] = Field(None, description="Target primary keyword for SEO")
    language: str = Field("English", description="Target language for the content")
    target_country: str = Field("US", description="Target country code (e.g., US, GB)")
    internal_links: List[InternalLinkInput] = Field(default_factory=list, description="Available internal links to use in the article")

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Topic cannot be empty or only whitespace")
        return v

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        supported = ["English", "Spanish", "French", "German", "Italian", "Portuguese", "Dutch", "Russian", "Chinese", "Japanese"]
        v_title = v.strip().title()
        if v_title not in supported and v.strip() not in supported:
            # Let's be semi-flexible but warn/validate. Let's allow it but check if it's not empty
            if not v.strip():
                raise ValueError("Language cannot be empty")
        return v
