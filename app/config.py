from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"        # text chat (smart)
    groq_fast_model: str = "openai/gpt-oss-20b"    # voice mode (fast)
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "sarthi"
    redis_url: str = "redis://localhost:6379/0"
    workspace_dir: str = "./workspace"
    tavily_api_key: str = ""  # optional: much faster web search (tavily.com, free tier)
    groq_vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"  # reads photos
    hf_token: str = ""  # optional: watermark-free images (huggingface.co/settings/tokens)
    sarthi_token: str = ""  # set SARTHI_TOKEN in .env to protect the API


settings = Settings()
