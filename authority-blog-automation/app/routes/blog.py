from fastapi import APIRouter, HTTPException, status, Depends
from app.schemas.request import BlogCreateRequest
from app.schemas.response import (
    BlogGenerateResponse,
    BlogCreateDraftResponse,
    BlogFullCreateResponse,
    DraftDetailsResponse,
    BlogArticle,
    SEOMetadata
)
from app.services.groq_service import GroqService
from app.services.seo_service import SEOService, generate_slug
from app.services.link_service import LinkService
from app.services.wix_service import WixService
from app.config import logger

router = APIRouter(prefix="/api/blog", tags=["Blog Automation"])

# Injecting services using dependencies or direct instances
groq_service = GroqService()
wix_service = WixService()

@router.post(
    "/generate",
    response_model=BlogGenerateResponse,
    summary="Generate an SEO blog article",
    description="Generates an SEO-optimized blog article structure using Groq's GPT-OSS 120B model. Validates SEO metrics and cleans links, but does NOT create a draft in Wix."
)
async def generate_blog(request: BlogCreateRequest):
    logger.info(f"Request started: /api/blog/generate for topic: '{request.topic}'")
    
    # 1. AI Generation
    logger.info("AI generation started...")
    internal_links_list = [{"title": link.title, "url": link.url} for link in request.internal_links]
    
    blog_data = groq_service.generate_blog_article(
        topic=request.topic,
        primary_keyword=request.primary_keyword,
        language=request.language,
        target_country=request.target_country,
        internal_links=internal_links_list
    )
    logger.info("AI generation completed.")

    # 2. Link Validation and Sanitization
    logger.info("Link validation started...")
    cleaned_blog_data = LinkService.validate_and_clean_links(blog_data, internal_links_list)

    # Ensure slug is generated/cleaned if not set or malformed
    raw_slug = cleaned_blog_data.get("slug") or request.primary_keyword or request.topic
    cleaned_blog_data["slug"] = generate_slug(raw_slug)

    # 3. SEO Validation
    logger.info("SEO validation started...")
    seo_res = SEOService.validate_seo(cleaned_blog_data)
    logger.info("SEO validation completed.")

    # Convert to Pydantic Response Model
    try:
        article = BlogArticle(**cleaned_blog_data)
    except Exception as e:
        logger.error(f"Generated blog output failed schema validation: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The AI model output could not be validated against the schema: {str(e)}"
        )

    return BlogGenerateResponse(
        success=True,
        blog=article,
        seo_validation=seo_res
    )


@router.post(
    "/create-draft",
    response_model=BlogCreateDraftResponse,
    summary="Create a draft from pre-generated article JSON",
    description="Accepts a pre-generated blog article JSON matching the BlogArticle schema, validates it, and creates a draft post in Wix Blog."
)
async def create_draft(article: BlogArticle):
    logger.info(f"Request started: /api/blog/create-draft for title: '{article.title}'")
    
    # Wix draft creation
    logger.info("Wix draft creation started...")
    draft_id = wix_service.create_draft(article.model_dump())
    logger.info(f"Wix draft creation completed with ID: {draft_id}")

    return BlogCreateDraftResponse(
        success=True,
        status="draft_created",
        draft_id=draft_id
    )


@router.post(
    "/create",
    response_model=BlogFullCreateResponse,
    summary="Full Automation: Generate, validate, and create Wix Draft",
    description="Runs the full automation workflow: validates input parameters, generates the article with Groq, performs SEO and link verification, converts HTML to Wix Ricos format, creates the Wix draft, verifies the draft creation, and returns status information. Never publishes."
)
async def create_blog_full_automation(request: BlogCreateRequest):
    logger.info(f"Request started: /api/blog/create for topic: '{request.topic}'")
    
    # 1. AI Generation
    logger.info("AI generation started...")
    internal_links_list = [{"title": link.title, "url": link.url} for link in request.internal_links]
    blog_data = groq_service.generate_blog_article(
        topic=request.topic,
        primary_keyword=request.primary_keyword,
        language=request.language,
        target_country=request.target_country,
        internal_links=internal_links_list
    )
    logger.info("AI generation completed.")

    # 2. Link Validation
    logger.info("Link validation started...")
    cleaned_blog_data = LinkService.validate_and_clean_links(blog_data, internal_links_list)

    # Normalize slug
    raw_slug = cleaned_blog_data.get("slug") or request.primary_keyword or request.topic
    cleaned_blog_data["slug"] = generate_slug(raw_slug)

    # 3. SEO Validation
    logger.info("SEO validation started...")
    seo_res = SEOService.validate_seo(cleaned_blog_data)
    logger.info(f"SEO validation completed. Score: {seo_res.get('score')}")

    # 4. Draft creation in Wix
    logger.info("Wix draft creation started...")
    cleaned_blog_data["topic"] = request.topic
    draft_id = wix_service.create_draft(cleaned_blog_data)
    logger.info(f"Wix draft creation completed. ID: {draft_id}")

    # 5. Verify Draft (retrieving details from Wix to confirm success)
    logger.info("Wix draft verification started...")
    verified_draft = wix_service.get_draft(draft_id)
    logger.info(f"Wix draft verification completed successfully.")

    # Construct and return response metadata
    seo_metadata = SEOMetadata(
        seo_title=cleaned_blog_data.get("seo_title", ""),
        meta_description=cleaned_blog_data.get("meta_description", ""),
        primary_keyword=cleaned_blog_data.get("primary_keyword", "")
    )

    return BlogFullCreateResponse(
        success=True,
        status="draft_created",
        draft_id=draft_id,
        title=cleaned_blog_data.get("title", ""),
        slug=cleaned_blog_data.get("slug", ""),
        seo=seo_metadata
    )


@router.get(
    "/draft/{draft_id}",
    response_model=DraftDetailsResponse,
    summary="Get and verify draft details from Wix",
    description="Queries the Wix REST API using the Draft Posts Query endpoint to fetch and verify the status of a specific draft post ID."
)
async def get_draft_details(draft_id: str):
    logger.info(f"Request started: /api/blog/draft/{draft_id}")
    
    draft = wix_service.get_draft(draft_id)
    
    # Map Wix response format to our response schema
    # Wix draft posts structure returned from query includes properties like title, id, lastUpdatedDate, etc.
    return DraftDetailsResponse(
        success=True,
        draft_id=draft.get("id"),
        title=draft.get("title", ""),
        slug=draft.get("seoSlug", ""),
        status="draft_found",
        created_date=draft.get("createdDate"),
        updated_date=draft.get("lastUpdatedDate"),
        content=draft.get("richContent")
    )
