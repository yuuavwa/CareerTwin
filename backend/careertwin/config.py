import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv('DATA_DIR', './data')).resolve())
    demo: bool = field(default_factory=lambda: os.getenv('DEMO_DATA', 'true').lower() == 'true')
    provider: str = field(default_factory=lambda: os.getenv('AI_PROVIDER', 'mock'))
    api_key: str = field(default_factory=lambda: os.getenv('DEEPSEEK_API_KEY', ''))
    base_url: str = field(default_factory=lambda: os.getenv('DEEPSEEK_BASE_URL', 'https://api.deepseek.com'))
    model: str = field(default_factory=lambda: os.getenv('DEEPSEEK_MODEL', ''))
    timeout: float = field(default_factory=lambda: float(os.getenv('MODEL_TIMEOUT', '30')))
    max_tools: int = field(default_factory=lambda: int(os.getenv('MAX_TOOL_CALLS', '6')))
    max_tokens: int = field(default_factory=lambda: int(os.getenv('MODEL_MAX_TOKENS', '1200')))
    json_max_tokens: int = field(default_factory=lambda: int(os.getenv('MODEL_JSON_MAX_TOKENS', '4096')))
    json_thinking: str = field(default_factory=lambda: os.getenv('DEEPSEEK_JSON_THINKING', 'disabled'))
    daily_calls: int = field(default_factory=lambda: int(os.getenv('DAILY_MODEL_CALLS', '100')))
    daily_tokens: int = field(default_factory=lambda: int(os.getenv('DAILY_TOKEN_BUDGET', '150000')))
    secure_cookie: bool = field(default_factory=lambda: os.getenv('COOKIE_SECURE', 'false').lower() == 'true')
    allowed_origin: str = field(default_factory=lambda: os.getenv('ALLOWED_ORIGIN', 'http://localhost:5173'))
    max_upload: int = 2 * 1024 * 1024
    max_files: int = 120
    max_repo_bytes: int = 8 * 1024 * 1024
    max_lines: int = 160

    def __post_init__(self):
        if self.provider not in ('mock', 'deepseek'):
            raise ValueError('AI_PROVIDER must be mock or deepseek')
        if self.provider == 'deepseek' and (not self.api_key or not self.model):
            raise ValueError('DeepSeek requires API key and an explicitly configured model')
        if not 100 <= self.json_max_tokens <= 8000 or self.json_thinking not in ('enabled','disabled'):
            raise ValueError('Invalid structured output limits')
        if not 1 <= self.max_tools <= 20 or self.daily_calls < 1 or self.daily_tokens < 1 or not 1 <= self.timeout <= 120 or not 100 <= self.max_tokens <= 8000:
            raise ValueError('Invalid model limits')
