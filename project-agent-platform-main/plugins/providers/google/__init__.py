from plugins.providers.registry import ProviderRegistry
from plugins.providers.google.lifecycle import GoogleProvider

# Register early so ProviderRegistry is populated even before providers plugin init
ProviderRegistry.register(GoogleProvider())
