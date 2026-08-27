from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class FAQItem(BaseModel):
    question: str = Field(..., description="The frequently asked question")
    answer: str = Field(..., description="The answer to the question")

class GeneratedInternalLink(BaseModel):
    anchor_text: str = Field(..., description="The anchor text to use for the link")
    url: str = Field(..., description="The URL of the link")
    reason: str = Field(..., description="The reason for using this link")
    suggested_location: str = Field(..., description="Contextual description of where to place the link")

class GeneratedExternalLink(BaseModel):
    anchor_text: str = Field(..., description="The anchor text to use for the link")
    url: str = Field(..., description="The URL of the external site")
    source_name: str = Field(..., description="Name of the authoritative source")
    reason: str = Field(..., description="The reason for referencing this source")
    suggested_location: str = Field(..., description="Contextual description of where to place the link")

class BlogArticle(BaseModel):
    title: str = Field(..., description="The main H1 title of the blog post")
    seo_title: str = Field(..., description="SEO optimized title tag")
    meta_description: str = Field(..., description="SEO meta description")
    slug: str = Field(..., description="URL-safe slug")
    excerpt: str = Field(..., description="A short excerpt summarizing the article")
    primary_keyword: str = Field(..., description="Primary SEO keyword used")
    secondary_keywords: List[str] = Field(default_factory=list, description="Secondary/long-tail keywords")
    content_html: str = Field(..., description="The HTML content of the article body")
    tags: List[str] = Field(default_factory=list, description="Tags associated with the post")
    categories: List[str] = Field(default_factory=list, description="Categories associated with the post")
    faq: List[FAQItem] = Field(default_factory=list, description="FAQs related to the topic")
    internal_links: List[GeneratedInternalLink] = Field(default_factory=list, description="Validated internal links injected")
    external_links: List[GeneratedExternalLink] = Field(default_factory=list, description="Validated external links referenced")
    schema_type: str = Field("Article", description="Schema markup type (e.g. Article, MedicalWebPage)")

class SEOValidationResult(BaseModel):
    passed: bool = Field(..., description="Whether the article passed basic SEO standards")
    score: int = Field(..., description="Internal content-quality/SEO score out of 100")
    issues: List[str] = Field(default_factory=list, description="List of blocking SEO issues")
    warnings: List[str] = Field(default_factory=list, description="List of non-blocking warnings")

class BlogGenerateResponse(BaseModel):
    success: bool = Field(True)
    blog: BlogArticle
    seo_validation: SEOValidationResult

class BlogCreateDraftResponse(BaseModel):
    success: bool = Field(True)
    status: str = Field("draft_created")
    draft_id: str

class SEOMetadata(BaseModel):
    seo_title: str
    meta_description: str
    primary_keyword: str

class BlogFullCreateResponse(BaseModel):
    success: bool = Field(True)
    status: str = Field("draft_created")
    draft_id: str
    title: str
    slug: str
    seo: SEOMetadata

class DraftDetailsResponse(BaseModel):
    success: bool = Field(True)
    draft_id: str
    title: str
    slug: str
    status: str
    created_date: Optional[str] = None
    updated_date: Optional[str] = None
    content: Optional[Dict[str, Any]] = None
