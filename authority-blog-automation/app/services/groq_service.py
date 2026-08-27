import json
from pathlib import Path
from groq import Groq
from app.config import logger, GROQ_API_KEY
from fastapi import HTTPException, status

class GroqService:
    def __init__(self):
        if not GROQ_API_KEY:
            self.client = None
            logger.warning("GroqService initialized without GROQ_API_KEY.")
        else:
            self.client = Groq(api_key=GROQ_API_KEY)

    def generate_blog_article(
        self,
        topic: str,
        primary_keyword: str | None,
        language: str,
        target_country: str,
        internal_links: list
    ) -> dict:
        if not self.client:
            logger.error("Groq client not initialized due to missing API Key.")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Groq API key is not configured. Please add GROQ_API_KEY to your .env file."
            )

        # Load system prompt
        prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "blog_writer.txt"
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                system_prompt = f.read()
        except Exception as e:
            logger.error(f"Failed to read blog writer prompt template: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to load the article generation template."
            )

        # Prepare user prompt
        user_prompt_data = {
            "topic": topic,
            "primary_keyword": primary_keyword or "Detect and target the best keyword automatically",
            "language": language,
            "target_country": target_country,
            "available_internal_links": internal_links
        }
        
        # Explicit schema guide to ensure the AI output conforms to required keys
        schema_guide = {
            "title": "A compelling H1 article title string",
            "seo_title": "An SEO-optimized title tag string",
            "meta_description": "An SEO-optimized meta description string",
            "slug": "url-safe-slug-string",
            "excerpt": "A short engaging summary string",
            "primary_keyword": "The primary keyword targeted",
            "secondary_keywords": ["secondary keyword 1", "secondary keyword 2"],
            "content_html": "Full article body in clean HTML format containing only allowed tags (p, h2, h3, ul, ol, li, strong, em, blockquote, table, thead, tbody, tr, th, td, a, img)",
            "tags": ["tag1", "tag2"],
            "categories": ["category1"],
            "faq": [{"question": "FAQ Question?", "answer": "FAQ Answer"}],
            "internal_links": [{"anchor_text": "text", "url": "url", "reason": "reason", "suggested_location": "location"}],
            "external_links": [{"anchor_text": "text", "url": "url", "source_name": "source", "reason": "reason", "suggested_location": "location"}],
            "schema_type": "Article"
        }

        user_prompt = (
            f"Please write a comprehensive, high-quality, and SEO-optimized blog article based on the following input parameters:\n"
            f"{json.dumps(user_prompt_data, indent=2)}\n\n"
            f"You MUST format the output as a single, valid JSON object matching the following structure precisely (do not change the keys):\n"
            f"{json.dumps(schema_guide, indent=2)}\n\n"
            f"Ensure all fields are populated correctly. The 'title' field must contain the H1 title of the article and must NOT be empty."
        )

        logger.info(f"Sending generation request to Groq for topic: '{topic}' using model openai/gpt-oss-120b")
        
        try:
            response = self.client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
                reasoning_effort="medium",
                max_completion_tokens=4000,
            )
            
            raw_content = response.choices[0].message.content
            if not raw_content:
                logger.error("Groq completed with empty content.")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="The model returned an empty completion response."
                )

            logger.info("Received response from Groq. Parsing JSON...")
            blog_data = json.loads(raw_content)
            return blog_data

        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode JSON from Groq response: {e}")
            logger.debug(f"Raw response content: {raw_content if 'raw_content' in locals() else 'None'}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The AI model did not return a valid JSON structure. Please try again."
            )
        except Exception as e:
            logger.error(f"Error during Groq completion: {e}")
            err_msg = str(e).lower()
            if "api key" in err_msg or "unauthorized" in err_msg or "auth" in err_msg:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Groq authentication failed. Please verify your GROQ_API_KEY environment variable."
                )
            elif "rate limit" in err_msg or "429" in err_msg:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Groq API rate limit exceeded. Please wait a moment and try again."
                )
            elif "timeout" in err_msg:
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="Groq API request timed out."
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Groq API communication failure: {str(e)}"
                )
