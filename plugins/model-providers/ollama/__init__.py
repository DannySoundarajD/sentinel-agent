from __future__ import annotations
from typing import Any
from providers import register_provider
from providers.base import ProviderProfile

class OllamaProfile(ProviderProfile):
    display_name = 'Ollama (Local)'
    description = 'Ollama local models running on http://localhost:11434/v1'

ollama = OllamaProfile(
    name='ollama',
    aliases=('ollama-local', 'local-ollama'),
    default_aux_model='llama3.2',
    env_vars=('OLLAMA_BASE_URL',),
    base_url='http://localhost:11434/v1',
)

register_provider(ollama)
