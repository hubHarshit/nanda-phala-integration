import os
from .base import Provider

# NOTE: Your file is nanda_adapter/core/Nanda.py with class NANDA
# Python imports are case-sensitive; this is the correct path:
from nanda_adapter.core.Nanda import NANDA


class LocalProvider(Provider):
    def __init__(self):
        self._nanda = None

    def start(self, **kwargs) -> None:
        """
        Wraps NANDA.start_server_api(...) exactly as your Nanda.py expects.
        """
        improvement   = kwargs["improvement"]  # required (callable)
        anthropic_key = kwargs.get("anthropic_key") or os.getenv("ANTHROPIC_API_KEY")
        domain        = kwargs.get("domain")        or os.getenv("DOMAIN_NAME")

        # Optional knobs (align with Nanda.start_server_api signature & envs)
        agent_id   = kwargs.get("agent_id")
        port       = kwargs.get("port", 6000)
        api_port   = kwargs.get("api_port", 6001)
        registry   = kwargs.get("registry")
        public_url = kwargs.get("public_url")
        api_url    = kwargs.get("api_url")
        cert       = kwargs.get("cert")
        key        = kwargs.get("key")
        ssl_flag   = kwargs.get("ssl", True)

        # Instantiate using your improvement function
        nanda = NANDA(improvement)

        # This call starts two background threads and then keeps the main
        # thread alive in an infinite loop (see your Nanda.py). That means
        # this method is effectively blocking—which is fine for a CLI entrypoint.
        nanda.start_server_api(
            anthropic_key=anthropic_key or "",
            domain=domain or "localhost",
            agent_id=agent_id,
            port=port,
            api_port=api_port,
            registry=registry,
            public_url=public_url,
            api_url=api_url,
            cert=cert,
            key=key,
            ssl=ssl_flag,
        )
        self._nanda = nanda

    def enroll_info(self) -> dict:
        # Local mode doesn’t generate an external enrollment URL by default.
        # You could surface ports or URLs if you prefer:
        return {"backend": "local"}
